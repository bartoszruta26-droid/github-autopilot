"""Plan a browser-only Work operation and resume verified local audio export.

This module does not launch Work or operate a browser. The executor must observe
real capabilities, authorization, response identity and download completion,
and persist WORK_PENDING before clicking.
"""
from autopilot.handoff import handoff_decision
from autopilot.browser_audio import _job_id, _validate_receipt, process_download, _process_download
from autopilot.audio_export import DEFAULT_BITS, DEFAULT_RATE, DEFAULT_FORMATS, FORMATS, _deadline, _remaining
from autopilot.audio_recovery import verify_imported_export, _verify_imported_export


def select_browser_provider(candidates):
    """Select a capability-proven provider from independently observed facts.

    This helper does not discover, connect or invoke host tools.
    """
    if not isinstance(candidates, (list, tuple)):
        raise ValueError("Expected browser candidates")
    flags = ("available", "authorized", "sessionMatches", "control",
             "export", "fileAccessible")
    seen, eligible, deferred = set(), [], []
    for row in candidates:
        if not isinstance(row, dict):
            raise ValueError("Invalid browser candidate")
        name, evidence = row.get("name"), row.get("evidence")
        if (not isinstance(name, str) or not name.strip() or len(name) > 128
                or name != name.strip() or any(ord(c) < 32 or ord(c) == 127 for c in name)
                or not isinstance(evidence, str) or not evidence.strip()
                or len(evidence) > 2000):
            raise ValueError("Invalid browser identity or evidence")
        key = name.casefold()
        if key in seen:
            raise ValueError("Duplicate browser provider")
        seen.add(key)
        if any(type(row.get(flag)) is not bool for flag in flags):
            raise ValueError("Expected observed capability flags")
        missing = [flag for flag in flags if not row[flag]]
        if missing:
            deferred.append({"name": name, "missing": missing})
        else:
            eligible.append(name)
    preference = {"browser": 0, "browseract": 1}
    eligible.sort(key=lambda name: (preference.get(name.casefold(), 2), name.casefold()))
    deferred.sort(key=lambda row: row["name"].casefold())
    return {"provider": eligible[0] if eligible else None,
            "eligible": eligible, "deferred": deferred}


def browser_work_decision(packet, *, observed_head, observed_revision,
                          scope_authorized, host, browser_control,
                          export_available, platform_confirmation_required,
                          within_budget, receipt=None, browser_candidates=None):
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
    selection = None if browser_candidates is None else select_browser_provider(browser_candidates)
    work_available = (browser_control and export_available) if selection is None else selection['provider'] is not None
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
        work_necessary=True, work_available=work_available,
        host=host, platform_confirmation_required=platform_confirmation_required,
        receipt=matching_receipt)
    action = result["action"]
    if action not in ("BLOCKED", "RECONCILE") and not within_budget:
        action = "TIME_END"
        result["nextEscalations"] = packet["escalations"]
    elif action == "RETURN_AUTOPILOT":
        action = "EXPORT_AUDIO"
    return {**result, "action": action, "jobId": job, "responseId": response,
            "browserProvider": None if selection is None else selection["provider"]}


def resume_browser_audio(packet, receipt, inbox, output_dir, stem, *,
                         formats=DEFAULT_FORMATS, bits=DEFAULT_BITS, rate=DEFAULT_RATE,
                         budget_seconds=300, bwe=None, **observations):
    """Return control after actual verified conversion; never click again.

    A caller must reconcile prior results and record the receipt/manifest in
    the authorized checkpoint. This helper refuses existing output files.
    """
    return _resume_browser_audio(packet, receipt, inbox, output_dir, stem,
                                 formats=formats, bits=bits, rate=rate,
                                 deadline=_deadline(budget_seconds), bwe=bwe, **observations)


def _resume_browser_audio(packet, receipt, inbox, output_dir, stem, *,
                          formats, bits, rate, deadline, bwe=None, **observations):
    _remaining(deadline)
    plan = browser_work_decision(packet, receipt=receipt, **observations)
    if plan["action"] != "EXPORT_AUDIO":
        return plan
    result = _process_download(inbox, receipt["download"], output_dir, stem,
                               job_id=plan["jobId"], formats=formats, bits=bits,
                               rate=rate, deadline=deadline, bwe=bwe)
    if result["source"]["sha256"] != receipt["download"]["sha256"]:
        raise ValueError("Export source mismatch")
    return {**plan, "action": "CONTINUE_AUTOPILOT", "manifest": result}


def recover_browser_audio(packet, receipt, output_dir, stem, *,
                          formats=DEFAULT_FORMATS, bits=DEFAULT_BITS, rate=DEFAULT_RATE,
                          budget_seconds=300, expected_bwe=None, **observations):
    """Explicit read-only recovery of a previously exported, trusted batch.

    Use only after observing that conversion may already have completed.
    Do not call a new export on RECONCILE_OUTPUT; inspect the saved operation.
    Authorization, HEAD, revision and matching receipt are checked first.
    """
    return _recover_browser_audio(packet, receipt, output_dir, stem,
                                  formats=formats, bits=bits, rate=rate,
                                  deadline=_deadline(budget_seconds), expected_bwe=expected_bwe, **observations)


def _recover_browser_audio(packet, receipt, output_dir, stem, *,
                           formats, bits, rate, deadline, expected_bwe=None, **observations):
    _remaining(deadline)
    plan = browser_work_decision(packet, receipt=receipt, **observations)
    if plan["action"] != "EXPORT_AUDIO":
        return plan
    try:
        manifest = _verify_imported_export(output_dir, stem,
                    source_sha256=receipt["download"]["sha256"],
                    formats=formats, bits=bits, rate=rate, deadline=deadline,
                    expected_bwe=expected_bwe)
    except FileNotFoundError:
        _remaining(deadline)
        return {**plan, "action": "RECONCILE_OUTPUT"}
    _remaining(deadline)
    return {**plan, "action": "CONTINUE_AUTOPILOT", "manifest": manifest,
            "recovered": True}
