"""Local synthetic-only timing of deterministic context-selection fixtures."""
from copy import deepcopy
from statistics import median
from time import perf_counter_ns

from autopilot.context import select_context
from autopilot.synthetic_context_fixture import synthetic_context_fixture


def benchmark_synthetic_context(repository, head, *, count=256, required_count=4,
                                seed=0, budget_bytes=1_048_576,
                                warmups=2, repeats=7, clock=perf_counter_ns):
    """Run bounded fixture selection; results never attest a host or network."""
    if type(budget_bytes) is not int or not 0 <= budget_bytes <= 1_000_000_000:
        raise ValueError("Invalid synthetic context budget")
    if (type(warmups) is not int or not 0 <= warmups <= 16 or
            type(repeats) is not int or not 1 <= repeats <= 64 or
            not callable(clock)):
        raise ValueError("Invalid synthetic context timing controls")
    fixture = synthetic_context_fixture(repository, head, count=count,
                                        required_count=required_count, seed=seed)
    def select():
        return select_context(fixture["repository"], head, fixture["entries"],
                              budget_bytes=budget_bytes)
    baseline = None

    def verify(plan):
        nonlocal baseline
        if baseline is None:
            baseline = deepcopy(plan)
        elif baseline != plan:
            raise ValueError("Context selection changed between identical fixtures")

    for _ in range(warmups):
        verify(select())
    samples = []
    for _ in range(repeats):
        start = clock()
        plan = select()
        stop = clock()
        if type(start) is not int or type(stop) is not int or start < 0 or stop < start:
            raise ValueError("Invalid synthetic clock sample")
        verify(plan)
        samples.append(stop - start)
    wall_median = median(samples)
    ordered_samples = sorted(samples)
    p95_rank = (95 * len(samples) + 99) // 100 - 1
    p90_rank = (90 * len(samples) + 99) // 100 - 1
    return {
        "observation": "SYNTHETIC", "sourceHead": head,
        "fixtureCount": count, "seed": seed, "budgetBytes": budget_bytes,
        "requiredCount": required_count, "warmups": warmups, "repeats": repeats,
        "ready": baseline["ready"], "selectedCount": len(baseline["selected"]),
        "omittedCount": len(baseline["omitted"]), "usedBytes": baseline["usedBytes"],
        "wallSamplesNs": tuple(samples), "medianWallNs": wall_median,
        "p95WallNs": ordered_samples[p95_rank],
        "p90WallNs": ordered_samples[p90_rank],
        "medianAbsoluteDeviationWallNs": median(abs(x - wall_median) for x in samples),
        "minWallNs": ordered_samples[0], "maxWallNs": ordered_samples[-1],
        "wallSpreadNs": ordered_samples[-1] - ordered_samples[0],
        "hostSpeedup": None, "quotaSavings": None, "verifiedGitBlobs": False,
    }
