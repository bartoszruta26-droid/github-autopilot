"""Cooperative evidence-bound Work watchdog; no timer, polling loop or host I/O.

The caller supplies current authorized checkpoint and clock observations,
persists the returned private snapshot with CAS, and independently checks
every suggested action. Time without progress is not proof of failure.
"""
from copy import deepcopy
import math
import re
from autopilot.time_budget import _instant, observe_budget, MAX_SECONDS
from autopilot.work_orchestration import IDENTITY, _packet
from autopilot.work_evidence import _digest, work_report, failure_reconciled

_FIELDS = {"identity", "recordDigest", "progressDigest", "version", "attempts",
           "lastObservedAt", "lastProgressAt"}
_BINDING_FIELDS = {"boundDigest", "resultDigest"}
_DEFAULT = {"DISPATCH_PENDING": 120, "RUNNING": 600, "VERIFY_PENDING": 300}


def _hex(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _snapshot(previous):
    if (not isinstance(previous, dict) or set(previous) not in (_FIELDS, _FIELDS | _BINDING_FIELDS)
            or not all(_hex(previous[k]) for k in ("identity", "recordDigest", "progressDigest"))
            or type(previous["version"]) is not int or previous["version"] < 0
            or type(previous["attempts"]) is not int or not 0 <= previous["attempts"] <= 3
            or _instant(previous["lastProgressAt"]) > _instant(previous["lastObservedAt"])):
        raise ValueError("Invalid watchdog snapshot")
    if _BINDING_FIELDS <= set(previous):
        if (any(previous[k] is not None and not _hex(previous[k])
                for k in _BINDING_FIELDS)
                or (previous["resultDigest"] is not None
                    and previous["boundDigest"] is None)):
            raise ValueError("Invalid watchdog binding evidence")


def inspect_work(record, *, observed_at, authorized, previous=None, thresholds=None,
                 time_budget=None, reserve_seconds=0, rate_limited=False,
                 retry_at=None):
    """Return one advisory diagnostic and the next private snapshot.

    Read-only observation. A missing or backward clock cannot create extra time.
    Repeated identical receipts do not reset lastProgressAt. A revision increase
    alone is not progress. No result authorizes dispatch, retry or certification.
    """
    if any(type(x) is not bool for x in (authorized, rate_limited)):
        raise ValueError("Explicit authorization and rate-limit observations required")
    if not authorized:
        raise PermissionError("Watchdog inspection not authorized")
    if (not isinstance(record, dict) or set(record) != {"version", "packet"}
            or type(record["version"]) is not int or record["version"] < 0):
        raise ValueError("Invalid checkpoint record")
    p = _packet(record["packet"])
    identity = _digest({k: p.get(k) for k in (*IDENTITY, "scope", "criteria", "verificationPolicy")})
    digest = _digest(record)
    bound = (_digest([p["workId"], p["route"], p["attempts"]])
             if p.get("workId") is not None else None)
    result_digest = (_digest(p["resultHead"])
                     if p.get("resultHead") is not None else None)
    marker = _digest({k: p.get(k) for k in ("state", "attempts", "route", "workId",
                                           "resultHead", "verification", "failureReconciliation")})
    limits = dict(_DEFAULT if thresholds is None else thresholds)
    if set(limits) != set(_DEFAULT) or any(type(v) is not int or not 1 <= v <= MAX_SECONDS for v in limits.values()):
        raise ValueError("Invalid watchdog thresholds")
    if retry_at is not None and not rate_limited:
        raise ValueError("Retry-After without observed rate limit")
    embargo = _instant(retry_at) if retry_at is not None else None
    if previous is not None:
        _snapshot(previous)
        if previous["identity"] != identity:
            raise ValueError("Watchdog order identity changed")
        if record["version"] < previous["version"] or p["attempts"] < previous["attempts"]:
            raise ValueError("Checkpoint or attempts regressed")
        if record["version"] == previous["version"] and digest != previous["recordDigest"]:
            raise ValueError("Same checkpoint version changed")
        if (previous.get("boundDigest") is not None
                and previous["boundDigest"] != bound):
            raise ValueError("Bound Work identity changed or disappeared")
        if (previous.get("resultDigest") is not None
                and previous["resultDigest"] != result_digest):
            raise ValueError("Bound result changed or disappeared")
    current = None if observed_at is None else _instant(observed_at)
    clock = (observe_budget(time_budget, observed_at, reserve_seconds=reserve_seconds)
             if time_budget is not None else None)
    if type(reserve_seconds) is not int or not 0 <= reserve_seconds <= MAX_SECONDS:
        raise ValueError("Invalid reserve")
    def result(action, reason, snapshot, idle=None, stalled=False, delay=None):
        return dict(action=action, reason=reason, snapshot=deepcopy(snapshot),
                    state=p["state"], stalled=stalled, idleSeconds=idle,
                    delaySeconds=delay, time=clock)
    if current is None:
        return result("OBSERVE_CLOCK", "MISSING_CLOCK", previous)
    if ((previous is not None and current < _instant(previous["lastObservedAt"]))
            or (clock is not None and clock["state"] == "CLOCK_REGRESSED")):
        return result("CLOCK_REGRESSED", "CLOCK_NOT_MONOTONIC", previous)
    last = (current if previous is None or marker != previous["progressDigest"]
            else _instant(previous["lastProgressAt"]))
    snapshot = dict(identity=identity, recordDigest=digest, progressDigest=marker,
                    version=record["version"], attempts=p["attempts"],
                    lastObservedAt=current.isoformat(), lastProgressAt=last.isoformat(),
                    boundDigest=bound, resultDigest=result_digest)
    idle = math.floor((current-last).total_seconds())
    state = p["state"]
    stalled = state in limits and idle >= limits[state]
    if state == "VERIFIED":
        report = work_report(p)
        return result("COMPLETE" if report["verified"] else "INSPECT_EVIDENCE",
                      "VERIFIED_EVIDENCE" if report["verified"] else "MISSING_VERIFICATION", snapshot, idle)
    if clock is not None and clock["state"] == "TIME_END":
        return result("TIME_END", "BUDGET_EXPIRED", snapshot, idle, stalled)
    if rate_limited:
        if embargo is None:
            return result("OBSERVE_RETRY_AFTER", "EMBARGO_UNKNOWN", snapshot, idle, stalled)
        if current < embargo:
            return result("WAIT_RETRY_AFTER", "EMBARGO_ACTIVE", snapshot, idle, stalled,
                          math.ceil((embargo-current).total_seconds()))
    if state in {"RECEIVED", "HANDOFF_READY"}:
        return result("HANDOFF_READY", "NOT_DISPATCHED", snapshot, idle)
    if state == "AWAIT_PLATFORM_CONFIRMATION":
        return result("AWAIT_PLATFORM_CONFIRMATION", "CONSENT_REQUIRED", snapshot, idle)
    if state == "BLOCKED":
        return result("REVIEW_BLOCKER", "BLOCKED_CHECKPOINT", snapshot, idle)
    if state == "FAILED":
        return result("FAILED_RECONCILED" if failure_reconciled(p) else "RECONCILE_FAILED",
                      "FAILURE_RECONCILED_NOT_COMPLETED" if failure_reconciled(p) else "TERMINAL_EFFECTS_UNCONFIRMED", snapshot, idle)
    if state == "DISPATCH_PENDING":
        return result("RECONCILE_DISPATCH" if stalled else "OBSERVE_DISPATCH",
                      "NO_PROGRESS" if stalled else "INTENT_PENDING", snapshot, idle, stalled)
    if state == "RUNNING":
        return result("INSPECT_WORK" if stalled else "POLL_WORK",
                      "NO_PROGRESS" if stalled else "BOUND_WORK", snapshot, idle, stalled)
    if state == "VERIFY_PENDING":
        return result("INSPECT_VERIFICATION" if stalled else "VERIFY_RESULT",
                      "NO_PROGRESS" if stalled else "INDEPENDENT_EVIDENCE_REQUIRED", snapshot, idle, stalled)
    raise ValueError("Unrecognized checkpoint state")
