"""Use the local BrowserAct executor only for a current pending Work operation."""
from pathlib import Path
from autopilot.browser_work import browser_work_decision
from autopilot.browseract_executor import observe_state, click_once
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
