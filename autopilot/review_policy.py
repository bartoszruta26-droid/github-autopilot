"""Historical AP-179 interface backed exclusively by the canonical review policy.

No independent policy, host model effort control or mutation authority.
"""
from autopilot.adaptive_review import select_review

# Translate the historical presentation only. All stage counts, budget
# admission and authorization decisions come from the canonical selector.
_LABELS = {
    1: ("scope_and_evidence",),
    2: ("scope_and_design", "independent_verification"),
    3: ("scope_and_design", "critique", "independent_verification"),
    4: ("scope", "design", "edge_case_review", "independent_verification"),
}


def review_plan(*, mutation, reversible, public_contract, multi_module,
                uncertainty, remaining_seconds, minimum_seconds, authorized):
    """Compatibility adapter for the historical explicit review interface."""
    if type(mutation) is not bool:
        raise ValueError("Explicit mutation observation required")
    if uncertainty not in ("LOW", "MEDIUM", "HIGH"):
        raise ValueError("Invalid uncertainty")
    if type(remaining_seconds) is not int or type(minimum_seconds) is not int:
        raise ValueError("Explicit integer budget required")
    canonical = select_review(
        read_only=not mutation, high_risk=False, public_contract=public_contract,
        cross_module=multi_module, uncertain=False, reversible=reversible,
        authorized=authorized, required_checks=(), available_seconds=remaining_seconds,
        minimum_stage_seconds=minimum_seconds, uncertainty_level=uncertainty)
    return {
        "stages": list(_LABELS[len(canonical["stages"])]),
        "nextAction": {"PRESERVE_AND_RESUME": "DEFER"}.get(canonical["action"], canonical["action"]),
        "minimumSeconds": canonical["minimumSeconds"],
        "mutationAuthorized": False,
        "modelEffort": None,
    }
