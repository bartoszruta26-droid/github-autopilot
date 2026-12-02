"""Structured operation records from observed evidence, not a host event hook."""
import re

STATUSES = frozenset({"STARTED", "SUCCESS", "FAILURE", "WAITING", "SKIPPED",
                      "BLOCKED", "RETRY", "CACHE_HIT", "UNKNOWN"})


def operation_event(*, sequence, goal_id, task_id, integration, operation, status,
                    verified_units, target_units, evidence, commit_sha=None,
                    next_operation):
    for value, minimum in ((sequence, 1), (verified_units, 0), (target_units, 1)):
        if type(value) is not int or value < minimum:
            raise ValueError("Invalid event counter")
    for value in (goal_id, task_id, integration, operation, next_operation):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Expected event label")
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError("Invalid operation status")
    if not isinstance(evidence, (list, tuple)) or any(
            not isinstance(item, str) or not item.strip() for item in evidence):
        raise ValueError("Invalid event evidence")
    if status != "STARTED" and not evidence:
        raise ValueError("Observed result requires evidence or reason")
    if commit_sha is not None and (not isinstance(commit_sha, str)
                                  or not re.fullmatch(r"[a-f0-9]{40}", commit_sha)):
        raise ValueError("Expected full SHA")
    return {"sequence": sequence, "goalId": goal_id, "taskId": task_id,
            "integration": integration, "operation": operation, "status": status,
            "verifiedUnits": verified_units, "targetUnits": target_units,
            "progress": f"{verified_units}/{target_units}", "evidence": list(evidence),
            "commitSha": commit_sha, "nextOperation": next_operation}


def summarize_events(events):
    if not isinstance(events, (list, tuple)):
        raise ValueError("Expected ordered events")
    previous_sequence, previous_count = 0, 0
    target = None
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Expected operation event")
        checked = operation_event(sequence=event.get("sequence"), goal_id=event.get("goalId"),
            task_id=event.get("taskId"), integration=event.get("integration"),
            operation=event.get("operation"), status=event.get("status"),
            verified_units=event.get("verifiedUnits"), target_units=event.get("targetUnits"),
            evidence=event.get("evidence"), commit_sha=event.get("commitSha"),
            next_operation=event.get("nextOperation"))
        if checked["sequence"] <= previous_sequence or checked["verifiedUnits"] < previous_count:
            raise ValueError("Events out of order or progress decreased")
        previous_sequence, previous_count = checked["sequence"], checked["verifiedUnits"]
        target = checked["targetUnits"]
    return {"operations": len(events), "verifiedUnits": previous_count, "targetUnits": target}
