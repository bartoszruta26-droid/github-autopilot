"""Advisory bounded handoff; no host switching or agent launch API."""
import re
import unicodedata
from autopilot.concurrency import validate_session_id

def _label(x):
    return (isinstance(x, str) and bool(x.strip())
            and all(unicodedata.category(c) not in {"Cc", "Zl", "Zp", "Cs"} for c in x))

def _sha(x):
    return isinstance(x,str) and re.fullmatch(r"[a-f0-9]{40}",x) is not None

def handoff_decision(*, packet, observed_head, observed_revision, scope_authorized,
                     direct_sufficient, work_necessary, work_available, host,
                     platform_confirmation_required, receipt=None, observed_session_id=None,
                     observed_scope=None):
    """Classify independently observed state; never execute or confer authority.

    One escalation per task revision. A HANDOFF_READY packet is not an
    invocation. Caller must durably record pending state before any operation.
    """
    if any(type(x) is not bool for x in (scope_authorized,direct_sufficient,
            work_necessary,work_available,platform_confirmation_required)):
        raise ValueError("Invalid observations")
    if host not in ("CHAT","WORK","UNKNOWN") or not isinstance(packet,dict):
        raise ValueError("Invalid host or packet")
    if "sessionId" in packet:
        validate_session_id(packet["sessionId"])
    if observed_session_id is not None:
        validate_session_id(observed_session_id)
    if observed_scope is not None and not _label(observed_scope):
        raise ValueError("Invalid independently observed scope")
    if not all(_label(packet.get(k)) for k in ("taskId","operationKey","scope")):
        raise ValueError("Invalid task identity or scope")
    if not _sha(packet.get("head")) or not _sha(observed_head):
        raise ValueError("Invalid SHA")
    for n in (packet.get("revision"),observed_revision,packet.get("escalations")):
        if type(n) is not int or n<0:
            raise ValueError("Invalid revision or escalation")
    phase=packet.get("phase")
    count=packet["escalations"]
    if phase not in ("AUTOPILOT","WORK_PENDING") or count>1 or (phase=="WORK_PENDING" and count!=1):
        raise ValueError("Invalid handoff state")
    def result(action,n=count):
        return {"action":action,"taskId":packet["taskId"],"operationKey":packet["operationKey"],
                "nextEscalations":n,"quotaSavings":None}
    if not scope_authorized:
        return result("BLOCKED")
    if (observed_head!=packet["head"] or observed_revision!=packet["revision"]
            or observed_session_id != packet.get("sessionId")
            or (("sessionId" in packet or observed_scope is not None)
                and observed_scope != packet["scope"])):
        return result("RECONCILE")
    if phase=="WORK_PENDING":
        if (isinstance(receipt,dict) and all(receipt.get(k)==packet[k] for k in
                ("taskId","operationKey","revision","head"))
                and ("sessionId" in receipt) == ("sessionId" in packet)
                and receipt.get("sessionId") == packet.get("sessionId")
                and ("sessionId" not in packet or receipt.get("scope") == packet["scope"])
                and ("scope" not in receipt or receipt["scope"] == packet["scope"])
                and type(receipt.get("revision")) is int and receipt.get("verified") is True
                and isinstance(receipt.get("evidence"),list) and receipt["evidence"]
                and all(_label(e) for e in receipt["evidence"])
                and len(set(receipt["evidence"])) == len(receipt["evidence"])):
            return result("RETURN_AUTOPILOT")
        return result("VERIFY_WORK")
    if receipt is not None:
        return result("RECONCILE")
    if direct_sufficient:
        return result("CONTINUE_AUTOPILOT")
    if not work_necessary:
        return result("REPLAN")
    if count:
        return result("REVIEW_BLOCKER")
    if host!="WORK" or not work_available:
        return result("HANDOFF_READY")
    if platform_confirmation_required:
        return result("AWAIT_PLATFORM_CONFIRMATION")
    return result("USE_EXISTING_WORK",count+1)
