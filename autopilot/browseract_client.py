"""Opt-in, read-only BrowserAct Cloud v3 status/metadata client.

No creation, cancellation, retry, redirection or download. The caller must
explicitly authorize contacting BrowserAct and supply an existing task ID.
Only minimized metadata leaves this function; signed URLs are discarded.
"""
import json
from http.client import HTTPException
from urllib import error, request
from autopilot.browseract import _identifier
from autopilot.browser_audio import _unique_pairs

_API = "https://api.browseract.com/v3/bots/runs/"
_MAX_RESPONSE = 1024 * 1024


class BrowserActReadError(RuntimeError):
    """Sanitized failure; do not log the remote response or credentials."""


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _metadata(value, task_id, details):
    if (not isinstance(value, dict) or value.get("task_id") != task_id
            or not isinstance(value.get("status"), str)
            or len(value["status"]) > 32):
        raise BrowserActReadError("Invalid or mismatched task observation")
    result = {"task_id": task_id, "status": value["status"]}
    if details:
        expiration = value.get("files_expires_at")
        if expiration is not None:
            result["files_expires_at"] = expiration if type(expiration) is int else "invalid"
        rows = value.get("download_files")
        if rows is not None:
            if not isinstance(rows, list) or len(rows) > 1024:
                raise BrowserActReadError("Invalid download metadata")
            cleaned = []
            for row in rows:
                if not isinstance(row, dict):
                    raise BrowserActReadError("Invalid download metadata")
                item = {}
                for key in ("guid", "file_name", "file_size", "status", "progress", "expires_at"):
                    if key in row:
                        v = row[key]
                        item[key] = v if (type(v) is int or
                            (isinstance(v, str) and len(v) <= 255)) else None
                cleaned.append(item)
            result["download_files"] = cleaned
    return result


def _read_task_raw(task_id, *, api_key, authorized, within_budget,
              details=False, timeout=10):
    """Fetch one observation from the documented API. No automatic retries.

    Set timeout to at most the remaining budget. A socket timeout is not a
    guaranteed end-to-end deadline. No network request occurs on denied scope.
    """
    if any(type(v) is not bool for v in (authorized, within_budget, details)):
        raise ValueError("Invalid observation flags")
    if not authorized:
        raise PermissionError("BrowserAct read is not authorized")
    if not within_budget:
        raise TimeoutError("No remaining BrowserAct budget")
    if not _identifier(task_id):
        raise ValueError("Invalid task identity")
    if (not isinstance(api_key, str) or not 1 <= len(api_key) <= 4096
            or any(not 33 <= ord(c) <= 126 for c in api_key)):
        raise ValueError("Invalid BrowserAct API credential")
    if type(timeout) is not int or not 1 <= timeout <= 30:
        raise ValueError("Expected 1–30 second socket timeout")
    url = _API + task_id + ("" if details else "/status")
    req = request.Request(url, method="GET", headers={
        "Authorization": "Bearer " + api_key, "Accept": "application/json"})
    try:
        # Explicitly refuse redirects, preventing credential transfer to a
        # different host. Only this fixed HTTPS endpoint is addressed.
        opener = request.build_opener(_NoRedirect(), request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as response:
            if response.status != 200:
                raise BrowserActReadError("Unexpected BrowserAct HTTP status")
            raw = response.read(_MAX_RESPONSE + 1)
    except error.HTTPError as exc:
        status = exc.code
        exc.close()
        raise BrowserActReadError("BrowserAct HTTP status " + str(status)) from None
    except (error.URLError, OSError, HTTPException):
        raise BrowserActReadError("BrowserAct transport failed") from None
    if len(raw) > _MAX_RESPONSE:
        raise BrowserActReadError("BrowserAct response exceeds limit")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, UnicodeError, RecursionError):
        raise BrowserActReadError("Invalid BrowserAct JSON response") from None
    _metadata(value, task_id, details)
    return value


def read_task(task_id, *, api_key, authorized, within_budget,
              details=False, timeout=10):
    """Return sanitized metadata only; never expose raw signed URLs."""
    value = _read_task_raw(task_id, api_key=api_key, authorized=authorized,
                          within_budget=within_budget, details=details, timeout=timeout)
    return _metadata(value, task_id, details)
