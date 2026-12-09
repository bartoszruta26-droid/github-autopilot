"""Bounded synchronous CI wait; an authorized caller supplies observation and persistence.

No network, background task or mutation is initiated here. The executor must
honor the supplied timeout and serialize checkpoint writes under its scope lock.
A PASS authorizes acceptance review, not a merge, release or arbitrary next write.
"""
from copy import deepcopy
from datetime import timedelta
import re
from autopilot.ci_diagnostics import diagnose_required_workflows
from autopilot.time_budget import observe_budget, validate_budget, _instant


DEFAULT_MAX_CHECKS=40
WAIT_HEARTBEAT_SECONDS=10
MAX_WAIT_SECONDS=35*60
UNTRUSTED_CLOCK={"OBSERVE_CLOCK","CLOCK_REGRESSED","INVALID_CLOCK","CLOCK_READ_FAILED"}


class CheckpointWriteError(RuntimeError):
    """Persistence failure must never be treated as a provider retry."""


class _ObservationAdapterUnavailable(RuntimeError):
    """An injected ref or CI reader explicitly lacks this capability."""


def _read_observation_adapter(callback, timeout, reason):
    try:
        return callback(timeout)
    except NotImplementedError as exc:
        raise _ObservationAdapterUnavailable(reason) from exc


class RetryAfter(Exception):
    """Observed provider rate limit, in whole seconds (not a guessed delay)."""
    def __init__(self, seconds):
        if type(seconds) is not int or not 1<=seconds<=86400:
            raise ValueError("Invalid Retry-After")
        self.seconds=seconds
        super().__init__("CI observation rate limited")


