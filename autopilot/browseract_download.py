"""Opt-in download of one already correlated BrowserAct Cloud artifact.

The raw task detail must come from an authorized executor and stay in memory.
No API key, cookies, redirect following, proxy or remote task creation.
The approved exact storage host must be independently verified by the operator.
"""
import hashlib
import json
from http.client import HTTPException
import os
from pathlib import Path
import re
import tempfile
import time
from urllib import error, parse, request
from autopilot.browseract import reconcile_task, _identifier
from autopilot.browser_audio import _inbox, _source, _open_regular, _snapshot, _unique_pairs
from autopilot.browseract_client import _NoRedirect, _read_task_raw


_EVIDENCE_NAME = ".browseract-transfer.json"
_MAX_EVIDENCE_BYTES = 16384


class DownloadError(RuntimeError):
    """Sanitized failure; do not log signed URLs."""


class DownloadBudgetExpired(DownloadError):
    """The local transfer budget expired before publication."""


def _deadline(seconds):
    if type(seconds) is not int or not 1 <= seconds <= 300:
        raise ValueError("Expected 1–300 seconds of transfer budget")
    return time.monotonic() + seconds


def _check_deadline(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise DownloadBudgetExpired("Transfer budget expired")
    return remaining


def _socket_timeout(timeout, deadline):
    if type(timeout) is not int or not 1 <= timeout <= 30:
        raise ValueError("Expected 1–30 second socket timeout")
    remaining = int(_check_deadline(deadline))
    if remaining < 1:
        raise DownloadBudgetExpired("Insufficient transfer budget")
    return min(timeout, remaining)


def _validate_hosts(hosts):
    # DNS names only: no IP literals, wildcards, empty or oversized labels,
    # local-only suffixes, or numeric final labels (ambiguous IPv4 syntax).
    if not isinstance(hosts, (list, tuple)) or not 1 <= len(hosts) <= 64:
        raise ValueError("Expected explicitly approved exact storage hosts")
    for host in hosts:
        if not isinstance(host, str) or len(host) > 253:
            raise ValueError("Invalid approved storage hostname")
        labels = host.split(".")
        if (len(labels) < 2 or not all(re.fullmatch(
                r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in labels) or not re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]{1,59}", labels[-1])
                or labels[-1] in {"localhost", "local", "internal", "lan", "home", "onion"}):
            raise ValueError("Invalid approved storage hostname")


def _approved_url(value, hosts):
    _validate_hosts(hosts)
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
                            approved_hosts, authorized, within_budget, timeout=10,
                            budget_seconds=60):
    """One bounded-size HTTPS GET to a preapproved host; no automatic retry.

    The monotonic budget is checked before and after each blocking read and
    before publication. Socket operations can still overrun the deadline.
    """
    return _fetch_selected(task_id, observation, selected_guid=selected_guid,
        transfer_dir=transfer_dir, approved_hosts=approved_hosts, authorized=authorized,
        within_budget=within_budget, timeout=timeout, deadline=_deadline(budget_seconds))


def _fetch_selected(task_id, observation, *, selected_guid, transfer_dir,
                    approved_hosts, authorized, within_budget, timeout, deadline):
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
    timeout = _socket_timeout(timeout, deadline)
    row = next(r for r in observation["download_files"] if r.get("guid") == selected_guid)
    url = _approved_url(row.get("download_url"), approved_hosts)
    info = plan["download"]
    root = _inbox(transfer_dir)
    target = _source(root, info["file"])
    evidence = root / _EVIDENCE_NAME
    if any(p.exists() or p.is_symlink() for p in (target, evidence)):
        raise FileExistsError("Existing transfer requires reconciliation")
    req = request.Request(url, method="GET", headers={"Accept-Encoding":"identity"})
    digest = hashlib.sha256()
    size = 0
    with tempfile.TemporaryDirectory(prefix=".browseract-get-", dir=root) as tmp:
        stage = Path(tmp) / info["file"]
        try:
            opener = request.build_opener(request.ProxyHandler({}), _NoRedirect())
            with opener.open(req, timeout=_socket_timeout(timeout, deadline)) as response, stage.open("xb") as stream:
                _check_deadline(deadline)
                if response.status != 200:
                    raise DownloadError("Unexpected transfer HTTP status")
                if response.headers.get("Content-Encoding","identity").lower() != "identity":
                    raise DownloadError("Unexpected content encoding")
                read = getattr(response, "read1", response.read)
                while True:
                    _check_deadline(deadline)
                    chunk = read(1024 * 1024)
                    _check_deadline(deadline)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > info["bytes"]:
                        raise DownloadError("Transfer exceeds expected size")
                    digest.update(chunk)
                    stream.write(chunk)
        except error.HTTPError as exc:
            status = exc.code
            exc.close()
            raise DownloadError("Transfer HTTP status " + str(status)) from None
        except (error.URLError, OSError, HTTPException):
            raise DownloadError("Transfer failed") from None
        if size != info["bytes"]:
            raise DownloadError("Incomplete transfer")
        selected = {k: row[k] for k in ("guid", "file_name", "file_size", "status",
                    "progress", "expires_at") if k in row}
        observed = {"task_id": task_id, "status": plan["status"], "download_files": [selected]}
        if "files_expires_at" in observation:
            observed["files_expires_at"] = observation["files_expires_at"]
        result = {**plan, "action":"TRANSFER_DOWNLOADED", "sha256":digest.hexdigest(),
                  "observedAtMs":now_ms, "observation":observed}
        # Publish evidence before the file, never overwrite. A marker without
        # its file is incomplete, not permission to re-fetch. This is not a
        # crash-durable transaction across files or a multi-writer lock.
        evidence_stage = Path(tmp) / _EVIDENCE_NAME
        evidence_stage.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        _check_deadline(deadline)
        evidence_stage.chmod(0o600)
        stage.chmod(0o600)
        os.link(evidence_stage, evidence)
        os.link(stage, target)
    return result


