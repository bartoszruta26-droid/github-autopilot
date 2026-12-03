"""Use the local BrowserAct executor only for a current pending Work operation."""
from pathlib import Path
import re
from autopilot.browser_work import browser_work_decision, resume_browser_audio, recover_browser_audio, _resume_browser_audio, _recover_browser_audio
from autopilot.audio_export import DEFAULT_BITS, DEFAULT_RATE, DEFAULT_FORMATS, FORMATS, _deadline, _remaining
from autopilot.browseract_executor import observe_state, click_once, inspect_click_journal
from autopilot.browser_audio import record_completed_download, reconcile_completed_download, _reconcile_completed_download, _MAX_BYTES, _inbox, _source, _snapshot
from autopilot.browseract_session import prepare_local_session, read_local_session


def _work_gate(packet, observations, *, observed_job_id, observed_response_id,
               session_matches, guide_verified, exclusive_session):
    plan = browser_work_decision(packet, **observations)
    if plan["action"] != "VERIFY_WORK" or packet["phase"] != "WORK_PENDING":
        raise ValueError("Expected current authorized pending Work handoff")
    if (observations.get("host") != "WORK"
            or observations.get("platform_confirmation_required") is not False
            or observations.get("browser_control") is not True
            or observations.get("export_available") is not True):
        raise PermissionError("Existing authorized Work browser and export required")
    if observations.get("browser_candidates") is not None:
        provider = plan["browserProvider"]
        if not isinstance(provider, str) or provider.casefold() != "browseract":
            raise ValueError("BrowserAct is not the selected capable provider")
    if (observed_job_id != packet["jobId"] or observed_response_id != packet["responseId"]
            or any(v is not True for v in (session_matches, guide_verified, exclusive_session))):
        raise ValueError("Live response, runtime guide or exclusive session not verified")


def prepare_work_session(packet, *, session, expected_url, journal_dir, inbox,
                         observed_job_id, observed_response_id, session_matches,
                         guide_verified, exclusive_session, **observations):
    """Persist binding only after real capability and correlation checks."""
    _work_gate(packet, observations, observed_job_id=observed_job_id,
               observed_response_id=observed_response_id, session_matches=session_matches,
               guide_verified=guide_verified, exclusive_session=exclusive_session)
    return prepare_local_session(packet, session=session, expected_url=expected_url,
                journal_dir=journal_dir, inbox=inbox, authorized=True, correlation_verified=True)


def observe_work_state(packet, *, session, expected_url, journal_dir, inbox,
                       observed_job_id, observed_response_id, session_matches,
                       guide_verified, exclusive_session, budget_seconds=10, **observations):
    """Read current browser state privately, without selecting or clicking a control."""
    _work_gate(packet, observations, observed_job_id=observed_job_id,
               observed_response_id=observed_response_id, session_matches=session_matches,
               guide_verified=guide_verified, exclusive_session=exclusive_session)
    read_local_session(packet, session=session, expected_url=expected_url,
                       journal_dir=journal_dir, inbox=inbox, authorized=True)
    return observe_state(session=session, expected_url=expected_url, authorized=True,
                         within_budget=True, guide_verified=True, budget_seconds=budget_seconds)


def click_work_control(packet, snapshot, *, session, expected_url, journal_dir, inbox,
                       observed_job_id, observed_response_id, session_matches,
                       guide_verified, exclusive_session, action, index, label,
                       budget_seconds=20, **observations):
    """Execute one newly selected, independently correlated control. Never replay."""
    _work_gate(packet, observations, observed_job_id=observed_job_id,
               observed_response_id=observed_response_id, session_matches=session_matches,
               guide_verified=guide_verified, exclusive_session=exclusive_session)
    read_local_session(packet, session=session, expected_url=expected_url,
                       journal_dir=journal_dir, inbox=inbox, authorized=True)
    if any(Path(inbox).iterdir()):
        raise FileExistsError("Existing download requires reconciliation before another click")
    return click_once(snapshot, session=session, expected_url=expected_url,
                    response_id=packet["responseId"], job_id=packet["jobId"],
                    action=action, index=index, label=label, journal_dir=journal_dir,
                    authorized=True, within_budget=True, guide_verified=True,
                    correlation_verified=True, confirmation_required=False,
                    export_verified=True, budget_seconds=budget_seconds)



