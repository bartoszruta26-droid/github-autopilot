"""Evidence-bound aggregate reporting; no host measurement or delivery.

Inputs must come from an authorized, independently verified private ledger.
The result is a redacted summary, not an attestation, scheduler or host event.
"""
from collections import Counter
from datetime import timedelta
from decimal import Decimal
import re
from autopilot.checkpoint import validate_checkpoint, validate_task_history
from autopilot.concurrency import session_state_key
from autopilot.time_budget import _instant

METRICS = ("reads", "cacheHits", "writes", "retries", "interventions", "regressions")
TERMINATIONS = frozenset({"COMPLETE", "BATCH_END", "BLOCKED", "HOST_LIMIT",
                          "USER_STOP", "UNKNOWN", "TIME_END", "TIME_DRAIN"})
_FIELDS = {"runId", "baseline", "checkpoint", "observedHead", "verifiedIds",
           "startedAt", "endedAt", "termination", "terminationRef", "metrics",
           "observation", "evidenceRef"}


def _label(v):
    return isinstance(v, str) and 0 < len(v) <= 4096 and bool(v.strip()) and not any(
        ord(c) < 32 or ord(c) == 127 for c in v)


def _sha(v):
    return isinstance(v, str) and re.fullmatch(r"[a-f0-9]{40}", v) is not None


def _row(row):
    if not isinstance(row, dict) or set(row) != _FIELDS:
        raise ValueError("Invalid run report fields")
    if not all(_label(row[k]) for k in ("runId", "evidenceRef", "terminationRef")):
        raise ValueError("Missing run evidence")
    if row["termination"] not in TERMINATIONS or row["observation"] not in ("HOST", "SYNTHETIC"):
        raise ValueError("Unknown observation or termination")
    before, after = row["baseline"], row["checkpoint"]
    for cp in (before, after):
        validate_checkpoint(cp)
        session_state_key(cp.get("repository"), cp.get("branch"), cp.get("sessionId"))
        if not _sha(cp.get("head")):
            raise ValueError("Full checkpoint SHA required")
    for field in ("version", "repository", "branch", "sessionId"):
        if before.get(field) != after.get(field):
            raise ValueError("Run identity changed")
    old_rev, new_rev = before.get("checkpointRevision", 0), after.get("checkpointRevision", 0)
    if new_rev < old_rev or (new_rev == old_rev and before != after):
        raise ValueError("Checkpoint revision not advanced")
    if row["observedHead"] != after["head"]:
        raise ValueError("Fresh confirmed HEAD required")
    validate_task_history(before["tasks"], after["tasks"])
    if "timeBudget" in before:
        if "timeBudget" not in after or any(
                _instant(before["timeBudget"][k]) != _instant(after["timeBudget"][k])
                for k in ("startedAt", "deadlineAt")) or (
                _instant(after["timeBudget"]["lastObservedAt"]) <
                _instant(before["timeBudget"]["lastObservedAt"])):
            raise ValueError("Saved time budget changed")
    old = {t["id"] for t in before["tasks"] if t["state"] == "DONE"}
    done = {t["id"]: t for t in after["tasks"] if t["state"] == "DONE"}
    ids = row["verifiedIds"]
    if (not isinstance(ids, (list, tuple)) or not all(_label(k) for k in ids)
            or len(ids) != len(set(ids)) or set(ids) != set(done) - old):
        raise ValueError("Only distinct newly DONE tasks may count")
    if row["termination"] == "COMPLETE" and any(t["state"] != "DONE" for t in after["tasks"]):
        raise ValueError("Incomplete checkpoint cannot claim COMPLETE")
    start = None if row["startedAt"] is None else _instant(row["startedAt"])
    end = None if row["endedAt"] is None else _instant(row["endedAt"])
    if start is not None and end is not None and end < start:
        raise ValueError("Observed clock regressed")
    metrics = row["metrics"]
    if not isinstance(metrics, dict) or set(metrics) != set(METRICS):
        raise ValueError("Explicit metric availability required")
    if any(v is not None and (type(v) is not int or v < 0) for v in metrics.values()):
        raise ValueError("Invalid measured count")
    # Logical unit identity intentionally excludes session and branch:
    # reporting the same course/task ID from two branches is not two goals.
    keys = {(after["repository"].lower(), k) for k in ids}
    operations = {(after["repository"].lower(), done[k]["operationKey"])
                  for k in ids if "operationKey" in done[k]}
    if len(operations) != sum("operationKey" in done[k] for k in ids):
        raise ValueError("Duplicate operation identity")
    interval = (start, end) if start is not None and end is not None else None
    return keys, operations, interval


