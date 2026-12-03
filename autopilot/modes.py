"""Advisory execution mode routing, not a host permission mechanism."""
import re

MODES = frozenset({"AUTO", "ASK", "PLAN", "ARCHITECT", "ACT", "EDIT"})


def mode_decision(mode, *, write_authorized=False, scope_confirmed=False,
                  planned_head=None, observed_head=None, plan_ready=False,
                  design_required=False, design_ready=False,
                  platform_confirmation_required=False):
    """Choose one phase from independently observed inputs; never grant access."""
    if not isinstance(mode, str) or mode not in MODES:
        raise ValueError("Invalid execution mode")
    for flag in (write_authorized, scope_confirmed, plan_ready,
                 design_required, design_ready, platform_confirmation_required):
        if type(flag) is not bool:
            raise ValueError("Expected boolean phase evidence")
    for sha in (planned_head, observed_head):
        if sha is not None and (not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha)):
            raise ValueError("Expected full Git commit SHA")

    def result(phase, reason, ready=False):
        return {"mode": phase, "reason": reason, "writeReady": ready}

    if mode in {"ASK", "PLAN", "ARCHITECT"}:
        return result(mode, "READ_ONLY_MODE")
    if not write_authorized:
        return result("PLAN", "WRITE_NOT_AUTHORIZED")
    if not scope_confirmed:
        return result("PLAN", "SCOPE_UNCONFIRMED")
    if observed_head is None or planned_head is None:
        return result("PLAN", "HEAD_UNCONFIRMED")
    if observed_head != planned_head:
        return result("PLAN", "STALE_PLAN")
    if not plan_ready:
        return result("PLAN", "PLAN_REQUIRED")
    if design_required and not design_ready:
        return result("ARCHITECT", "DESIGN_REQUIRED")
    if platform_confirmation_required:
        return result("PLAN", "PLATFORM_CONFIRMATION_REQUIRED")
    return result("EDIT" if mode == "EDIT" else "ACT", "PHASE_READY", True)