def _observed_download_context(packet, observations, *, session, expected_url, journal_dir,
                      inbox, observed_job_id, observed_response_id, download_action,
                      download_completed, file_correlated, expected_bytes):
    # A completed local download can be received after leaving Work; it does not
    # require any browser access. The current task and authorization still apply.
    plan = browser_work_decision(packet, **observations)
    if plan["action"] != "VERIFY_WORK" or packet["phase"] != "WORK_PENDING":
        raise ValueError("Expected current authorized pending Work handoff")
    if observations.get("platform_confirmation_required") is not False:
        raise PermissionError("Platform confirmation required")
    if (observed_job_id != packet["jobId"] or observed_response_id != packet["responseId"]
            or download_completed is not True or file_correlated is not True):
        raise ValueError("Actual completed download correlation required")
    if type(expected_bytes) is not int or not 1 <= expected_bytes <= _MAX_BYTES:
        raise ValueError("Exact independently observed download size required")
    read_local_session(packet, session=session, expected_url=expected_url,
                       journal_dir=journal_dir, inbox=inbox, authorized=True)
    evidence = inspect_click_journal(session=session, expected_url=expected_url,
                    response_id=packet["responseId"], job_id=packet["jobId"],
                    action=download_action, journal_dir=journal_dir, authorized=True)
    if evidence["action"] not in ("CLICK_COMMAND_RETURNED", "RECONCILE_CLICK"):
        raise ValueError("Missing associated click journal")
    return evidence["action"]


def _download_context(packet, observations, *, expected_sha256, **context):
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise ValueError("Expected SHA-256 from the trusted local executor")
    return _observed_download_context(packet, observations, **context)


def probe_work_download(packet, *, session, expected_url, journal_dir, inbox,
                        observed_job_id, observed_response_id, download_action,
                        download_completed, file_correlated, filename,
                        expected_bytes, **observations):
    """Hash the explicitly correlated completed file, without publishing a receipt.

    Completion and response correlation are independent observations. This
    read-only probe supplies a local digest, not a proof of remote origin.
    Record must subsequently verify the same size and digest again.
    """
    state = _observed_download_context(packet, observations, session=session,
                expected_url=expected_url, journal_dir=journal_dir, inbox=inbox,
                observed_job_id=observed_job_id, observed_response_id=observed_response_id,
                download_action=download_action, download_completed=download_completed,
                file_correlated=file_correlated, expected_bytes=expected_bytes)
    size, digest = _snapshot(_source(_inbox(inbox), filename))
    if size != expected_bytes:
        raise ValueError("Local file differs from observed completed size")
    return {"action": "LOCAL_DOWNLOAD_PROBED", "jobId": packet["jobId"],
            "responseId": packet["responseId"], "file": filename,
            "bytes": size, "sha256": digest, "commandState": state,
            "receiptCreated": False}


def _receipt(packet, download, command_state):
    return {**{k: packet[k] for k in ("taskId", "operationKey", "revision", "head",
                                     "jobId", "responseId")},
            "verified": True, "download": download, "provider": "BrowserAct local CLI",
            "evidence": ["independently observed response-correlated completed download",
                         "local source size and SHA-256 verified", command_state]}


def complete_work_download(packet, *, session, expected_url, journal_dir, inbox,
                           observed_job_id, observed_response_id, download_action,
                           download_completed, file_correlated, filename,
                           expected_bytes, expected_sha256, **observations):
    """Record an actual completed local download, never infer it from a click."""
    state = _download_context(packet, observations, session=session, expected_url=expected_url,
                journal_dir=journal_dir, inbox=inbox, observed_job_id=observed_job_id,
                observed_response_id=observed_response_id, download_action=download_action,
                download_completed=download_completed, file_correlated=file_correlated,
                expected_bytes=expected_bytes, expected_sha256=expected_sha256)
    download = record_completed_download(inbox, filename, job_id=packet["jobId"],
                        expected_bytes=expected_bytes, expected_sha256=expected_sha256)
    return _receipt(packet, download, state)


