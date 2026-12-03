"""Classify observed BrowserAct Cloud v3 task state without launching tasks.

This is not a network client. Only the authorized executor may read a task or
transfer a selected file. Never persist signed URLs, tokens or browser profiles.
"""
import re
from autopilot.browser_audio import _filename, _MAX_BYTES

ACTIVE = frozenset(("created", "running", "pausing"))
TERMINAL_FAILURE = frozenset(("canceled", "failed"))


def _identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,255}", value) is not None


def reconcile_task(task_id, observation, *, authorized, within_budget,
                   selected_guid=None, now_ms=None):
    """Classify a known remote task, never initiate or repeat a remote run.

    selected_guid must be independently correlated to the intended response
    and job by the executor, not selected merely because the file is audio.
    now_ms is required to accept an expiring file. All output is safe metadata.
    """
    if not _identifier(task_id):
        raise ValueError("Invalid remote task identity")
    if type(authorized) is not bool or type(within_budget) is not bool:
        raise ValueError("Invalid authorization or budget observation")
    if selected_guid is not None and not _identifier(selected_guid):
        raise ValueError("Invalid download identity")
    if now_ms is not None and (type(now_ms) is not int or now_ms < 0):
        raise ValueError("Invalid observation time")

    def result(action, **fields):
        return {"action": action, "remoteTaskId": task_id, **fields}

    if not authorized:
        return result("BLOCKED")
    if not isinstance(observation, dict) or observation.get("task_id") != task_id:
        return result("RECONCILE")
    status = observation.get("status")
    if not isinstance(status, str):
        return result("RECONCILE")
    if status in TERMINAL_FAILURE:
        return result("REMOTE_FAILED", status=status)
    if status not in ACTIVE | {"paused", "finished"}:
        return result("RECONCILE")
    if not within_budget:
        return result("TIME_END", status=status)
    if status in ACTIVE:
        return result("POLL_EXISTING", status=status)
    if status == "paused":
        return result("REVIEW_PAUSED", status=status)
    if selected_guid is None:
        return result("CORRELATE_DOWNLOAD", status=status)
    downloads = observation.get("download_files")
    if not isinstance(downloads, list) or any(not isinstance(row, dict) for row in downloads):
        return result("RECONCILE", status=status)
    matches = [row for row in downloads if row.get("guid") == selected_guid]
    if len(matches) != 1:
        return result("RECONCILE", status=status)
    row = matches[0]
    progress = row.get("progress")
    if row.get("status") != "completed" or type(progress) is not int or progress != 100:
        return result("VERIFY_DOWNLOAD", status=status)
    try:
        name = _filename(row.get("file_name"))
    except ValueError:
        return result("REJECT_DOWNLOAD", status=status)
    size = row.get("file_size")
    if type(size) is not int or not 1 <= size <= _MAX_BYTES:
        return result("REJECT_DOWNLOAD", status=status)
    expirations = [value for value in (row.get("expires_at"), observation.get("files_expires_at"))
                   if value is not None]
    if (not expirations or now_ms is None or
            any(type(value) is not int or value <= 0 for value in expirations)):
        return result("VERIFY_EXPIRY", status=status)
    if now_ms >= min(expirations):
        return result("DOWNLOAD_EXPIRED", status=status)
    return result("FETCH_SELECTED_DOWNLOAD", status=status,
                  download={"guid": selected_guid, "file": name, "bytes": size})
