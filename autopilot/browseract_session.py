"""Persist an independently authorized local session binding for a Work job.

This records identity, not browser access or permission to click. The caller
must first verify the live Work packet, capabilities and platform gates.
Use dedicated private directories with a single executor.
"""
import hashlib
import os
from pathlib import Path
import re

from autopilot.browseract_executor import _ID, _URL, _read_marker, _write_marker


def _digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _directory(value):
    path = Path(value)
    if path.is_symlink() or not path.is_dir():
        raise ValueError('Expected dedicated private directory')
    return path.resolve(strict=True)


def _binding(packet, session, expected_url, journal_dir, inbox, authorized):
    if authorized is not True:
        raise PermissionError('Local binding not authorized')
    if (not isinstance(packet, dict) or packet.get('phase') != 'WORK_PENDING'
            or type(packet.get('escalations')) is not int or packet['escalations'] != 1
            or type(packet.get('revision')) is not int or packet['revision'] < 0):
        raise ValueError('Expected current pending Work packet')
    for key in ('taskId', 'operationKey', 'scope'):
        value = packet.get(key)
        if (not isinstance(value, str) or not value.strip() or len(value) > 1024
                or any(ord(c) < 32 or ord(c) == 127 for c in value)):
            raise ValueError('Invalid Work identity')
    if (not isinstance(packet.get('head'), str) or not re.fullmatch(r'[a-f0-9]{40}', packet['head'])
            or not isinstance(packet.get('jobId'), str) or len(packet['jobId']) > 80
            or not _ID.fullmatch(packet['jobId'])
            or not isinstance(packet.get('responseId'), str) or not _ID.fullmatch(packet['responseId'])
            or not isinstance(session, str) or not _ID.fullmatch(session)
            or not isinstance(expected_url, str) or not _URL.fullmatch(expected_url)):
        raise ValueError('Invalid session or response identity')
    root, incoming = _directory(journal_dir), _directory(inbox)
    if root == incoming or root in incoming.parents or incoming in root.parents:
        raise ValueError('Journal and inbox must be separate directories')
    result = {'version': 1, **{k: packet[k] for k in ('taskId', 'operationKey', 'revision', 'head', 'jobId', 'responseId')},
              'session': session, 'conversationSha256': _digest(expected_url),
              'scopeSha256': _digest(packet['scope']),
              'journalSha256': hashlib.sha256(os.fsencode(root)).hexdigest(),
              'inboxSha256': hashlib.sha256(os.fsencode(incoming)).hexdigest()}
    return root, incoming, result


def prepare_local_session(packet, *, session, expected_url, journal_dir, inbox,
                          authorized, correlation_verified):
    """Bind only an independently observed response and previously empty inbox."""
    if correlation_verified is not True:
        raise ValueError('Response correlation not confirmed')
    root, incoming, result = _binding(packet, session, expected_url, journal_dir, inbox, authorized)
    if any(root.iterdir()) or any(incoming.iterdir()):
        raise FileExistsError('Existing local state requires reconciliation')
    _write_marker(root / 'session.binding.json', result)
    return result


def read_local_session(packet, *, session, expected_url, journal_dir, inbox, authorized):
    """Check the exact local binding; never create or modify one on recovery."""
    root, _, expected = _binding(packet, session, expected_url, journal_dir, inbox, authorized)
    actual = _read_marker(root / 'session.binding.json')
    if (type(actual.get('version')) is not int or type(actual.get('revision')) is not int
            or actual != expected):
        raise ValueError('Session binding changed or belongs to another operation')
    return actual