def fetch_task_download(task_id, *, selected_guid, api_key, transfer_dir,
                        approved_hosts, authorized, within_budget, timeout=10,
                        budget_seconds=60):
    """Read one existing task and fetch one explicitly correlated artifact.

    Raw task details stay inside this call. The API key is used only for the
    metadata request and is never passed to the storage transfer function.
    """
    if any(type(v) is not bool for v in (authorized, within_budget)):
        raise ValueError("Invalid authorization or budget")
    if not authorized:
        raise PermissionError("BrowserAct transfer not authorized")
    if not within_budget:
        raise TimeoutError("No remaining BrowserAct budget")
    if not _identifier(selected_guid):
        raise ValueError("Expected correlated download GUID")
    _validate_hosts(approved_hosts)
    _inbox(transfer_dir)
    deadline = _deadline(budget_seconds)
    observation = _read_task_raw(task_id, api_key=api_key, authorized=authorized,
                   within_budget=within_budget, details=True,
                   timeout=_socket_timeout(timeout, deadline))
    _check_deadline(deadline)
    return _fetch_selected(task_id, observation, selected_guid=selected_guid,
                  transfer_dir=transfer_dir, approved_hosts=approved_hosts,
                  authorized=authorized, within_budget=within_budget, timeout=timeout,
                  deadline=deadline)


def recover_download_evidence(task_id, *, selected_guid, transfer_dir,
                              authorized, within_budget):
    """Read saved transfer evidence and verify exact local bytes, without HTTP.

    The caller must independently verify the saved binding and authorization.
    A marker is not a signature and does not prove remote origin.
    """
    if any(type(x) is not bool for x in (authorized, within_budget)):
        raise ValueError("Invalid authorization or budget")
    if not authorized:
        raise PermissionError("Transfer recovery not authorized")
    if not within_budget:
        raise TimeoutError("No remaining transfer budget")
    if not _identifier(task_id) or not _identifier(selected_guid):
        raise ValueError("Invalid remote identity")
    root = _inbox(transfer_dir)
    with _open_regular(root / _EVIDENCE_NAME) as stream:
        raw = stream.read(_MAX_EVIDENCE_BYTES + 1)
    if len(raw) > _MAX_EVIDENCE_BYTES:
        raise ValueError("Transfer evidence exceeds limit")
    saved = json.loads(raw, object_pairs_hook=_unique_pairs)
    if not isinstance(saved, dict) or set(saved) != {
            "action", "remoteTaskId", "status", "download", "sha256",
            "observedAtMs", "observation"} or saved["action"] != "TRANSFER_DOWNLOADED":
        raise ValueError("Invalid transfer evidence")
    obs = saved["observation"]
    if (not isinstance(obs, dict) or set(obs) - {
            "task_id", "status", "download_files", "files_expires_at"}):
        raise ValueError("Invalid saved observation")
    rows = obs.get("download_files")
    if (not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict)
            or set(rows[0]) - {"guid", "file_name", "file_size", "status", "progress", "expires_at"}):
        raise ValueError("Invalid saved download metadata")
    plan = reconcile_task(task_id, obs, authorized=True, within_budget=True,
                selected_guid=selected_guid, now_ms=saved["observedAtMs"])
    if (plan["action"] != "FETCH_SELECTED_DOWNLOAD" or saved["remoteTaskId"] != task_id
            or saved["status"] != plan["status"] or saved["download"] != plan["download"]):
        raise ValueError("Transfer evidence identity mismatch")
    expected = saved["sha256"]
    if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("Invalid saved digest")
    size, digest = _snapshot(_source(root, plan["download"]["file"]))
    if size != plan["download"]["bytes"] or digest != expected:
        raise ValueError("Transfer evidence differs from local file")
    return saved
