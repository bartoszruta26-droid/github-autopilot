"""Advisory operation routing; no host switching, delegation or quota API."""

import re

HOSTS = {"CHAT", "WORK", "UNKNOWN"}


def route_operation(*, host, host_observed, operation, authorized,
                    direct_available, direct_sufficient, direct_provider=None,
                    work_available=False, work_authorized=False):
    """Prefer a sufficient, authorized direct integration in either host.

    All inputs are caller observations, not grants. WORK_NATIVE denotes a
    necessary existing-host capability, never starting another Work session.
    """
    if not isinstance(host, str) or host not in HOSTS:
        raise ValueError("Invalid host mode")
    if any(type(x) is not bool for x in (host_observed, authorized, direct_available,
                                        direct_sufficient, work_available, work_authorized)):
        raise ValueError("Expected boolean observations")
    if not isinstance(operation, str) or not re.fullmatch(r"[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)*", operation):
        raise ValueError("Invalid operation")
    if direct_provider is not None and (not isinstance(direct_provider, str)
                                        or not direct_provider.strip()
                                        or any(ord(ch) < 32 or ord(ch) == 127
                                               for ch in direct_provider)):
        raise ValueError("Invalid provider")
    observed = host if host_observed else "UNKNOWN"

    def result(action, reason):
        return {"host": observed, "action": action, "reason": reason,
                "quotaSavings": None}

    if not authorized:
        return result("BLOCKED", "NOT_AUTHORIZED")
    required_provider = ("GitHub" if operation.split(".", 1)[0] in ("repo", "ci")
                         else "Plugin Creator" if operation.split(".", 1)[0] == "plugin"
                         else None)
    if required_provider is not None and direct_provider != required_provider:
        return result("BLOCKED", "REQUIRED_PROVIDER_UNCONFIRMED")
    if direct_available and direct_sufficient and direct_provider:
        return result("DIRECT", "SUFFICIENT_DIRECT_INTEGRATION")
    if required_provider is not None:
        return result("BLOCKED", "REQUIRED_DIRECT_CAPABILITY_UNAVAILABLE")
    if observed == "WORK" and work_available and work_authorized:
        return result("WORK_NATIVE", "NECESSARY_EXISTING_WORK_CAPABILITY")
    return result("BLOCKED", "NO_AUTHORIZED_SUFFICIENT_CAPABILITY")
