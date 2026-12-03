"""Validate independent Work completion evidence; never contact the host.

Callers must authenticate the independent verifier and obtain fresh repository,
CI and scope observations outside Work's self-report. A digest is correlation
and integrity metadata, not a signature or proof of authenticity.
"""
from copy import deepcopy
import hashlib
import json
import re


class EvidenceError(ValueError):
    """Evidence is incomplete, inconsistent or outside the task contract."""


IDENTITY = ('orderId', 'sessionId', 'taskId', 'operationKey', 'repository',
            'branch', 'head', 'revision', 'workId', 'resultHead')


def _label(value):
    return (isinstance(value, str) and 0 < len(value) <= 4096 and bool(value.strip())
            and not any(ord(c) < 32 or ord(c) == 127 for c in value))


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) is not None


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True, allow_nan=False).encode('ascii')).hexdigest()


def verify_work_evidence(packet, evidence, *, required_checks, authenticated, require_change=True):
    """Propose VERIFIED only from a correlated, complete independent receipt.

    required_checks and require_change come from trusted policy, not the receipt.
    Caller must commit the result using CAS; do not apply to a stale checkpoint.
    """
    if authenticated is not True:
        raise PermissionError('Independent verifier not authenticated')
    if type(require_change) is not bool:
        raise EvidenceError('Explicit change policy required')
    if not isinstance(packet, dict) or packet.get('state') != 'VERIFY_PENDING':
        raise EvidenceError('Work must be awaiting verification')
    if not isinstance(evidence, dict):
        raise EvidenceError('Independent receipt required')
    for key in IDENTITY:
        value = packet.get(key)
        if key == 'revision':
            valid = type(value) is int and value >= 0 and type(evidence.get(key)) is int
        elif key in ('head', 'resultHead'):
            valid = _sha(value)
        else:
            valid = _label(value)
        if not valid or evidence.get(key) != value:
            raise EvidenceError('Receipt identity mismatch: ' + key)
    attempt = packet.get('attempts')
    if (type(attempt) is not int or not 1 <= attempt <= 3
            or type(evidence.get('attempt')) is not int or evidence['attempt'] != attempt):
        raise EvidenceError('Receipt attempt mismatch')
    result = packet['resultHead']
    if require_change and result == packet['head']:
        raise EvidenceError('No new commit for change-required task')
    if (evidence.get('branchHead') != result or evidence.get('ancestryVerified') is not True
            or evidence.get('scopeVerified') is not True):
        raise EvidenceError('Fresh branch, ancestry and scope evidence required')
    criteria = packet.get('criteria')
    rows = evidence.get('criteria')
    if (not isinstance(criteria, list) or not criteria or not all(_label(c) for c in criteria)
            or not isinstance(rows, list) or len(rows) != len(criteria)):
        raise EvidenceError('All acceptance criteria need evidence')
    seen = {}
    for row in rows:
        if not isinstance(row, dict):
            raise EvidenceError('Invalid criterion observation')
        index = row.get('index')
        if (type(index) is not int or not 0 <= index < len(criteria) or index in seen
                or row.get('passed') is not True or not _label(row.get('ref'))):
            raise EvidenceError('Invalid, duplicate or failed criterion')
        seen[index] = row['ref']
    if (not isinstance(required_checks, (list, tuple)) or not required_checks
            or not all(_label(c) for c in required_checks)
            or len(set(required_checks)) != len(required_checks)):
        raise EvidenceError('Nonempty trusted CI policy required')
    if 'verificationPolicy' in packet:
        policy = packet['verificationPolicy']
        if (not isinstance(policy, dict)
                or set(policy) != {'requiredChecks', 'requireChange'}
                or type(policy.get('requireChange')) is not bool
                or policy['requireChange'] != require_change
                or policy.get('requiredChecks') != sorted(required_checks)):
            raise EvidenceError('Verification policy differs from pinned order')
    checks = evidence.get('checks')
    if not isinstance(checks, list):
        raise EvidenceError('CI observations required')
    ci = {}
    for row in checks:
        if not isinstance(row, dict):
            raise EvidenceError('Invalid CI observation')
        name = row.get('name')
        if (not _label(name) or name in ci or row.get('head') != result
                or row.get('status') != 'success' or not _label(row.get('ref'))):
            raise EvidenceError('Invalid, duplicate, stale or unsuccessful CI check')
        ci[name] = row['ref']
    if not set(required_checks).issubset(ci):
        raise EvidenceError('Required CI check missing')
    normalized = dict(identity={k: packet[k] for k in IDENTITY}, attempt=attempt,
                      criteria=[(i, criteria[i], seen[i]) for i in sorted(seen)],
                      checks=sorted(ci.items()), requiredChecks=sorted(required_checks),
                      requireChange=require_change)
    updated = deepcopy(packet)
    updated.update(state='VERIFIED', verification=dict(digest=_digest(normalized),
                   resultHead=result, criteriaCount=len(seen), checkCount=len(ci)))
    return updated


def work_report(packet):
    """Minimal report from a trusted checkpoint; omit session/scope/receipt IDs."""
    proof = packet.get('verification')
    verified = (packet.get('state') == 'VERIFIED' and isinstance(proof, dict)
                and isinstance(proof.get('digest'), str)
                and re.fullmatch(r'[0-9a-f]{64}', proof['digest']) is not None
                and _sha(packet.get('resultHead')) and proof.get('resultHead') == packet['resultHead']
                and type(proof.get('criteriaCount')) is int and proof['criteriaCount'] > 0
                and type(proof.get('checkCount')) is int and proof['checkCount'] > 0)
    return dict(state=packet.get('state'), verified=bool(verified),
                verifiedCommit=packet['resultHead'] if verified else None,
                criteriaCount=proof['criteriaCount'] if verified else 0,
                checkCount=proof['checkCount'] if verified else 0)
