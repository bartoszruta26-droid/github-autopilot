"""Advisory V2 pass selection over an authoritative, already authorized queue.

No task creation, mutation, timer or host execution. A caller supplies the
ordered roadmap, verified checkpoint, observed commit counts for this pass,
and fresh clock. Keep all pass decisions under the same checkpoint lock.
"""
import hashlib
import heapq
import json
from autopilot.checkpoint import validate_checkpoint, MAX_OPERATION_ATTEMPTS
from autopilot.continuity import decide_run
from autopilot.time_budget import observe_budget, commit_admission

DEFAULT_VERSIONS=1
DEFAULT_PASSES_PER_WINDOW=1
DEFAULT_WORKS=12
DEFAULT_TASKS=12
DEFAULT_COMMITS=12
DEFAULT_BATCH_STEPS=DEFAULT_VERSIONS*DEFAULT_WORKS*DEFAULT_TASKS


def _positive(value, ceiling=10000):
    if type(value) is not int or not 1<=value<=ceiling:
        raise ValueError("Invalid profile bound")
    return value


def _key(value):
    if not isinstance(value,str) or not value.strip() or len(value)>256:
        raise ValueError("Invalid roadmap identity")
    return value


def _development_members(remaining, by_id, versions, works, tasks, blocked_tasks):
    """Select a dependency-closed fresh window inside the ordered group caps.

    A prerequisite outside the allowed groups cannot expand the window.
    If no dependency-closed membership exists, retain a bounded blocked
    window rather than repeatedly advancing empty passes.
    """
    version_slots={}
    groups={}
    fallback=[]
    fallback_counts={}
    for version,work,task in remaining:
        if version not in version_slots:
            if len(version_slots)>=versions:
                continue
            version_slots[version]=set()
        if work not in version_slots[version]:
            if len(version_slots[version])>=works:
                continue
            version_slots[version].add(work)
        group=(version,work)
        groups[task]=group
        if fallback_counts.get(group,0)<tasks:
            fallback.append(task)
            fallback_counts[group]=fallback_counts.get(group,0)+1
    done={key for key,row in by_id.items() if row["state"]=="DONE"}
    rank={key:i for i,key in enumerate(groups)}
    dependents={key:[] for key in groups}
    indegree={}
    for key in groups:
        deps=set(by_id[key]["dependsOn"])-done
        indegree[key]=len(deps)
        for dep in deps:
            if dep in dependents:
                dependents[dep].append(key)
    ready=[(rank[key],key) for key in groups if indegree[key]==0]
    heapq.heapify(ready)
    counts={}
    selected=set()
    while ready:
        _,key=heapq.heappop(ready)
        group=groups[key]
        row=by_id[key]
        # Do not spend a fresh task slot on work that cannot be admitted.
        # Unresolved prerequisites remain unresolved; the fallback preserves blockers.
        if (key in blocked_tasks or row["state"]!="READY"
                or row.get("externalDependsOn")
                or row.get("attempts",0)>=MAX_OPERATION_ATTEMPTS):
            continue
        if counts.get(group,0)>=tasks:
            continue
        selected.add(key)
        counts[group]=counts.get(group,0)+1
        for dependent in dependents[key]:
            indegree[dependent]-=1
            if indegree[dependent]==0:
                heapq.heappush(ready,(rank[dependent],dependent))
    # Preserve canonical roadmap ordering in the immutable pass snapshot.
    return [key for key in groups if key in selected] if selected else fallback


