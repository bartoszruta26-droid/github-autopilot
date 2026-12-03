"""Opt-in download of one already correlated BrowserAct Cloud artifact.

The raw task detail must come from an authorized executor and stay in memory.
No API key, cookies, redirect following, proxy or remote task creation.
The approved exact storage host must be independently verified by the operator.
"""
import hashlib
import os
from pathlib import Path
import re
import tempfile
import time
from urllib import error, parse, request
from autopilot.browseract import reconcile_task
from autopilot.browser_audio import _inbox, _source
from autopilot.browseract_client import _NoRedirect


class DownloadError(RuntimeError):
    """Sanitized failure; do not log signed URLs."""


def _approved_url(value, hosts):
    if (not isinstance(hosts, (list, tuple)) or not hosts or
            any(not isinstance(h, str) or not re.fullmatch(
                r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", h) or "." not in h for h in hosts)):
        raise ValueError("Expected explicitly approved exact storage hosts")
    if (not isinstance(value, str) or not 1 <= len(value) <= 8192 or
            any(ord(c) <= 32 or ord(c) >= 127 for c in value) or "\\" in value):
        raise DownloadError("Invalid signed download URL")
    try:
        parts = parse.urlsplit(value)
        if (parts.scheme != "https" or parts.hostname not in hosts or
                parts.netloc != parts.hostname or parts.fragment or not parts.path.startswith("/")):
            raise DownloadError("Unapproved signed download URL")
    except ValueError:
        raise DownloadError("Invalid signed download URL") from None
    return value


def fetch_selected_download(task_id, observation, *, selected_guid, transfer_dir,
                            approved_hosts, authorized, within_budget, timeout=10):
    """One bounded-size HTTPS GET to a preapproved host; no automatic retry.

    timeout bounds socket operations, not the entire wall-clock duration.
    The executor must correlate GUID to response/job before calling, use a
    private single-writer directory, and keep the raw observation private.
    """
    now_ms = time.time_ns() // 1_000_000
    plan = reconcile_task(task_id, observation, authorized=authorized,
                          within_budget=within_budget, selected_guid=selected_guid,
                          now_ms=now_ms)
    if plan["action"] != "FETCH_SELECTED_DOWNLOAD":
        return plan
    if type(timeout) is not int or not 1 <= timeout <= 30:
        raise ValueError("Expected 1–30 second socket timeout")
    row = next(r for r in observation["download_files"] if r.get("guid") == selected_guid)
    url = _approved_url(row.get("download_url"), approved_hosts)
    info = plan["download"]
    root = _inbox(transfer_dir)
    target = _source(root, info["file"])
    if target.exists() or target.is_symlink():
        raise FileExistsError("Existing transfer requires reconciliation")
    req = request.Request(url, method="GET", headers={"Accept-Encoding":"identity"})
    digest = hashlib.sha256()
    size = 0
    with tempfile.TemporaryDirectory(prefix=".browseract-get-", dir=root) as tmp:
        stage = Path(tmp) / info["file"]
        try:
            opener = request.build_opener(request.ProxyHandler({}), _NoRedirect())
            with opener.open(req, timeout=timeout) as response, stage.open("xb") as stream:
                if response.status != 200:
                    raise DownloadError("Unexpected transfer HTTP status")
                if response.headers.get("Content-Encoding","identity").lower() != "identity":
                    raise DownloadError("Unexpected content encoding")
                while chunk := response.read(1024 * 1024):
                    size += len(chunk)
                    if size > info["bytes"]:
                        raise DownloadError("Transfer exceeds expected size")
                    digest.update(chunk)
                    stream.write(chunk)
        except error.HTTPError as exc:
            status = exc.code
            exc.close()
            raise DownloadError("Transfer HTTP status " + str(status)) from None
        except (error.URLError, OSError):
            raise DownloadError("Transfer failed") from None
        if size != info["bytes"]:
            raise DownloadError("Incomplete transfer")
        os.link(stage, target)
    return {**plan, "action":"TRANSFER_DOWNLOADED", "sha256":digest.hexdigest(),
            "observedAtMs":now_ms}
