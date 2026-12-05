"""Explicit review stages; never changes model effort or grants authorization."""
def review_plan(*, mutation, reversible, public_contract, multi_module,
                uncertainty, remaining_seconds, minimum_seconds, authorized):
    flags = (mutation, reversible, public_contract, multi_module, authorized)
    if any(type(x) is not bool for x in flags):
        raise ValueError("Explicit boolean observations required")
    if uncertainty not in ("LOW", "MEDIUM", "HIGH"):
        raise ValueError("Invalid uncertainty")
    if any(type(x) is not int or x < 0 for x in
           (remaining_seconds, minimum_seconds)):
        raise ValueError("Invalid budget")
    if minimum_seconds == 0:
        raise ValueError("Positive minimum required")
    if public_contract or (mutation and not reversible) or uncertainty == "HIGH":
        stages = ("scope", "design", "edge_case_review", "independent_verification")
    elif multi_module or uncertainty == "MEDIUM":
        stages = ("scope_and_design", "critique", "independent_verification")
    elif mutation:
        stages = ("scope_and_design", "independent_verification")
    else:
        stages = ("scope_and_evidence",)
    action = ("REVIEW_AUTHORIZATION" if not authorized else
              "DEFER" if remaining_seconds < minimum_seconds * len(stages)
              else "REVIEW")
    return {"stages": list(stages), "nextAction": action,
            "minimumSeconds": minimum_seconds * len(stages),
            "mutationAuthorized": False, "modelEffort": None}