def recover_work_download(packet, *, session, expected_url, journal_dir, inbox,
                          observed_job_id, observed_response_id, download_action,
                          download_completed, file_correlated, filename,
                          expected_bytes, expected_sha256, budget_seconds=300, **observations):
    """Read an existing receipt and local source, never replay a click or write."""
    return _recover_work_download(packet, session=session, expected_url=expected_url,
                journal_dir=journal_dir, inbox=inbox, observed_job_id=observed_job_id,
                observed_response_id=observed_response_id, download_action=download_action,
                download_completed=download_completed, file_correlated=file_correlated,
                filename=filename, expected_bytes=expected_bytes,
                expected_sha256=expected_sha256, deadline=_deadline(budget_seconds), **observations)


def _recover_work_download(packet, *, session, expected_url, journal_dir, inbox,
                           observed_job_id, observed_response_id, download_action,
                           download_completed, file_correlated, filename,
                           expected_bytes, expected_sha256, deadline, **observations):
    _remaining(deadline)
    state = _download_context(packet, observations, session=session, expected_url=expected_url,
                journal_dir=journal_dir, inbox=inbox, observed_job_id=observed_job_id,
                observed_response_id=observed_response_id, download_action=download_action,
                download_completed=download_completed, file_correlated=file_correlated,
                expected_bytes=expected_bytes, expected_sha256=expected_sha256)
    download = _reconcile_completed_download(inbox, filename, job_id=packet["jobId"], deadline=deadline)
    if (download["bytes"], download["sha256"]) != (expected_bytes, expected_sha256):
        raise ValueError("Recovered receipt differs from observed download")
    return _receipt(packet, download, state)


def export_work_download(packet, *, session, expected_url, journal_dir, inbox,
                         observed_job_id, observed_response_id, download_action,
                         download_completed, file_correlated, filename,
                         expected_bytes, expected_sha256, output_dir, stem,
                         output_authorized, recover=False, formats=DEFAULT_FORMATS,
                         bits=DEFAULT_BITS, rate=DEFAULT_RATE, budget_seconds=300,
                         bwe=None, expected_bwe=None, **observations):
    """Convert or recover an existing bound receipt. No new browser operations.

    The output root must be a separately authorized existing directory. Never
    overwrite previous output; only explicit recover may inspect it.
    """
    if output_authorized is not True:
        raise PermissionError("Audio output not authorized")
    if type(recover) is not bool:
        raise ValueError("Invalid recovery choice")
    if (recover and bwe is not None) or (not recover and expected_bwe is not None):
        raise ValueError("BWE execution and recovery evidence are separate options")
    deadline = _deadline(budget_seconds)
    root = Path(output_dir)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected existing dedicated output directory")
    root = root.resolve(strict=True)
    for value in (journal_dir, inbox):
        other = Path(value).resolve(strict=True)
        if root == other or root in other.parents or other in root.parents:
            raise ValueError("Output must be separate from inbox and journal")
    receipt = _recover_work_download(packet, session=session, expected_url=expected_url,
                journal_dir=journal_dir, inbox=inbox, observed_job_id=observed_job_id,
                observed_response_id=observed_response_id, download_action=download_action,
                download_completed=download_completed, file_correlated=file_correlated,
                filename=filename, expected_bytes=expected_bytes,
                expected_sha256=expected_sha256, deadline=deadline, **observations)
    _remaining(deadline)
    if recover:
        return _recover_browser_audio(packet, receipt, root, stem, formats=formats,
                                      bits=bits, rate=rate, deadline=deadline, expected_bwe=expected_bwe, **observations)
    return _resume_browser_audio(packet, receipt, inbox, root, stem, formats=formats,
                                 bits=bits, rate=rate, deadline=deadline, bwe=bwe, **observations)
