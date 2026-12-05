"""AP-037 local adapter for two observed Gateway read contracts.

Does not invoke tools, authenticate a server or authorize network access.
Caller supplies the explicitly selected, authorized exact server identity
and fresh observed authorization. A HANDOFF_READY result is not execution.
"""
import re
from autopilot.application_registry import _validate_command, _hash
from autopilot.application_ledger import ApplicationLedger
from autopilot.time_budget import _instant

# Deliberately conservative subset of server ID/name selectors; no URLs,
# paths, wildcards, arbitrary tools or shell. Other names require a reviewed
# adapter rather than guessing a server from free-form text.
_SERVER=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*(?:/[A-Za-z0-9][A-Za-z0-9_-]*)?")
_READS={
    "gateway.health.read":("gateway.server.health","gateway-health-v1",
                            "system_health",{"detail":"basic"}),
    "gateway.discovery.read":("gateway.server.discovery","gateway-discovery-v1",
                               "server_capabilities",{"refresh":True}),
}

def plan_read(command,*,selected_server,observed_at,authorized,authenticated,wait_seconds=5):
    """Build only a typed read plan for the exact approved target."""
    _validate_command(command)
    if (not isinstance(selected_server,str) or not 1<=len(selected_server)<=128
            or not _SERVER.fullmatch(selected_server)):
        raise ValueError("Expected explicit exact Gateway server selector")
    if type(wait_seconds) is not int or not 0<=wait_seconds<=30:
        raise ValueError("Gateway wait budget outside 0..30 seconds")
    if type(authorized) is not bool or type(authenticated) is not bool:
        raise ValueError("Explicit authorization observations required")
    def blocked(reason):
        return {"status":"BLOCKED","reason":reason,"executed":False}
    if not authorized or not authenticated or observed_at is None:
        return blocked("AUTHORIZATION_OR_CLOCK_UNCONFIRMED")
    now=_instant(observed_at)
    expiry=_instant(command["expiresAt"])
    if not _instant(command["observedAt"])<=now<expiry:
        return blocked("HANDOFF_NOT_CURRENT")
    if (expiry-now).total_seconds()<=wait_seconds:
        return blocked("INSUFFICIENT_HANDOFF_BUDGET")
    mapping=_READS.get(command["capability"])
    if mapping is None or command["operation"]!="read":
        return blocked("UNSUPPORTED_READ_CAPABILITY")
    scope,contract,tool,options=mapping
    expected_contract={"id":contract,"fields":{"server":"string"}}
    if (command["scope"]!=scope or command["contract"]!=contract
            or command["contractSha256"]!=_hash(expected_contract)
            or command["payload"]!={"server":selected_server}):
        return blocked("TARGET_OR_CONTRACT_MISMATCH")
    return {"status":"HANDOFF_READY","tool":tool,
            "args":{"server":selected_server,"wait_seconds":wait_seconds,**options},
            "commandId":command["commandId"],"handoffSha256":command["handoffSha256"],
            "executed":False,"transportAuthenticated":False}

def reserve_read(ledger,command,*,selected_server,observed_at,authorized,authenticated,wait_seconds=5):
    """Reserve before a single future handoff, never execute a provider tool.

    The caller must independently verify a live transport and current access
    and check the remaining deadline immediately before dispatch. Lost or
    uncertain results remain reserved; neither this function nor the ledger
    automatically retries.
    """
    if not isinstance(ledger,ApplicationLedger):
        raise ValueError("Expected local application ledger")
    plan=plan_read(command,selected_server=selected_server,observed_at=observed_at,
                   authorized=authorized,authenticated=authenticated,wait_seconds=wait_seconds)
    if plan["status"]!="HANDOFF_READY":
        return plan
    receipt=ledger.reserve(command,authorized=authorized,authenticated=authenticated,
                           observed_at=observed_at)
    if receipt["status"]!="RESERVED":
        return {"status":receipt["status"],"executed":False}
    return dict(plan,reservation="RESERVED")
