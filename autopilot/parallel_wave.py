"""Advisory allocation of independent branch work; no dispatch or worker creation."""
from itertools import chain
from autopilot.bootstrap import immutable_read_key,validate_branch_name
from autopilot.concurrency import validate_session_id

_TASK={"taskId","repository","branch","head","observedHead","dependenciesVerified","priority"}
_WORKER={"workerId","available","authorized"}

def _resource(repository,branch):
    repo,_,_=immutable_read_key(repository,"a"*40,"README.md")
    branch = validate_branch_name(branch)
    if branch.startswith("refs/"):
        raise ValueError("Use a canonical short branch name")
    return repo, branch


def plan_wave(tasks, workers, *, occupied=(), max_parallel=1, authorized,
              remaining_starts=None, remaining_seconds=None, reserve_seconds=0, estimates=None,
              worker_scopes=None):
    """Match distinct observed available workers to nonconflicting branches.

    Caller must independently authorize all scoped resources and worker
    observations; the resulting assignments are not claims or executions.
    """
    if type(authorized) is not bool:
        raise ValueError("Explicit authorization observation required")
    if not authorized:
        raise PermissionError("Wave not authorized")
    if type(max_parallel) is not int or not 1<=max_parallel<=24:
        raise ValueError("Invalid parallel ceiling")
    if not isinstance(tasks,(tuple,list)) or not isinstance(workers,(tuple,list)) or not isinstance(occupied,(tuple,list)):
        raise ValueError("Expected observed inventories")
    for value in (remaining_starts,remaining_seconds):
        if value is not None and (type(value) is not int or value<0):
            raise ValueError("Invalid observed remaining budget")
    if type(reserve_seconds) is not int or reserve_seconds<0:
        raise ValueError("Invalid time reserve")
    estimates={} if estimates is None else estimates
    if not isinstance(estimates,dict) or any(type(v) is not int or v<=0 for v in estimates.values()):
        raise ValueError("Invalid observed task estimates")
    used={_resource(*item) for item in occupied}
    eligible,worker_ids=[],set()
    for worker in workers:
        if not isinstance(worker,dict) or set(worker)!=_WORKER:
            raise ValueError("Invalid worker observation")
        wid=worker["workerId"]
        validate_session_id(wid)
        if wid in worker_ids or type(worker["available"]) is not bool or type(worker["authorized"]) is not bool:
            raise ValueError("Duplicate worker or invalid availability")
        worker_ids.add(wid)
        if worker["available"] and worker["authorized"]:
            eligible.append(wid)
    scopes=None
    if worker_scopes is not None:
        if not isinstance(worker_scopes,dict) or set(worker_scopes)!=worker_ids:
            raise ValueError("Explicit scope for every observed worker required")
        scopes={}
        for wid,resources in worker_scopes.items():
            if not isinstance(resources,(list,tuple)):
                raise ValueError("Invalid worker resource scope")
            scopes[wid]={_resource(*resource) for resource in resources}
    scoped_workers={}
    if scopes is not None:
        for wid in eligible:
            for resource in scopes[wid]:
                scoped_workers.setdefault(resource,[]).append(wid)
    used_workers={}

    def find_worker(resource, seen):
        # Prefer an unused worker to keep existing assignments stable.
        candidates=eligible if scopes is None else scoped_workers.get(resource,())
        for wid in candidates:
            if wid not in used_workers:
                return wid
        # All assignments are still advisory. An augmenting path can move
        # earlier assignments without dropping them or changing their priority.
        for wid in candidates:
            if wid in seen:
                continue
            seen.add(wid)
            previous=used_workers[wid]
            replacement=find_worker((previous["repository"],previous["branch"]),seen)
            if replacement is not None:
                previous["workerId"]=replacement
                used_workers[replacement]=previous
                return wid
        return None
    # For small inventories, Python's stable sort avoids bucket overhead.
    # Large inventories use bounded integer priorities and preserve FIFO ties.
    use_buckets = len(tasks) >= 256
    rows = [[] for _ in range(101)] if use_buckets else []
    task_ids=set()
    for item in tasks:
        if not isinstance(item,dict) or set(item)!=_TASK:
            raise ValueError("Invalid task observation")
        tid=item["taskId"]
        validate_session_id(tid)
        if tid in task_ids:
            raise ValueError("Duplicate task identity")
        task_ids.add(tid)
        resource=_resource(item["repository"],item["branch"])
        for field in ("head","observedHead"):
            immutable_read_key(resource[0],item[field],"README.md")
        if type(item["dependenciesVerified"]) is not bool or type(item["priority"]) is not int or not 0<=item["priority"]<=100:
            raise ValueError("Invalid dependency or priority observation")
        if use_buckets:
            rows[item["priority"]].append((item,resource))
        else:
            rows.append((item,resource))
    if not set(estimates)<=task_ids:
        raise ValueError("Estimate outside task inventory")
    assignments,deferred=[],{}
    limit=min(max_parallel,len(eligible))
    ordered = (chain.from_iterable(reversed(rows)) if use_buckets
               else sorted(rows, key=lambda pair: -pair[0]["priority"]))
    for item,resource in ordered:
        tid=item["taskId"]
        if item["head"]!=item["observedHead"]:
            deferred[tid]="HEAD_CHANGED"
        elif not item["dependenciesVerified"]:
            deferred[tid]="DEPENDENCY_UNVERIFIED"
        elif resource in used:
            deferred[tid]="BRANCH_OCCUPIED"
        elif remaining_starts is not None and len(assignments)>=remaining_starts:
            deferred[tid]="START_LIMIT"
        elif remaining_seconds is not None and tid not in estimates:
            deferred[tid]="ESTIMATE_MISSING"
        elif remaining_seconds is not None and estimates[tid]+reserve_seconds>remaining_seconds:
            deferred[tid]="TIME_FIT"
        elif len(assignments)>=limit:
            deferred[tid]="NO_OBSERVED_SLOT"
        else:
            worker=find_worker(resource,set())
            if worker is None:
                deferred[tid]="NO_AUTHORIZED_RESOURCE_SLOT"
                continue
            assignment={"taskId":tid,"workerId":worker,
                        "repository":resource[0],"branch":resource[1],"head":item["head"]}
            assignments.append(assignment)
            used_workers[worker]=assignment
            used.add(resource)
    return {"assignments":assignments,"deferred":deferred,
            "observedAvailableWorkers":len(eligible),"execution":"ADVISORY_ONLY"}