def wait_for_ci(*, expected_head, expected_tree, requirements, budget,
                observe, read_ref, clock, sleep, persist,
                max_checks=None, reserve_seconds=10, resume=None, on_wait=None):
    """Poll required workflow evidence within one fixed wall-clock budget.

    The caller supplies authorized fresh ref/CI reads and a durable checkpoint
    callback. No sleep callback means no timer capability. A resumed checkpoint
    must belong to the same locked session, source identity and requirements.
    """
    if on_wait is not None and not callable(on_wait):
        raise ValueError("Invalid wait reporting callback")
    for sha in (expected_head,expected_tree):
        if not isinstance(sha,str) or not re.fullmatch(r"[a-f0-9]{40}",sha):
            raise ValueError("Expected full source identity")
    validate_budget(budget)
    diagnose_required_workflows(expected_head,requirements=requirements,observations={})
    # Keep the admitted workflow and job scope independent of caller callbacks.
    requirements={key:tuple(names) for key,names in requirements.items()}
    if max_checks is None:
        max_checks=resume.get('maxChecks') if isinstance(resume,dict) else DEFAULT_MAX_CHECKS
    if type(max_checks) is not int or not 1<=max_checks<=DEFAULT_MAX_CHECKS:
        raise ValueError("Invalid CI observation budget")
    if type(reserve_seconds) is not int or not 0<=reserve_seconds<=180:
        raise ValueError("Invalid drain reserve")
    if not all(callable(fn) for fn in (observe,read_ref,clock,persist)) or (sleep is not None and not callable(sleep)):
        raise ValueError("Invalid executor callbacks")
    scope={"headSha":expected_head,"treeSha":expected_tree,
           "requirements":[[key,list(requirements[key])] for key in sorted(requirements)],
           "maxChecks":max_checks,"reserveSeconds":reserve_seconds}
    state={"schema":"CI-WAIT-1",**scope,"checks":0,"budget":dict(budget),
           "state":"WAIT_CI","reason":"INITIAL","nextAction":"RECHECK_CI",
           "nextCheckAt":None,"workflows":[], "consecutiveObservationFailures":0,
           "waitStartedAt":budget["lastObservedAt"],"pendingRetryAfterSeconds":0,
           "pendingObservationDelaySeconds":0}
    if resume is not None:
        if (not isinstance(resume,dict) or resume.get("schema")!="CI-WAIT-1"
                or any(resume.get(k)!=v for k,v in scope.items())
                or resume.get("state") not in ("WAIT_CI","PENDING_CI")
                or type(resume.get("checks")) is not int
                or not 0<=resume["checks"]<=max_checks):
            raise ValueError("CI checkpoint identity mismatch")
        saved=resume.get("budget")
        validate_budget(saved)
        if any(_instant(saved[k])!=_instant(budget[k]) for k in ("startedAt","deadlineAt")):
            raise ValueError("CI resume cannot reset deadline")
        if _instant(saved["lastObservedAt"])<_instant(budget["lastObservedAt"]):
            raise ValueError("CI checkpoint clock regressed")
        state["checks"]=resume["checks"]
        failures=resume.get("consecutiveObservationFailures",0)
        if type(failures) is not int or not 0<=failures<=min(3,state["checks"]):
            raise ValueError("Invalid CI observation failure count")
        state["consecutiveObservationFailures"]=failures
        state["waitStartedAt"]=resume.get("waitStartedAt",saved["startedAt"])
        if not _instant(saved["startedAt"])<=_instant(state["waitStartedAt"])<=_instant(saved["lastObservedAt"]):
            raise ValueError("Invalid saved CI wait window")
        if isinstance(resume.get("workflows"),list):
            state["workflows"]=deepcopy(resume["workflows"])
        state["budget"]=dict(saved)
        state["nextCheckAt"]=resume.get("nextCheckAt")
        if state["nextCheckAt"] is not None:
            _instant(state["nextCheckAt"])
        pending_delay=resume.get("pendingRetryAfterSeconds",0)
        if (type(pending_delay) is not int or not 0<=pending_delay<=86400
                or pending_delay and state["nextCheckAt"] is not None):
            raise ValueError("Invalid pending Retry-After observation")
        state["pendingRetryAfterSeconds"]=pending_delay
        observation_delay=resume.get("pendingObservationDelaySeconds",0)
        if (type(observation_delay) is not int or observation_delay not in (0,5,15)
                or observation_delay and (pending_delay or state["nextCheckAt"] is not None
                                          or failures not in (1,2)
                                          or observation_delay!=(5,15)[failures-1])):
            raise ValueError("Invalid pending observation delay")
        state["pendingObservationDelaySeconds"]=observation_delay

    def record(status,reason,action,next_at=None):
        state.update(state=status,reason=reason,nextAction=action,nextCheckAt=next_at)
        try:
            persist(deepcopy(state))
        except (OSError, TypeError, ValueError, NotImplementedError) as exc:
            raise CheckpointWriteError('Unable to persist CI observation') from exc

    def save(status,reason,action,next_at=None):
        record(status,reason,action,next_at)
        return deepcopy(state)

    def remaining():
        try:
            observed_at=clock()
        except (OSError, NotImplementedError):
            # A clock adapter failure is not a failed GitHub observation.
            # Keep the existing budget and delays until a trustworthy reading.
            return 0,"CLOCK_READ_FAILED"
        try:
            result=observe_budget(state["budget"],observed_at,reserve_seconds=reserve_seconds)
        except ValueError:
            # The saved budget and reserve were validated; never use a malformed
            # clock reading to advance the budget or anchor a provider hold.
            return 0,"INVALID_CLOCK"
        state["budget"]=result["budget"]
        if result["state"]!="RUNNING":
            return 0,result["state"]
        wait_elapsed = (_instant(state["budget"]["lastObservedAt"])
                        - _instant(state["waitStartedAt"])).total_seconds()
        wait_left = int(MAX_WAIT_SECONDS - wait_elapsed)
        if wait_left<=reserve_seconds:
            return 0,"WAIT_WINDOW_END"
        return max(0,min(result["remainingSeconds"],wait_left)-reserve_seconds),result["state"]

    def next_instant(delay):
        now=_instant(state["budget"]["lastObservedAt"])
        try:
            return (now+timedelta(seconds=delay)).isoformat()
        except OverflowError:
            return None

    def pending(reason,next_at=None):
        return save("PENDING_CI",reason,"RECHECK_CI",next_at if next_at is not None else state["nextCheckAt"])

    def pending_after_wait_failure(failure):
        # A local callback may block before it fails. Record elapsed time
        # without another CI observation or moving the existing hold.
        available, why = remaining()
        return pending(failure if available else why)

    def read_snapshot(timeout):
        snapshot = _read_observation_adapter(read_ref, timeout, "REF_READER_UNAVAILABLE")
        if (not isinstance(snapshot, tuple) or len(snapshot) != 2
                or any(not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha)
                       for sha in snapshot)):
            raise ValueError("Incomplete or invalid source identity observation")
        return snapshot

    def report_wait(event):
        try:
            on_wait(event)
        except (OSError, TypeError, ValueError, NotImplementedError):
            # A local schema/serialization rejection is not a provider failure.
            return False
        return True

    # A validated checkpoint can already prove the original window is over.
    # Do not ask a new clock to confirm it or anchor a delay to stale time.
    saved_budget=state["budget"]
    if _instant(saved_budget["lastObservedAt"])>=_instant(saved_budget["deadlineAt"]):
        return pending("TIME_END")

    while True:
        seconds,reason=remaining()
        if state["pendingRetryAfterSeconds"] and reason not in UNTRUSTED_CLOCK:
            # The first valid observation after receipt is conservative: never
            # derive a deadline from a timestamp preceding the rate-limit response.
            next_at=next_instant(state["pendingRetryAfterSeconds"])
            if next_at is None:
                # The embargo is real. Preserve its duration; no earlier
                # absolute check can faithfully represent it.
                return pending("RETRY_AFTER_OUTSIDE_CALENDAR")
            state["pendingRetryAfterSeconds"]=0
            record("WAIT_CI","RETRY_AFTER_RECORDED","RECHECK_CI",next_at)
        if state["pendingObservationDelaySeconds"] and reason not in UNTRUSTED_CLOCK:
            # Anchor to the first trustworthy time after the failed call.
            next_at=next_instant(state["pendingObservationDelaySeconds"])
            if next_at is None:
                return pending("INSUFFICIENT_WAIT_BUDGET")
            state["pendingObservationDelaySeconds"]=0
            record("WAIT_CI","OBSERVATION_DELAY_RECORDED","RECHECK_CI",next_at)
        if not seconds:
            return pending(reason)
        if state["consecutiveObservationFailures"]>=3:
            return pending("OBSERVATION_RETRY_LIMIT")
        if state["checks"]>=max_checks:
            return pending("CHECK_LIMIT")
        if state["nextCheckAt"] is not None:
            target=_instant(state["nextCheckAt"])
            now=_instant(state["budget"]["lastObservedAt"])
            delay=(target-now).total_seconds()
            if delay>0:
                import math
                delay=math.ceil(delay)
                if sleep is None:
                    return pending("TIMER_UNAVAILABLE",state["nextCheckAt"])
                if delay>=seconds:
                    return pending("INSUFFICIENT_WAIT_BUDGET",state["nextCheckAt"])
                record("WAIT_CI","PAUSE","RECHECK_CI",state["nextCheckAt"])
                intent_reported=False
                if on_wait is not None:
                    # Persistence may take time. Emit the current observation,
                    # not a stale estimate captured before the checkpoint write.
                    available,why=remaining()
                    if not available:
                        return pending(why,state["nextCheckAt"])
                    now=_instant(state["budget"]["lastObservedAt"])
                    delay=max(0,math.ceil((target-now).total_seconds()))
                    if delay>=available:
                        return pending("INSUFFICIENT_WAIT_BUDGET",state["nextCheckAt"])
                    if delay:
                        if not report_wait({
                            "status":"WAIT_INTENT","observedAt":now.isoformat(),
                            "nextCheckAt":state["nextCheckAt"],"delaySeconds":delay,
                        }):
                            return pending_after_wait_failure("WAIT_REPORT_FAILED")
                        intent_reported=True
                while delay>0:
                    # Persistence and reporting callbacks may themselves take
                    # time. Re-observe the original deadline before each sleep.
                    available,why=remaining()
                    if not available:
                        return pending(why,state["nextCheckAt"])
                    chunk_start=_instant(state["budget"]["lastObservedAt"])
                    delay=max(0,math.ceil((target-chunk_start).total_seconds()))
                    if not delay:
                        break
                    if delay>=available:
                        return pending("INSUFFICIENT_WAIT_BUDGET",state["nextCheckAt"])
                    chunk=min(WAIT_HEARTBEAT_SECONDS,delay) if on_wait is not None else delay
                    try:
                        sleep(chunk)
                    except NotImplementedError:
                        # Callable host stubs need not provide a usable timer.
                        return pending_after_wait_failure("TIMER_UNAVAILABLE")
                    except (OSError, ValueError):
                        # A timer rejection also preserves the existing hold; it is not a CI read.
                        return pending_after_wait_failure("TIMER_FAILED")
                    # No busy spin if a timer returns without reaching its target.
                    available,why=remaining()
                    if not available:
                        return pending(why,state["nextCheckAt"])
                    actual=_instant(state["budget"]["lastObservedAt"])
                    # Whole-second sleep requests may round past the exact target.
                    if actual<min(target, chunk_start+timedelta(seconds=chunk)):
                        return pending("TIMER_INCOMPLETE",state["nextCheckAt"])
                    if on_wait is not None and chunk==WAIT_HEARTBEAT_SECONDS and actual<target:
                        if not report_wait({"status":"WAITING","observedAt":actual.isoformat(),
                                            "nextCheckAt":state["nextCheckAt"],
                                            "waitingSeconds":int((actual-now).total_seconds())}):
                            return pending_after_wait_failure("WAIT_REPORT_FAILED")
                    delay=max(0,math.ceil((target-actual).total_seconds()))
                if intent_reported and not report_wait({
                    "status":"WAIT_FINISHED","observedAt":state["budget"]["lastObservedAt"],
                    "nextCheckAt":state["nextCheckAt"],
                }):
                    return pending_after_wait_failure("WAIT_REPORT_FAILED")
            available,why=remaining()
            if not available:
                return pending(why,state["nextCheckAt"])
            state["nextCheckAt"]=None

        state["checks"]+=1
        record("WAIT_CI","OBSERVATION_PENDING","RECHECK_CI")
        delay=min(60,15*2**min(state["checks"]-1,2))
        try:
            available,why=remaining()
            if not available:
                return pending(why)
            snapshot=read_snapshot(min(30,available))
            available,why=remaining()
            if not available:
                return pending(why)
            if snapshot!=(expected_head,expected_tree):
                return save("STALE","REF_CHANGED","RECONCILE_REF")
            observations=_read_observation_adapter(observe,min(30,available),"CI_OBSERVER_UNAVAILABLE")
            if not isinstance(observations,dict):
                raise ValueError("Invalid CI observations")
            # This execution path requires paired snapshots, unlike legacy
            # advisory diagnosis. Missing/unstable inventory is never PASS.
            stable={key:row for key,row in observations.items()
                    if isinstance(row,dict) and isinstance(row.get("runAfter"),dict)
                    and isinstance(row.get("run"),dict)}
            if set(observations)-set(requirements):
                raise ValueError("Observation outside workflow scope")
            result=diagnose_required_workflows(expected_head,requirements=requirements,observations=stable)
            available,why=remaining()
            if not available:
                return pending(why)
            snapshot=read_snapshot(min(30,available))
            available,why=remaining()
            if not available:
                return pending(why)
            if snapshot!=(expected_head,expected_tree):
                return save("STALE","REF_CHANGED","RECONCILE_REF")
            # Keep candidate evidence local until the closing ref check
            # confirms the same source identity within the original budget.
            state["workflows"]=result["workflows"]
            state["consecutiveObservationFailures"]=0
            if result["allRequiredPassed"]:
                return save("CI_PASS","ALL_REQUIRED_PASSED","VERIFY_ACCEPTANCE")
            if any(row["state"] in ("UNKNOWN_FAILURE","CODE_FAILURE","INFRA_FAILURE","INTERRUPTED")
                   for row in result["workflows"]):
                return save("CI_FAIL","REQUIRED_CI_FAILED_OR_INTERRUPTED","INSPECT_LOGS")
        except _ObservationAdapterUnavailable as exc:
            # Capability absence is not a transient provider failure. Preserve
            # the fixed budget and never accept evidence without the final ref.
            available,why=remaining()
            return pending(why if not available else str(exc))
        except RetryAfter as exc:
            # Persist the observed delay before obtaining another clock reading.
            # A missing/regressed clock must not erase the provider embargo.
            state["pendingRetryAfterSeconds"]=max(delay,exc.seconds)
            record("WAIT_CI","RETRY_AFTER_CLOCK_PENDING","RECHECK_CI")
            continue
        except (OSError,TimeoutError):
            state["consecutiveObservationFailures"]+=1
            if state["consecutiveObservationFailures"]>=3:
                # The last provider call can exhaust the deadline. Persist
                # that observation without opening a fourth attempt.
                available,why=remaining()
                return pending(why if not available else "OBSERVATION_RETRY_LIMIT")
            delay=(5,15)[state["consecutiveObservationFailures"]-1]
        except ValueError:
            # Invalid evidence can arrive after the original deadline too.
            # Refresh the clock without retrying or accepting that evidence.
            available,why=remaining()
            return pending(why if not available else "INVALID_OBSERVATION")
        available,why=remaining()
        if not available:
            if why in UNTRUSTED_CLOCK and state["consecutiveObservationFailures"]:
                state["pendingObservationDelaySeconds"]=delay
            return pending(why)
        next_at=next_instant(delay)
        if next_at is None:
            return pending("INSUFFICIENT_WAIT_BUDGET")
        if state["checks"]>=max_checks:
            return pending("CHECK_LIMIT",next_at)
        if sleep is None:
            return pending("TIMER_UNAVAILABLE",next_at)
        if delay>=available:
            return pending("INSUFFICIENT_WAIT_BUDGET",next_at)
        record("WAIT_CI","RUN_PENDING","RECHECK_CI",next_at)
