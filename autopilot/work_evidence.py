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


def failure_reconciled(packet):
    """Check local marker shape only; the authenticated receipt is external."""
    proof = packet.get("failureReconciliation")
    return (packet.get("state") == "FAILED" and isinstance(proof, dict)
            and set(proof) == {"head", "digest", "attempt"}
            and _sha(proof["head"]) and isinstance(proof["digest"], str)
            and re.fullmatch(r"[a-f0-9]{64}", proof["digest"]) is not None
            and type(proof["attempt"]) is int and 1 <= proof["attempt"] <= 3
            and proof["attempt"] == packet.get("attempts"))


def reconcile_work_failure(packet, evidence, *, observed_head, authenticated):
    """Release quarantine only after independent terminal/effect reconciliation.

    Never convert FAILED into VERIFIED or reissue the failed operation.
    The caller must obtain fresh observations and persist via CAS.
    """
    if authenticated is not True:
        raise PermissionError("Independent failure verifier not authenticated")
    if not isinstance(packet, dict) or packet.get("state") != "FAILED":
        raise EvidenceError("Expected failed Work packet")
    if not isinstance(evidence, dict) or not _sha(observed_head):
        raise EvidenceError("Fresh branch observation and receipt required")
    for key in IDENTITY[:-1]:
        value = packet.get(key)
        valid = (type(value) is int and value >= 0 and type(evidence.get(key)) is int
                 if key == "revision" else _sha(value) if key == "head" else _label(value))
        if not valid or evidence.get(key) != value:
            raise EvidenceError("Failure receipt identity mismatch: " + key)
    attempt = packet.get("attempts")
    if (type(attempt) is not int or not 1 <= attempt <= 3
            or type(evidence.get("attempt")) is not int or evidence["attempt"] != attempt
            or evidence.get("branchHead") != observed_head
            or evidence.get("terminalConfirmed") is not True
            or evidence.get("effectsReconciled") is not True
            or evidence.get("scopeVerified") is not True
            or not _label(evidence.get("ref"))):
        raise EvidenceError("Incomplete failure reconciliation evidence")
    marker = dict(head=observed_head, attempt=attempt,
                  digest=_digest(dict(identity={k: packet[k] for k in IDENTITY[:-1]},
                                      attempt=attempt, branchHead=observed_head, ref=evidence["ref"])))
    if "failureReconciliation" in packet and packet["failureReconciliation"] != marker:
        raise EvidenceError("Failure reconciliation already recorded")
    updated = deepcopy(packet)
    updated["failureReconciliation"] = marker
    return updated
