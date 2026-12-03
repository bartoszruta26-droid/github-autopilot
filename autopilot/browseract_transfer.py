"""Local handoff of a selected BrowserAct Cloud download.

An authorized executor has already downloaded the exact correlated artifact
into a dedicated transfer directory. This module never contacts the network,
reads browser credentials, or assumes that a filename proves voice origin.
"""
import os
from pathlib import Path
import re
import tempfile
from autopilot.browseract import reconcile_task
from autopilot.browser_audio import (
    _inbox, _job_id, _snapshot, _source, record_completed_download,
    reconcile_completed_download,
)


def accept_local_transfer(task_id, observation, *, selected_guid, transfer_dir,
                          inbox, job_id, expected_sha256, authorized,
                          within_budget, now_ms):
    """Stage exact bytes, publish atomically, then record a completion marker.

    The expected SHA-256 must come from the authorized transfer executor.
    Caller has independently correlated task, GUID, job and response identity.
    Require separate private, single-writer directories. If marker publication
    fails, keep the complete local file for explicit reconciliation.
    """
    plan = reconcile_task(task_id, observation, authorized=authorized,
                          within_budget=within_budget, selected_guid=selected_guid,
                          now_ms=now_ms)
    if plan["action"] != "FETCH_SELECTED_DOWNLOAD":
        return plan
    job = _job_id(job_id)
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise ValueError("Expected transfer SHA-256")
    src_root, dest_root = _inbox(transfer_dir), _inbox(inbox)
    if src_root == dest_root:
        raise ValueError("Transfer and inbox must be distinct")
    info = plan["download"]
    name, expected_size = info["file"], info["bytes"]
    target = _source(dest_root, name)
    marker = dest_root / (job + ".ready.json")
    if any(p.exists() or p.is_symlink() for p in (target, marker)):
        raise FileExistsError("Existing transfer or receipt requires reconciliation")
    with tempfile.TemporaryDirectory(prefix=".browseract-transfer-", dir=dest_root) as tmp:
        stage = Path(tmp) / name
        with stage.open("xb") as stream:
            size, digest = _snapshot(_source(src_root, name), stream)
        if size != expected_size or digest != expected_sha256:
            raise ValueError("Local transfer differs from expected evidence")
        stage.chmod(0o600)
        os.link(stage, target)
    receipt = record_completed_download(dest_root, name, job_id=job,
                   expected_bytes=expected_size, expected_sha256=expected_sha256)
    return {**plan, "action": "LOCAL_DOWNLOAD_READY", "download": receipt,
            "remoteDownloadGuid": selected_guid}


def recover_local_transfer(task_id, observation, *, selected_guid, inbox,
                           job_id, expected_sha256, authorized, within_budget,
                           observed_at_ms, record_missing=False):
    """Reconcile a historical transfer; never download or copy again.

    observed_at_ms is the trusted time at which the executor selected the
    remote artifact, not a way to extend a signed URL. Only local bytes are
    accessed. Creating a missing marker requires explicit authorization
    and independently observed completion of the original transfer.
    """
    if type(record_missing) is not bool:
        raise ValueError("Invalid receipt recovery mode")
    plan = reconcile_task(task_id, observation, authorized=authorized,
                          within_budget=within_budget, selected_guid=selected_guid,
                          now_ms=observed_at_ms)
    if plan["action"] != "FETCH_SELECTED_DOWNLOAD":
        return plan
    job = _job_id(job_id)
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise ValueError("Expected transfer SHA-256")
    root = _inbox(inbox)
    name, expected_size = plan["download"]["file"], plan["download"]["bytes"]
    path = _source(root, name)
    try:
        size, digest = _snapshot(path)
    except FileNotFoundError:
        return {**plan, "action": "RECONCILE_TRANSFER"}
    if size != expected_size or digest != expected_sha256:
        raise ValueError("Local transfer differs from expected evidence")
    try:
        receipt = reconcile_completed_download(root, name, job_id=job)
    except FileNotFoundError:
        if not record_missing:
            return {**plan, "action": "RECONCILE_RECEIPT"}
        receipt = record_completed_download(root, name, job_id=job,
                       expected_bytes=expected_size, expected_sha256=expected_sha256)
    if receipt["bytes"] != expected_size or receipt["sha256"] != expected_sha256:
        raise ValueError("Recovered receipt differs from expected evidence")
    return {**plan, "action": "LOCAL_DOWNLOAD_READY", "download": receipt,
            "remoteDownloadGuid": selected_guid, "recovered": True}