def plan_profile_pass(checkpoint, *, roadmap, repair_ids, pass_number,
                      observed_head, observed_at, commit_counts=None,
                      versions=DEFAULT_VERSIONS, works=DEFAULT_WORKS,
                      tasks=DEFAULT_TASKS, commits=DEFAULT_COMMITS,
                      reserve_seconds=10, blocked_tasks=(),
                      confirmed_operations=(), pass_window=None):
    """Select one safe next action without resetting the command deadline.

    roadmap is an ordered list of (version, work, task ID) triples covering
    the existing checkpoint. Version and work labels must form contiguous
    groups; completed tasks are never selected. Count targets are admission
    bounds for a pass, not permission to create new work or skip a dependency.
    An exhausted batch with remaining work is not COMPLETE. The caller must
    persist passWindow under its existing checkpoint lock and supply it on
    later observations of that pass; otherwise this is a fresh selection.
    """
    validate_checkpoint(checkpoint)
    _positive(pass_number,1000000)
    for n in (versions,works,tasks,commits):
        _positive(n)
    if "timeBudget" not in checkpoint:
        raise ValueError("Timed profile requires the original command budget")
    by_id={row["id"]:row for row in checkpoint["tasks"]}
    if not isinstance(roadmap,(list,tuple)) or len(roadmap)!=len(by_id):
        raise ValueError("Roadmap must cover existing tasks exactly")
    ids=set()
    seen_versions=set()
    seen_works=set()
    previous_version=previous_work=None
    ordered=[]
    for row in roadmap:
        if not isinstance(row,(list,tuple)) or len(row)!=3:
            raise ValueError("Expected roadmap version/work/task triple")
        version,work,task=map(_key,row)
        if task not in by_id or task in ids:
            raise ValueError("Unknown or duplicate roadmap task")
        if version!=previous_version:
            if version in seen_versions:
                raise ValueError("Noncontiguous roadmap version")
            seen_versions.add(version)
            previous_version=version
            previous_work=None
        if work!=previous_work:
            key=(version,work)
            if key in seen_works:
                raise ValueError("Noncontiguous roadmap work")
            seen_works.add(key)
            previous_work=work
        ids.add(task)
        ordered.append((version,work,task))
    if ids!=set(by_id):
        raise ValueError("Incomplete roadmap inventory")
    for group in (repair_ids,blocked_tasks):
        if (not isinstance(group,(list,tuple,set,frozenset))
                or any(not isinstance(k,str) or k not in by_id for k in group)
                or len(set(group))!=len(group)):
            raise ValueError("Invalid profile task IDs")
    if commit_counts is None:
        commit_counts={}
    if (not isinstance(commit_counts,dict) or any(
            key not in by_id or type(count) is not int or count<0
            for key,count in commit_counts.items())):
        raise ValueError("Invalid observed commit counts")
    observation=observe_budget(checkpoint["timeBudget"],observed_at,reserve_seconds=reserve_seconds)
    phase="REPAIR" if pass_number==1 else "DEVELOPMENT"
    remaining=[row for row in ordered if by_id[row[2]]["state"]!="DONE"]
    repair_remaining=[row[2] for row in remaining if row[2] in repair_ids]
    selected=[]
    if phase=="REPAIR":
        selected=repair_remaining
    else:
        selected=_development_members(remaining,by_id,versions,works,tasks,set(blocked_tasks))
    # Bind the original membership to the command and roadmap; a completed
    # version must not silently open a fifth slot during the same pass.
    scope={"repository":checkpoint["repository"],"branch":checkpoint.get("branch"),
           "sessionId":checkpoint.get("sessionId"),"passNumber":pass_number,
           "startedAt":checkpoint["timeBudget"]["startedAt"],
           "deadlineAt":checkpoint["timeBudget"]["deadlineAt"],
           "bounds":[versions,works,tasks,commits],
           "repairIds":sorted(repair_ids),
           "roadmapSha256":hashlib.sha256(json.dumps(ordered,ensure_ascii=False,
               separators=(",",":")).encode("utf-8")).hexdigest()}
    if pass_window is not None:
        if (not isinstance(pass_window,dict) or set(pass_window)!={"schema","scope","taskIds"}
                or pass_window["schema"]!="PROFILE-PASS-WINDOW-1"
                or not isinstance(pass_window["scope"],dict)
                or type(pass_window["scope"].get("passNumber")) is not int
                or not isinstance(pass_window["scope"].get("bounds"),list)
                or any(type(n) is not int for n in pass_window["scope"]["bounds"])
                or pass_window["scope"]!=scope):
            raise ValueError("Pass window identity mismatch")
        members=pass_window["taskIds"]
        if (not isinstance(members,list) or any(not isinstance(k,str) or k not in by_id for k in members)
                or len(members)!=len(set(members))):
            raise ValueError("Invalid pass window members")
        member_set=set(members)
        if members!=[row[2] for row in ordered if row[2] in member_set]:
            raise ValueError("Pass window order mismatch")
        if phase=="REPAIR":
            if not member_set<=set(repair_ids) or not set(repair_remaining)<=member_set:
                raise ValueError("Repair window omits unresolved repairs")
        else:
            groups={}
            for version,work,task in ordered:
                if task in member_set:
                    group=groups.setdefault(version,{})
                    group[work]=group.get(work,0)+1
            if len(groups)>versions or any(len(group)>works or any(n>tasks for n in group.values())
                                           for group in groups.values()):
                raise ValueError("Pass window exceeds profile bounds")
    else:
        members=list(selected)
    window={"schema":"PROFILE-PASS-WINDOW-1","scope":scope,"taskIds":list(members)}
    selected=[key for key in members if by_id[key]["state"]!="DONE"]
    selected_set=set(selected)
    if phase=="REPAIR":
        # A repair may depend on already authorized tasks outside repair_ids.
        # Derive their transitive closure without rewriting the durable window
        # (including windows saved by older versions). Do not admit unrelated
        # development tasks or bypass explicit blocks, caps or dependency checks.
        frontier=list(selected)
        while frontier:
            for dependency in by_id[frontier.pop()]["dependsOn"]:
                if dependency not in selected_set and by_id[dependency]["state"]!="DONE":
                    selected_set.add(dependency)
                    frontier.append(dependency)
        selected=[task for _,_,task in ordered if task in selected_set]
    excluded=set(by_id)-selected_set
    capped={key for key in selected if commit_counts.get(key,0)>=commits}
    effective_blocked=excluded|capped|set(blocked_tasks)
    decision=decide_run(checkpoint,observed_head=observed_head,
                        observed_at=observed_at,reserve_seconds=reserve_seconds,
                        blocked_tasks=sorted(effective_blocked),
                        confirmed_operations=confirmed_operations)
    action=decision["action"]
    # Reconciliation/verification deliberately remains higher priority than
    # pass selection or the count of previously committed changes.
    if observation["state"]!="RUNNING" and action=="EXECUTE":
        action="TIME_DRAIN" if observation["state"]=="DRAIN" else observation["state"]
    if action=="PLAN_NEXT_GOAL":
        if not remaining:
            action="COMPLETE"
        elif phase=="REPAIR" and not repair_remaining:
            action="NEXT_PASS"
        elif phase=="DEVELOPMENT" and not selected:
            action="NEXT_PASS"
        elif capped and selected_set<=capped:
            action="NEXT_PASS" if phase=="DEVELOPMENT" else "REVIEW_REPAIR_BLOCKERS"
        else:
            action="REVIEW_REPAIR_BLOCKERS" if phase=="REPAIR" else "REVIEW_BATCH_BLOCKERS"
    admission=commit_admission(checkpoint["timeBudget"],observed_at,
                                reserve_seconds=reserve_seconds)
    if action=="EXECUTE" and not admission["admit"]:
        action="TIME_DRAIN"
    # Capacity describes one selected development window, not completed work.
    # The command-level pass limit spans successive versions separately.
    # A repair window is separate and can span versions. Report only version
    # identities actually present in the frozen development membership.
    version_targets=[]
    if phase=="DEVELOPMENT":
        member_set=set(members)
        for version in dict.fromkeys(v for v,_,key in ordered if key in member_set):
            version_targets.append({"version":version,
                "targetPasses":DEFAULT_PASSES_PER_WINDOW,
                "worksPerPass":works,"tasksPerWork":tasks,"commitsPerTask":commits,
                "targetWorkSlots":DEFAULT_PASSES_PER_WINDOW*works,
                "targetTaskSlots":DEFAULT_PASSES_PER_WINDOW*works*tasks,
                "targetCommitSlots":DEFAULT_PASSES_PER_WINDOW*works*tasks*commits,
                "remainingTasks":sum(v==version and by_id[key]["state"]!="DONE"
                                     for v,_,key in ordered)})
    return {**decision,"action":action,"terminal":action in ("COMPLETE","TIME_END","TIME_DRAIN","USER_STOP","HOST_LIMIT"),
            "versionTargets":version_targets,
            "passNumber":pass_number,"phase":phase,"selectedTaskIds":selected,
            "repairRemaining":repair_remaining,"cappedTaskIds":sorted(capped),
            "nextPassNumber":pass_number+1 if action=="NEXT_PASS" else None,
            "budget":observation["budget"],"commitTimeoutSeconds":admission["timeoutSeconds"] if action=="EXECUTE" else 0,
            "reportAfterCommit":True,"profile":"DEFAULT-PROFILE-V2", "passWindow":window}