def _observed_intervals(events, observed, total):
    """Report coverage of observed intervals, not proof of executor concurrency."""
    result = dict(windowSeconds=None, coveredSeconds=None,
                  overlappingSeconds=None, observedRuns=observed, totalRuns=total)
    if not observed or observed != total:
        return result
    if not events:
        raise ValueError("Invalid observed interval events: missing")
    if any(type(delta) is not int for delta in events.values()):
        raise ValueError("Invalid observed interval events: non-integer count")
    ordered = sorted(events)
    previous = ordered[0]
    active = events[previous]
    if active < 0 or active > observed:
        raise ValueError("Invalid observed interval events: active count out of range")
    covered = overlap = timedelta()
    for instant in ordered[1:]:
        duration = instant - previous
        if active > 0:
            covered += duration
        if active > 1:
            overlap += duration
        active += events[instant]
        if active < 0 or active > observed:
            raise ValueError("Invalid observed interval events: active count out of range")
        previous = instant
    if active != 0:
        raise ValueError("Invalid observed interval events: unbalanced counts")
    result.update(windowSeconds=(ordered[-1] - ordered[0]).total_seconds(),
                  coveredSeconds=covered.total_seconds(),
                  overlappingSeconds=overlap.total_seconds())
    return result


def summarize_runs(records, *, authorized, observation):
    """Summarize nonduplicated runs of one observation class, without raw IDs.

    Authorized is an explicit trusted caller observation, not proof by itself.
    Report totals only when every contributing measurement is known.
    Sum of measured run durations is not wall time for overlapping sessions.
    """
    if authorized is not True:
        raise PermissionError("Aggregate report access not authorized")
    if observation not in ("HOST", "SYNTHETIC") or not isinstance(records, (list, tuple)):
        raise ValueError("Explicit observation class and records required")
    runs, refs, keys, operations = set(), set(), set(), set()
    terminations = Counter()
    elapsed_microseconds = 0
    microsecond = timedelta(microseconds=1)
    events = Counter()
    observed_intervals = 0
    metric_totals = dict.fromkeys(METRICS, 0)
    metric_observed = dict.fromkeys(METRICS, 0)
    for row in records:
        units, effects, interval = _row(row)
        if row["observation"] != observation:
            raise ValueError("Mixed host and synthetic records")
        if row["runId"] in runs or row["evidenceRef"] in refs:
            raise ValueError("Duplicate run or receipt")
        if units & keys or effects & operations:
            raise ValueError("Repeated logical completion; reconcile before aggregate")
        runs.add(row["runId"]); refs.add(row["evidenceRef"])
        keys.update(units); operations.update(effects)
        terminations[row["termination"]] += 1
        if interval is None:
            events = None  # Partial coverage cannot produce a window or overlap.
        else:
            observed_intervals += 1
            start, end = interval
            elapsed_microseconds += (end - start) // microsecond
            if events is not None:
                events[start] += 1
                events[end] -= 1
        for k in METRICS:
            value = row["metrics"][k]
            if value is not None:
                metric_totals[k] += value
                metric_observed[k] += 1
    def metric(key):
        known = metric_observed[key]
        return dict(total=metric_totals[key] if known and known == len(runs) else None,
                    observedRuns=known, totalRuns=len(runs))
    elapsed = (elapsed_microseconds / 1_000_000
               if runs and observed_intervals == len(runs) else None)
    duration = dict(total=elapsed, observedRuns=observed_intervals, totalRuns=len(runs))
    return dict(observation=observation, runs=len(runs), verifiedUnits=len(keys),
                terminations=dict(sorted(terminations.items())), summedRunSeconds=duration,
                observedIntervals=_observed_intervals(events, observed_intervals, len(runs)),
                unitsPerRunHour=(round(len(keys)*3600/elapsed, 3) if elapsed else None),
                metrics={k:metric(k) for k in METRICS},
                quotaSavings=None, hostSpeedup=None)


def mobile_summary(records, *, authorized, observation):
    """Three compact lines from the same validated aggregate, no extra claims."""
    r = summarize_runs(records, authorized=authorized, observation=observation)
    elapsed = r["summedRunSeconds"]["total"]
    duration = "unknown"
    if elapsed is not None:
        seconds = format(Decimal(str(elapsed)), "f").removesuffix(".0")
        duration = f"{seconds} s (sum of runs)"
    stops = ", ".join(f"{k}:{v}" for k,v in r["terminations"].items()) or "none"
    return [f'{r["observation"]}: {r["verifiedUnits"]} verified units / {r["runs"]} runs',
            "Measured duration: " + duration, "Termination: " + stops]
