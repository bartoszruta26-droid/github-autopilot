"""Plan a browser-only Work operation and resume verified local audio export.

This module does not launch Work or operate a browser. The executor must observe
real capabilities, authorization, response identity and download completion,
and persist WORK_PENDING before clicking.
"""
from autopilot.handoff import handoff_decision
from autopilot.browser_audio import _job_id, _validate_receipt, process_download
from autopilot.audio_export import DEFAULT_BITS, DEFAULT_RATE, FORMATS


def browser_work_decision(packet, *, observed_head, observed_revision,
                          scope_authorized, host, browser_control,
                          export_available, platform_confirmation_required,
                          within_budget, receipt=None):
    """Reuse the existing handoff protocol for a single response download."""
    if not isinstance(packet, dict):
        raise ValueError("Invalid browser handoff")
    job = _job_id(packet.get("jobId"))
    response = packet.get("responseId")
    if (not isinstance(response, str) or not response.strip() or len(response) > 512
            or any(ord(c) < 32 or ord(c) == 127 for c in response)):
        raise ValueError("Invalid response identity")
    if any(type(x) is not bool for x in
           (browser_control, export_available, within_budget)):
        raise ValueError("Expected observed capabilities and budget state")
    matching_receipt = receipt
    if isinstance(receipt, dict) and packet.get("phase") == "WORK_PENDING":
        if receipt.get("jobId") != job or receipt.get("responseId") != response:
            matching_receipt = None
        else:
            try:
                _validate_receipt(receipt.get("download"), job)
            except ValueError:
                matching_receipt = None
    result = handoff_decision(
        packet=packet, observed_head=observed_head, observed_revision=observed_revision,
        scope_authorized=scope_authorized, direct_sufficient=False,
        work_necessary=True, work_available=browser_control and export_available,
        host=host, platform_confirmation_required=platform_confirmation_required,
        receipt=matching_receipt)
    action = result["action"]
    if action not in ("BLOCKED", "RECONCILE") and not within_budget:
        action = "TIME_END"
        result["nextEscalations"] = packet["escalations"]
    elif action == "RETURN_AUTOPILOT":
        action = "EXPORT_AUDIO"
    return {**result, "action": action, "jobId": job, "responseId": response}


def resume_browser_audio(packet, receipt, inbox, output_dir, stem, *,
                         formats=FORMATS, bits=DEFAULT_BITS, rate=DEFAULT_RATE,
                         **observations):
    """Return control after actual verified conversion; never click again.

    A caller must reconcile prior results and record the receipt/manifest in
    the authorized checkpoint. This helper refuses existing output files.
    """
    plan = browser_work_decision(packet, receipt=receipt, **observations)
    if plan["action"] != "EXPORT_AUDIO":
        return plan
    result = process_download(inbox, receipt["download"], output_dir, stem,
                              job_id=plan["jobId"], formats=formats, bits=bits, rate=rate)
    if result["source"]["sha256"] != receipt["download"]["sha256"]:
        raise ValueError("Export source mismatch")
    return {**plan, "action": "CONTINUE_AUTOPILOT", "manifest": result}
