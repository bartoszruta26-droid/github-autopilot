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
        if not isinstance(path,str) or not path or not isinstance(items,(tuple,list)) or not items or not set(items)<=known:
            raise ValueError("Invalid test mapping")
    def full(reason):
        return {"action":"FULL_PREFLIGHT","suites":list(suites),"reason":reason,
                "fullCIRequired":True}
    if not mapping_complete or impact.get("action")!="ADVISORY_IMPACT":
        return full("IMPACT_OR_MAPPING_UNCONFIRMED")
    paths=impact.get("paths")
    if not isinstance(paths,(list,tuple)) or not paths or any(p not in path_to_suites for p in paths):
        return full("UNMAPPED_CHANGE")
    chosen=set(mandatory)
    for path in paths:
        chosen.update(path_to_suites[path])
    return {"action":"ADVISORY_PREFLIGHT","suites":[s for s in suites if s in chosen],
            "reason":None,"fullCIRequired":True}
