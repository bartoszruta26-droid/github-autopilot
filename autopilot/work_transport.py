"""Reference host-adapter boundary for Julia -> AutoPilot -> Work.

No built-in endpoint, account credentials, background loop or native host
capability is implied. Supply trusted callbacks from a supported executor.
"""
from copy import deepcopy
from dataclasses import dataclass
import re
from autopilot.work_orchestration import IDENTITY, julia_gateway
from autopilot.work_store import Conflict
from autopilot.work_watchdog import inspect_work
from autopilot.time_budget import observe_budget, validate_budget, MAX_SECONDS


class AdapterUnavailable(RuntimeError):
    """No authorized host adapter for the requested operation."""


class DispatchAdmissionError(RuntimeError):
    """Observed clock prevents a new launch; a reserved intent stays pending."""

    def __init__(self, observation):
        self.state = observation["state"]
        self.budget = deepcopy(observation["budget"])
        super().__init__("Work dispatch not admitted: " + self.state)


class ReceiptError(ValueError):
    """An observation is malformed or not correlated to the active attempt."""


ROUTES = ("NATIVE_WORK", "JULIA_DELEGATION")


def _authorized(check, action, packet):
    if check(action, deepcopy(packet)) is not True:
        raise PermissionError("Operation not authorized")


def _correlate(packet, receipt):
    if not isinstance(receipt, dict):
        raise ReceiptError("Missing receipt")
    if any(receipt.get(k) != packet[k] for k in IDENTITY):
        raise ReceiptError("Receipt identity mismatch")
    if type(receipt.get("revision")) is not int or type(receipt.get("attempt")) is not int:
        raise ReceiptError("Invalid receipt revision or attempt")
    if receipt["attempt"] != packet["attempts"]:
        raise ReceiptError("Stale receipt")


@dataclass(frozen=True)
class WorkAdapter:
    route: str
    launch: object
    observe: object
    probe: object
    authenticate: object

    def __post_init__(self):
        if self.route not in ROUTES:
            raise ValueError("Invalid route")
        if not all(callable(fn) for fn in (self.launch, self.observe, self.probe, self.authenticate)):
            raise TypeError("Explicit adapter callbacks required")


class JuliaGateway:
    """Accept an order after a trusted authorization and policy lookup."""

    def __init__(self, store, authorize, policy_for):
        if not callable(authorize) or not callable(policy_for):
            raise TypeError("Trusted authorization and policy callbacks required")
        self.store, self.authorize, self.policy_for = store, authorize, policy_for

    def accept(self, order):
        # Normalize input before passing it to the authority; the callback,
        # not the sender name or the packet, establishes actual authorization.
        packet = julia_gateway(order, authorized=True)
        _authorized(self.authorize, "submit", packet)
        policy = self.policy_for(deepcopy(packet))
        if not isinstance(policy, dict) or set(policy) != {"required_checks", "require_change"}:
            raise ValueError("Explicit trusted policy required")
        return self.store.submit(packet, authorized=True, **policy)


