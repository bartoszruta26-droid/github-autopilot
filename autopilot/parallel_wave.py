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
    # Keep only the most recent normalization for repeated branch observations.
    last_pair = last_resource = None

    def normalize(repository, branch):
        nonlocal last_pair, last_resource
        pair = (repository, branch)
        if type(repository) is not str or type(branch) is not str:
            return _resource(repository, branch)
        if pair != last_pair:
            last_resource = _resource(repository, branch)
            last_pair = pair
        return last_resource

    def resource_pair(item):
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError("Expected a repository and branch pair")
        return normalize(*item)

    used = {resource_pair(item) for item in occupied}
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
    limit = min(max_parallel, len(eligible))
    capacity = limit if remaining_starts is None else min(limit, remaining_starts)

    # For small inventories, Python's stable sort avoids bucket overhead.
    # Large inventories use bounded integer priorities and preserve FIFO ties.
    use_buckets = len(tasks) >= 256
    rows = [[] for _ in range(101)] if use_buckets else []
    task_ids=set()
    needed = set()
    time_budget = None if remaining_seconds is None else remaining_seconds - reserve_seconds

    def time_failure(tid):
        if time_budget is None:
            return None
        estimate = estimates.get(tid)
        if estimate is None:
            return "ESTIMATE_MISSING"
        if estimate > time_budget:
            return "TIME_FIT"
        return None

    for item in tasks:
        if not isinstance(item,dict) or set(item)!=_TASK:
            raise ValueError("Invalid task observation")
        tid=item["taskId"]
        validate_session_id(tid)
        if tid in task_ids:
            raise ValueError("Duplicate task identity")
        task_ids.add(tid)
        resource=normalize(item["repository"],item["branch"])
        for field in ("head","observedHead"):
            immutable_read_key(resource[0],item[field],"README.md")
        if type(item["dependenciesVerified"]) is not bool or type(item["priority"]) is not int or not 0<=item["priority"]<=100:
            raise ValueError("Invalid dependency or priority observation")
        if (worker_scopes is not None and capacity and resource not in used
                and item["dependenciesVerified"] and item["head"] == item["observedHead"]
                and time_failure(tid) is None):
            needed.add(resource)
        if use_buckets:
            rows[item["priority"]].append((item,resource))
        else:
            rows.append((item,resource))
    if not estimates.keys() <= task_ids:
        raise ValueError("Estimate outside task inventory")
    del task_ids
    scoped_workers = {}
    if worker_scopes is not None:
        if not isinstance(worker_scopes, dict) or set(worker_scopes) != worker_ids:
            raise ValueError("Explicit scope for every observed worker required")
        # Index directly in inventory order. Even inactive scopes need validation.
        for worker in workers:
            wid = worker["workerId"]
            resources = worker_scopes[wid]
            if not isinstance(resources, (list, tuple)):
                raise ValueError("Invalid worker resource scope")
            active = worker["available"] and worker["authorized"]
            for pair in resources:
                resource = resource_pair(pair)
                if active and resource in needed:
                    candidates = scoped_workers.setdefault(resource, [])
                    if not candidates or candidates[-1] != wid:
                        candidates.append(wid)
                        # Before any search, including recursive reassignment,
                        # at most capacity - 1 workers are in use. The first
                        # capacity distinct candidates thus include a free one.
                        if len(candidates) == capacity:
                            needed.remove(resource)
    del needed, worker_ids

    used_workers = {}
    saturated = set()

    def find_worker(resource, seen):
        candidates = scoped_workers.get(resource, ())
        for wid in candidates:
            if wid not in used_workers:
                return wid
        # A failed top-level search proves every visited worker is in a
        # closed, fully matched set. Later additions cannot free any of them.
        for wid in candidates:
            if wid in seen or wid in saturated:
                continue
            seen.add(wid)
            previous = used_workers[wid]
            replacement = find_worker((previous["repository"], previous["branch"]), seen)
            if replacement is not None:
                previous["workerId"] = replacement
                used_workers[replacement] = previous
                return wid
        return None

    assignments,deferred=[],{}
    if use_buckets:
        ordered = chain.from_iterable(reversed(rows))
    else:
        rows.sort(key=lambda pair: -pair[0]["priority"])
        ordered = rows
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
        elif (failure := time_failure(tid)) is not None:
            deferred[tid] = failure
        elif len(assignments)>=limit:
            deferred[tid]="NO_OBSERVED_SLOT"
        else:
            if worker_scopes is None:
                worker = eligible[len(assignments)]
            else:
                seen = set()
                worker = find_worker(resource, seen)
                if worker is None:
                    saturated.update(seen)
                    scoped_workers.pop(resource, None)
            if worker is None:
                deferred[tid]="NO_AUTHORIZED_RESOURCE_SLOT"
                continue
            assignment={"taskId":tid,"workerId":worker,
                        "repository":resource[0],"branch":resource[1],"head":item["head"]}
            assignments.append(assignment)
            if worker_scopes is not None:
                used_workers[worker] = assignment
            used.add(resource)
    return {"assignments":assignments,"deferred":deferred,
            "observedAvailableWorkers":len(eligible),"execution":"ADVISORY_ONLY"}
