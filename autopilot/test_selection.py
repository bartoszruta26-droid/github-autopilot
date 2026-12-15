"""Advisory early test ordering. Full required CI is never suppressed."""


def select_preflight(impact, *, suites, mandatory, path_to_suites, mapping_complete):
    """Choose relevant fast preflight suites from a reviewed mapping.

    Even a complete static graph does not establish full test coverage.
    Unmapped or incomplete changes return all known suites.
    """
    if type(mapping_complete) is not bool:
        raise ValueError("Explicit mapping completeness required")
    if not isinstance(suites,(list,tuple)) or not isinstance(mandatory,(list,tuple)):
        raise ValueError("Expected reviewed suite lists")
    if any(not isinstance(s,str) or not s.strip() for s in (*suites,*mandatory)):
        raise ValueError("Invalid suite identifier")
    known=set(suites)
    if len(known)!=len(suites) or len(set(mandatory))!=len(mandatory) or not set(mandatory)<=known:
        raise ValueError("Invalid mandatory test inventory")
    if not isinstance(path_to_suites,dict):
        raise ValueError("Expected reviewed path mapping")
    for path,items in path_to_suites.items():
        if not isinstance(path,str) or not path.strip() or not isinstance(items,(tuple,list)) or not items or any(not isinstance(item,str) for item in items) or not set(items)<=known:
            raise ValueError("Invalid test mapping")
    def full(reason):
        return {"action":"FULL_PREFLIGHT","suites":list(suites),"reason":reason,
                "fullCIRequired":True}
    if not mapping_complete or not isinstance(impact,dict) or impact.get("action")!="ADVISORY_IMPACT":
        return full("IMPACT_OR_MAPPING_UNCONFIRMED")
    paths=impact.get("paths")
    if not isinstance(paths,(list,tuple)) or not paths or any(not isinstance(p,str) or not p.strip() or p not in path_to_suites for p in paths):
        return full("UNMAPPED_CHANGE")
    chosen=set(mandatory)
    for path in paths:
        chosen.update(path_to_suites[path])
    return {"action":"ADVISORY_PREFLIGHT","suites":[s for s in suites if s in chosen],
            "reason":None,"fullCIRequired":True}

def audit_preflight(plan, *, expected_head, observed_head, full_results, evidence_verified):
    """Compare selected suites with an independently observed full test run.

    A missed failing suite is a false negative for early selection. An
    all-green full run is not evidence that omitted tests are unnecessary.
    """
    from autopilot.bootstrap import immutable_read_key
    immutable_read_key("local/repo",expected_head,"README.md")
    immutable_read_key("local/repo",observed_head,"README.md")
    if type(evidence_verified) is not bool:
        raise ValueError("Explicit evidence verification required")
    if not isinstance(plan,dict) or plan.get("fullCIRequired") is not True:
        raise ValueError("Mandatory full CI contract required")
    selected=plan.get("suites")
    if not isinstance(selected,list) or any(not isinstance(s,str) or not s.strip() for s in selected) or len(set(selected))!=len(selected):
        raise ValueError("Invalid selected suite inventory")
    if not isinstance(full_results,dict) or not full_results or any(
        not isinstance(s,str) or not s.strip() or v not in ("PASS","FAIL","NOT_RUN")
        for s,v in full_results.items()):
        raise ValueError("Invalid full suite observations")
    if not set(selected)<=set(full_results):
        raise ValueError("Selected suite missing from full inventory")
    if expected_head!=observed_head or not evidence_verified or "NOT_RUN" in full_results.values():
        return {"decision":"PARTIAL","missedFailures":None,"fullCIRequired":True}
    failures=sorted(s for s,v in full_results.items() if v=="FAIL")
    missed=sorted(set(failures)-set(selected))
    return {"decision":"FALSE_NEGATIVE" if missed else "OBSERVED_COVERAGE" if failures else "NO_FAILURE_OBSERVED",
            "missedFailures":missed,"observedFailures":failures,"fullCIRequired":True}
