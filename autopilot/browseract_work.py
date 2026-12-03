"""Bind an observed BrowserAct artifact to a pending AutoPilot Work handoff.

This module never operates a browser or asserts the origin of a voice. The
executor must independently observe the response/job and remote task/GUID
correlation, persist the binding, and obtain an actual transfer result.
"""
from autopilot.browseract import _identifier, reconcile_task
from autopilot.browseract_transfer import accept_local_transfer
from autopilot.browser_work import browser_work_decision

_IDENTITY = ("taskId", "operationKey", "revision", "head", "jobId", "responseId")


def _pending(packet, observations):
    plan = browser_work_decision(packet, **observations)
    if plan["action"] != "VERIFY_WORK" or packet["phase"] != "WORK_PENDING":
        raise ValueError("Expected current authorized pending Work handoff")


def bind_download(packet, *, remote_task_id, selected_guid, observed_job_id,
                  observed_response_id, **observations):
    """Record the independently observed correlation, not an origin claim."""
    _pending(packet, observations)
    if (observed_job_id != packet["jobId"] or observed_response_id != packet["responseId"]
            or not _identifier(remote_task_id) or not _identifier(selected_guid)):
        raise ValueError("BrowserAct artifact correlation mismatch")
    return {**{k: packet[k] for k in _IDENTITY},
            "remoteTaskId": remote_task_id, "remoteDownloadGuid": selected_guid}


def complete_bound_transfer(packet, binding, transfer_result, *, transfer_dir,
                            inbox, **observations):
    """Validate the saved binding and actual transfer, then create a receipt."""
    _pending(packet, observations)
    if (not isinstance(binding, dict) or set(binding) !=
            set(_IDENTITY) | {"remoteTaskId", "remoteDownloadGuid"} or
            type(binding.get("revision")) is not int or
            any(binding[k] != packet[k] for k in _IDENTITY)):
        raise ValueError("Stale or mismatched BrowserAct binding")
    task, guid = binding["remoteTaskId"], binding["remoteDownloadGuid"]
    if not _identifier(task) or not _identifier(guid):
        raise ValueError("Invalid bound remote identity")
    if (not isinstance(transfer_result, dict) or
            transfer_result.get("action") != "TRANSFER_DOWNLOADED" or
            transfer_result.get("remoteTaskId") != task):
        raise ValueError("Expected matching completed transfer")
    observed = transfer_result.get("observation")
    at = transfer_result.get("observedAtMs")
    plan = reconcile_task(task, observed, authorized=True, within_budget=True,
                          selected_guid=guid, now_ms=at)
    if (plan["action"] != "FETCH_SELECTED_DOWNLOAD" or
            plan["download"] != transfer_result.get("download")):
        raise ValueError("Transfer observation differs from binding")
    result = accept_local_transfer(task, observed, selected_guid=guid,
                transfer_dir=transfer_dir, inbox=inbox, job_id=packet["jobId"],
                expected_sha256=transfer_result.get("sha256"), authorized=True,
                within_budget=True, now_ms=at)
    if result["action"] != "LOCAL_DOWNLOAD_READY":
        raise ValueError("Local transfer not ready")
    return {**{k: packet[k] for k in _IDENTITY}, "verified": True,
            "evidence": ["bound BrowserAct task and GUID; local size and SHA-256 verified"],
            "download": result["download"], "remoteTaskId": task,
            "remoteDownloadGuid": guid}
