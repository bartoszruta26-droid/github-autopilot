"""Opt-in BrowserAct CLI operations in an existing, authorized session.

The executor must inspect the real runtime guide, own the session exclusively,
verify the target response and export function independently, and respect all
confirmation gates. No profile creation, login, navigation or arbitrary shell.
"""
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time


class ExecutorError(RuntimeError):
    """Sanitized execution failure; never log raw page output or CLI stderr."""


_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}\Z')
_URL = re.compile(r'https://chatgpt\.com/c/[A-Za-z0-9_-]{1,128}\Z')
_INDEX = re.compile(r'^[ \t]*\*?\[(\d+)\]<', re.M)
_LABELS = {
    'read-aloud': {'Read aloud', 'Czytaj na głos', 'Odczytaj na głos'},
    'export-audio': {'Download audio', 'Pobierz audio', 'Download MP3', 'Pobierz MP3',
                     'Download WAV', 'Pobierz WAV'},
}


def _gate(session, expected_url, authorized, within_budget, guide_verified):
    if not isinstance(session, str) or not _ID.fullmatch(session):
        raise ValueError('Invalid existing session identity')
    if not isinstance(expected_url, str) or not _URL.fullmatch(expected_url):
        raise ValueError('Expected exact ChatGPT conversation URL')
    if any(v is not True for v in (authorized, within_budget, guide_verified)):
        raise ExecutorError('Authorization, budget or runtime guide not confirmed')


def _run(session, args, timeout):
    cli = shutil.which('browser-act')
    if not cli:
        raise ExecutorError('BrowserAct CLI missing')
    try:
        result = subprocess.run([cli, '--session', session, *args], check=True,
                                timeout=timeout, capture_output=True)
        if len(result.stdout) > 2 * 1024 * 1024:
            raise ExecutorError('Browser state exceeds limit')
        return result.stdout.decode('utf-8', errors='strict')
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise ExecutorError('BrowserAct command failed or result uncertain') from None


def _state(session, expected_url, timeout):
    raw = _run(session, ['state'], timeout)
    urls = re.findall(r'^url=(.+)$', raw, re.M)
    if urls != [expected_url]:
        raise ExecutorError('Unexpected browser page or incomplete state')
    # BrowserAct marks changed indices with *. Only ignore that marker.
    normalized = re.sub(r'^(\s*)\*(\[\d+\]<)', r'\1\2', raw, flags=re.M)
    digest = hashlib.sha256(normalized.encode('utf-8')).hexdigest()
    return {'session': session, 'url': expected_url, 'stateSha256': digest, 'state': raw}


def _deadline(budget_seconds):
    if type(budget_seconds) is not int or not 1 <= budget_seconds <= 300:
        raise ValueError('Expected 1–300 second local budget')
    return time.monotonic() + budget_seconds


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ExecutorError('Local browser budget expired; reconcile any pending operation')
    return min(10, remaining)


def observe_state(*, session, expected_url, authorized, within_budget, guide_verified,
                  budget_seconds=10):
    """Read fresh state. Raw state is private to the authorized executor."""
    _gate(session, expected_url, authorized, within_budget, guide_verified)
    deadline = _deadline(budget_seconds)
    result = _state(session, expected_url, _remaining(deadline))
    _remaining(deadline)
    return result


def _matches(state, index, label):
    matches = list(_INDEX.finditer(state))
    selected = [i for i, m in enumerate(matches) if int(m.group(1)) == index]
    if len(selected) != 1:
        return False
    i = selected[0]
    end = matches[i+1].start() if i+1 < len(matches) else len(state)
    block = state[matches[i].start():end]
    lines = block.splitlines()
    tag = re.fullmatch(r'[ \t]*\*?\[\d+\](<button(?:[ \t]+[^<>]*)?[ \t]*/>)[ \t]*', lines[0])
    if not tag or [line.strip() for line in lines[1:] if line.strip()] != [label]:
        return False
    parser = _ButtonTag()
    parser.feed(tag.group(1))
    parser.close()
    attrs = parser.attrs
    if attrs is None or len(dict(attrs)) != len(attrs):
        return False
    values = dict(attrs)
    return ('disabled' not in values and 'hidden' not in values
            and values.get('aria-disabled', 'false') == 'false'
            and values.get('aria-hidden', 'false') == 'false'
            and values.get('role', 'button') == 'button'
            and values.get('type', 'button') == 'button'
            and values.get('aria-label', label) == label)


class _ButtonTag(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.attrs = None

    def handle_startendtag(self, tag, attrs):
        if tag == 'button':
            self.attrs = attrs


def click_once(snapshot, *, session, expected_url, response_id, job_id, action,
               index, label, journal_dir, authorized, within_budget, guide_verified,
               correlation_verified, confirmation_required, export_verified, budget_seconds=20):
    """Issue one explicitly selected audio command, never replay uncertain clicks.

    CLI success means command returned, not that audio generation completed.
    The trusted caller must provide response correlation and export evidence.
    Fresh state must match; exclusive session use is required to limit races.
    """
    _gate(session, expected_url, authorized, within_budget, guide_verified)
    if (correlation_verified is not True or confirmation_required is not False
            or export_verified is not True):
        raise ExecutorError('Response, export or confirmation gate not satisfied')
    if any(not isinstance(v, str) or not _ID.fullmatch(v) for v in (job_id, response_id)):
        raise ValueError('Invalid operation identity')
    if (not isinstance(action, str) or action not in _LABELS or not isinstance(label, str)
            or label not in _LABELS[action] or type(index) is not int or index < 0):
        raise ExecutorError('Unapproved audio control')
    root = Path(journal_dir)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Expected dedicated private journal directory')
    marker = root / (job_id + '.' + action + '.json')
    if marker.exists() or marker.is_symlink():
        raise FileExistsError('Existing click journal requires reconciliation')
    if not isinstance(snapshot, dict) or snapshot.get('session') != session or snapshot.get('url') != expected_url:
        raise ExecutorError('Snapshot does not match session and conversation')
    deadline = _deadline(budget_seconds)
    fresh = _state(session, expected_url, _remaining(deadline))
    _remaining(deadline)
    if fresh['stateSha256'] != snapshot.get('stateSha256') or not _matches(fresh['state'], index, label):
        raise ExecutorError('Changed state or unverified control; inspect again')
    record = {'state': 'CLICK_PENDING', 'jobId': job_id, 'responseId': response_id,
              'session': session, 'operation': action, 'stateSha256': fresh['stateSha256'],
              'index': index}
    _remaining(deadline)
    fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        json.dump(record, stream)
        stream.flush()
        os.fsync(stream.fileno())
    # Never erase a pending marker after a failure or after a returned command.
    _run(session, ['click', str(index)], _remaining(deadline))
    _remaining(deadline)
    return {**record, 'action': 'CLICK_COMMAND_RETURNED'}
