"""Explicit review-depth policy; not a model effort control."""


def select_review(*, read_only, high_risk, public_contract, cross_module,
                  uncertain, reversible, authorized, required_checks,
                  requested_stages=None, available_seconds=None, minimum_stage_seconds=None,
                  uncertainty_level=None):
    """Choose evidence stages without weakening mandatory checks or scope."""
    if any(type(x) is not bool for x in (read_only,high_risk,public_contract,
            cross_module,uncertain,reversible,authorized)):
        raise ValueError("Explicit risk and authorization observations required")
    if (not isinstance(required_checks,(list,tuple)) or
            any(not isinstance(x,str) or not x.strip() for x in required_checks)
            or len(set(required_checks))!=len(required_checks)):
        raise ValueError("Invalid mandatory check inventory")
    if requested_stages is not None and (type(requested_stages) is not int or not 1<=requested_stages<=4):
        raise ValueError("Invalid requested review depth")
    if available_seconds is not None and (type(available_seconds) is not int or available_seconds<0):
        raise ValueError("Invalid observed budget")
    if minimum_stage_seconds is not None and (type(minimum_stage_seconds) is not int
            or minimum_stage_seconds<1):
        raise ValueError("Invalid minimum stage duration")
    if uncertainty_level is not None and uncertainty_level not in ("LOW","MEDIUM","HIGH"):
        raise ValueError("Invalid uncertainty level")
    count=1 if read_only and reversible and not uncertain else 2
    if public_contract or cross_module or not reversible:
        count=max(count,3)
    # Irreversible effects and mutations of public contracts require edge-case
    # review, even if the caller did not separately mark them high risk.
    if (high_risk or (not read_only and (public_contract or not reversible))
            or (uncertain and (public_contract or cross_module or not reversible))):
        count=4
    # Explicit levels recover the historical policy without replacing or
    # weakening any existing boolean risk observation. Legacy callers retain
    # their existing stages unless they opt into the additional classification.
    if uncertainty_level is not None:
        if uncertainty_level=="MEDIUM":
            count=max(count,3)
        if uncertainty_level=="HIGH" or public_contract:
            count=4
    count=max(count,requested_stages or 1)
    stages={1:["EVIDENCE"],
            2:["ANALYSIS","EVIDENCE"],
            3:["DESIGN","INDEPENDENT_REVIEW","EVIDENCE"],
            4:["DESIGN","INDEPENDENT_REVIEW","EDGE_CASE_REVIEW","EVIDENCE"]}[count]
    minimum_seconds=count*minimum_stage_seconds if minimum_stage_seconds is not None else None
    result={"stages":stages,"mandatoryChecks":list(required_checks),
            "action":"REVIEW_AUTHORIZATION" if not authorized else
                "OBSERVE_BUDGET" if available_seconds is None else
                "PRESERVE_AND_RESUME" if (available_seconds==0 or
                    (minimum_seconds is not None and available_seconds<minimum_seconds)) else "REVIEW",
            "controlsModelEffort":False}
    if minimum_seconds is not None:
        result["minimumSeconds"]=minimum_seconds
    return result