class WorkCoordinator:
    """Dispatch via injected adapters, with durable intent and receipt correlation."""

    def __init__(self, store, *, authorize, head_reader, adapters=()):
        if not callable(authorize) or not callable(head_reader):
            raise TypeError("Authorization and fresh HEAD callbacks required")
        self.store, self.authorize, self.head_reader = store, authorize, head_reader
        self.adapters = {}
        for adapter in adapters:
            if not isinstance(adapter, WorkAdapter) or adapter.route in self.adapters:
                raise ValueError("Invalid or duplicate adapter")
            self.adapters[adapter.route] = adapter

    def _record(self, key, version, action):
        record = self.store.read(key)
        if type(version) is not int or record["version"] != version:
            raise Conflict("Checkpoint version changed")
        _authorized(self.authorize, action, record["packet"])
        return record

    def _adapter(self, packet):
        adapter = self.adapters.get(packet.get("route"))
        if adapter is None:
            raise AdapterUnavailable("Recorded host route unavailable")
        return adapter

    @staticmethod
    def _authenticate(adapter, packet, receipt):
        _correlate(packet, receipt)
        if adapter.authenticate(deepcopy(receipt), deepcopy(packet)) is not True:
            raise PermissionError("Host receipt not authenticated")

    def _record_observation(self, key, record, adapter, receipt):
        packet = record["packet"]
        self._authenticate(adapter, packet, receipt)
        status = receipt.get("status")
        if not isinstance(status, str) or status not in {"RUNNING", "SUCCEEDED", "FAILED"}:
            raise ReceiptError("Unknown observation status")
        wid = receipt.get("workId")
        if (not isinstance(wid, str) or not wid.strip() or len(wid) > 4096
                or any(ord(c) < 32 or ord(c) == 127 for c in wid)
                or (packet.get("workId") is not None and packet["workId"] != wid)):
            raise ReceiptError("Invalid or conflicting Work identity")
        if status == "SUCCEEDED":
            result = receipt.get("resultHead")
            if not isinstance(result, str) or re.fullmatch(r"[a-f0-9]{40}", result) is None:
                raise ReceiptError("Invalid result SHA")
        return self.store.monitor(key, record["version"], receipt, authenticated=True)

    def dispatch(self, key, version, *, confirmation_required,
                 time_budget=None, clock=None, reserve_seconds=0):
        """Optionally enforce a caller-retained original deadline before launch.

        The caller persists its budget and supplies a fresh trusted clock. This
        gate neither starts a timer nor cancels a remotely invoked worker.
        An expired or regressed clock after reservation leaves the durable
        intent pending for independent reconciliation; never replay it.
        """
        if (time_budget is None) != (clock is None):
            raise ValueError("Timed dispatch requires saved budget and clock")
        if type(reserve_seconds) is not int or not 0 <= reserve_seconds <= MAX_SECONDS:
            raise ValueError("Invalid dispatch reserve")
        if time_budget is None and reserve_seconds:
            raise ValueError("Dispatch reserve requires saved budget")
        budget = None
        if time_budget is not None:
            validate_budget(time_budget)
            if not callable(clock):
                raise ValueError("Expected fresh clock callback")
            budget = deepcopy(time_budget)

        def admit():
            nonlocal budget
            if budget is not None:
                observed = observe_budget(budget, clock(), reserve_seconds=reserve_seconds)
                budget = observed["budget"]
                if observed["state"] != "RUNNING":
                    raise DispatchAdmissionError(observed)

        if type(confirmation_required) is not bool:
            raise ValueError("Explicit confirmation observation required")
        record = self._record(key, version, "dispatch")
        packet = record["packet"]
        if packet["state"] not in {"HANDOFF_READY", "AWAIT_PLATFORM_CONFIRMATION"}:
            return record
        if not self.adapters:
            return record
        admit()
        observed_head = self.head_reader(packet["repository"], packet["branch"])
        admit()

        def launch(intent):
            _authorized(self.authorize, "dispatch", intent)
            # Recheck after the local reservation, as the branch may have
            # moved while waiting for the lock. Remote conditional writes
            # remain the responsibility of the real host adapter.
            current_head = self.head_reader(intent["repository"], intent["branch"])
            if current_head != intent["head"]:
                raise Conflict("Repository head changed after reservation")
            adapter = self._adapter(intent)
            # HEAD observation may block while authorization changes. Recheck
            # before launch; the final clock gate still follows authorization.
            _authorized(self.authorize, "dispatch", intent)
            admit()
            receipt = adapter.launch(deepcopy(intent))
            if receipt is not None:
                current = self.store.read(key)
                if current["packet"] != intent:
                    raise Conflict("Intent changed while awaiting host receipt")
                self._record_observation(key, current, adapter, receipt)

        return self.store.dispatch(
            key, version, launch, observed_head=observed_head, authorized=True,
            native_available="NATIVE_WORK" in self.adapters,
            julia_available="JULIA_DELEGATION" in self.adapters,
            confirmation_required=confirmation_required,
        )

    def poll(self, key, version):
        record = self._record(key, version, "poll")
        packet = record["packet"]
        if packet["state"] not in {"DISPATCH_PENDING", "RUNNING", "VERIFY_PENDING"}:
            return record
        adapter = self._adapter(packet)
        receipt = adapter.observe(deepcopy(packet))
        if receipt is None:
            return record
        return self._record_observation(key, record, adapter, receipt)

    def recover(self, key, version):
        record = self._record(key, version, "recover")
        packet = record["packet"]
        if packet["state"] != "DISPATCH_PENDING" or packet["workId"] is not None:
            return record
        adapter = self._adapter(packet)

        def probe(intent):
            _authorized(self.authorize, "recover", intent)
            receipt = adapter.probe(deepcopy(intent))
            if receipt is None:
                return "UNKNOWN"
            self._authenticate(adapter, intent, receipt)
            effect = receipt.get("effect")
            if not isinstance(effect, str) or effect not in {"ABSENT", "PRESENT", "UNKNOWN"}:
                raise ReceiptError("Invalid effect observation")
            return effect

        return self.store.recover(key, version, probe=probe, authorized=True)

    def verify(self, key, version, evidence, *, authenticate_independent):
        record = self._record(key, version, "verify")
        if not callable(authenticate_independent):
            raise TypeError("Independent verifier required")
        if authenticate_independent(deepcopy(evidence), deepcopy(record["packet"])) is not True:
            raise PermissionError("Independent evidence not authenticated")
        return self.store.verify(key, version, evidence, authenticated=True)


    def diagnose(self, key, version, **observations):
        """Inspect trusted local state without calling any host adapter."""
        record = self._record(key, version, "inspect")
        return inspect_work(record, authorized=True, **observations)

    def watchdog_tick(self, key, version, *, clock, poll_bound=False,
                      time_budget=None, reserve_seconds=0, thresholds=None,
                      rate_limited=False, retry_at=None):
        """Persist a diagnostic; optionally observe the same bound Work once.

        No dispatch, retry, verification or background timer is implied.
        The authorized adapter must honor its own read deadline.
        """
        if not callable(clock) or type(poll_bound) is not bool:
            raise ValueError("Fresh clock and explicit poll preference required")
        self._record(key, version, "inspect")
        def observe(v, *, initial=False):
            return self.store.observe_watchdog(key, v, observed_at=clock(),
                    authorized=True, time_budget=time_budget,
                    reserve_seconds=reserve_seconds, thresholds=thresholds,
                    rate_limited=rate_limited if initial else False,
                    retry_at=retry_at if initial else None)
        diagnostic = observe(version, initial=True)
        allowed = {"POLL_WORK", "INSPECT_WORK"}
        def poll_gate(row):
            if row["action"] not in allowed:
                return row["action"]
            if row["time"] is None:
                return "BUDGET_REQUIRED"
            if row["time"]["state"] != "RUNNING":
                return row["time"]["state"]
            return None
        reason = poll_gate(diagnostic)
        if not poll_bound or reason is not None:
            return {**diagnostic, "polled": False, "pollReason": reason or "POLL_DISABLED"}
        # Authorization and a fresh time/hold gate precede the external read.
        record = self._record(key, version, "poll")
        adapter = self._adapter(record["packet"])
        diagnostic = observe(version)
        reason = poll_gate(diagnostic)
        if reason is not None:
            return {**diagnostic, "polled": False, "pollReason": reason}
        receipt = adapter.observe(deepcopy(record["packet"]))
        if receipt is not None:
            record = self._record_observation(key, record, adapter, receipt)
        return {**observe(record["version"]), "polled": True}

    def reconcile_failed(self, key, version, evidence, *, authenticate_independent):
        """Accept only a separate trusted verifier and fresh branch evidence."""
        record = self._record(key, version, "reconcile_failed")
        if record["packet"]["state"] != "FAILED":
            raise ValueError("Expected failed Work")
        if not callable(authenticate_independent):
            raise TypeError("Independent failure verifier required")
        p = record["packet"]
        if authenticate_independent(deepcopy(evidence), deepcopy(p)) is not True:
            raise PermissionError("Independent failure evidence not authenticated")
        _authorized(self.authorize, "reconcile_failed", p)
        head = self.head_reader(p["repository"], p["branch"])
        return self.store.reconcile_failed(key, version, evidence,
                                           observed_head=head, authenticated=True)
