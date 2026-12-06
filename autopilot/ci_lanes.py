"""Choose isolated work while an exact CI verification is pending.

Advisory only: caller verifies isolation, authorization, remote refs and
dependencies and persists the actual CI checkpoint. No timer or transport.
"""
from autopilot.bootstrap import immutable_read_key, validate_branch_name
from autopilot.concurrency import validate_session_id
from autopilot.time_budget import (_instant, observe_budget, validate_budget,
                                   DEFAULT_COMMIT_SECONDS)


def _identity(repository, branch, head):
    repo,_,_=immutable_read_key(repository,head,"AGENTS.md")
    validate_branch_name(branch)
    if branch.startswith('refs/'):
        raise ValueError('Use canonical short branch names for isolation')
    return repo,branch


def _resources(values):
    if (not isinstance(values,(list,tuple)) or not values
            or any(not isinstance(v,str) or not v.strip() or len(v)>256
                   or any(ord(c)<32 or ord(c)==127 for c in v) for v in values)
            or len(set(values))!=len(values)):
        raise ValueError("Explicit unique resource identities required")
    return set(values)


def select_ci_lane(pending, candidates, *, observed_at, observed_head,
                   observed_tree, authorized, reserve_seconds=10,
                   per_commit_seconds=DEFAULT_COMMIT_SECONDS):
    """Select one independent task during a real saved CI wait.

    This does not bypass a pending write or any shared provider embargo. A
    candidate must have independently verified isolation and current access.
    The original budget, pending SHA/tree and nextCheckAt remain unchanged.
    """
    if type(authorized) is not bool:
        raise ValueError("Explicit current authorization required")
    if not authorized:
        raise PermissionError("CI lane selection not authorized")
    if type(per_commit_seconds) is not int or not 1<=per_commit_seconds<=DEFAULT_COMMIT_SECONDS:
        raise ValueError("Invalid isolated commit duration limit")
    required={"repository","branch","sessionId","headSha","treeSha","taskId",
              "resources","state","budget","nextCheckAt","writeReconciled"}
    if (not isinstance(pending,dict) or set(pending)!=required
            or pending["state"] not in {"WAIT_CI","PENDING_CI"}
            or type(pending["writeReconciled"]) is not bool):
        raise ValueError("Exact pending CI checkpoint required")
    base=_identity(pending["repository"],pending["branch"],pending["headSha"])
    immutable_read_key(base[0],pending["treeSha"],"AGENTS.md")
    validate_session_id(pending["sessionId"])
    validate_session_id(pending["taskId"])
    locked=_resources(pending["resources"])
    validate_budget(pending["budget"])
    check_at=None if pending["nextCheckAt"] is None else _instant(pending["nextCheckAt"])
    clock=observe_budget(pending["budget"],observed_at,reserve_seconds=reserve_seconds)

    def result(action, candidate=None):
        return {"action":action,"candidate":candidate,"budget":clock["budget"],
                "pendingHead":pending["headSha"],"pendingTree":pending["treeSha"],
                "nextCheckAt":pending["nextCheckAt"],"providerCallsAuthorized":False}

    if clock["state"] in {"OBSERVE_CLOCK","CLOCK_REGRESSED","TIME_END","DRAIN"}:
        return result(clock["state"])
    if observed_head is None or observed_tree is None:
        return result("OBSERVE_PENDING_REF")
    immutable_read_key(base[0],observed_head,"AGENTS.md")
    immutable_read_key(base[0],observed_tree,"AGENTS.md")
    if observed_head!=pending["headSha"] or observed_tree!=pending["treeSha"] or not pending["writeReconciled"]:
        return result("RECONCILE_PENDING")
    if check_at is None or _instant(observed_at)>=check_at:
        return result("RECHECK_CI")
    window_seconds=int((check_at-_instant(observed_at)).total_seconds())
    if not isinstance(candidates,(list,tuple)):
        raise ValueError("Expected candidate lane inventory")
    seen=set()
    ready=[]
    fields={"repository","branch","sessionId","headSha","taskId","resources",
            "authorized","isolationVerified","dependenciesSatisfied","providerEmbargo",
            "state","estimatedSeconds"}
    for row in candidates:
        if not isinstance(row,dict) or set(row)!=fields:
            raise ValueError("Invalid candidate lane")
        identity=_identity(row["repository"],row["branch"],row["headSha"])
        validate_session_id(row["sessionId"])
        validate_session_id(row["taskId"])
        resources=_resources(row["resources"])
        key=(*identity,row["sessionId"],row["taskId"])
        if key in seen:
            raise ValueError("Duplicate candidate lane")
        seen.add(key)
        if (any(type(row[k]) is not bool for k in ("authorized","isolationVerified",
                    "dependenciesSatisfied","providerEmbargo"))
                or row["state"] not in {"READY","ACTIVE","VERIFY","DONE","BLOCKED"}
                or type(row["estimatedSeconds"]) is not int
                or not 1<=row["estimatedSeconds"]<=DEFAULT_COMMIT_SECONDS):
            raise ValueError("Invalid candidate observations")
        # Isolation of a branch does not authorize replay of the same
        # logical task in the repository while its previous CI is pending.
        if (identity==base or row["sessionId"]==pending["sessionId"]
                or (identity[0]==base[0] and row["taskId"]==pending["taskId"])
                or locked & resources or row["state"]!="READY"
                or not row["authorized"] or not row["isolationVerified"]
                or not row["dependenciesSatisfied"] or row["providerEmbargo"]
                or row["estimatedSeconds"]>per_commit_seconds
                or row["estimatedSeconds"]+reserve_seconds>min(clock["remainingSeconds"],window_seconds)):
            continue
        ready.append(row)
    if not ready:
        return result("PRESERVE_PENDING_CI")
    # Keep input order (the authorized scheduler's priority order).
    selected=ready[0]
    return result("SELECT_ISOLATED_TASK",{k:selected[k] for k in
                ("repository","branch","sessionId","headSha","taskId","estimatedSeconds")})
