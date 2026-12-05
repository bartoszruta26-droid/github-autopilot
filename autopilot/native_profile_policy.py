"""Advisory comparison only: never deploys a backend."""
import math
import statistics


def _stats(samples):
    if len(samples) < 11 or any(type(x) not in (int, float) or not math.isfinite(x) or x <= 0 for x in samples):
        raise ValueError('Need at least 11 finite positive samples')
    return statistics.median(samples), sorted(samples)[math.ceil(.95 * len(samples)) - 1]


def review_profile(baseline, candidate, *, extra_build_seconds):
    if type(extra_build_seconds) not in (int, float) or not math.isfinite(extra_build_seconds) or extra_build_seconds < 0:
        raise ValueError('Invalid build overhead')
    if len(baseline) != len(candidate):
        raise ValueError('Unequal sample counts')
    base, base95 = _stats(baseline)
    cand, cand95 = _stats(candidate)
    improvement = (base - cand) / base
    p95_ratio = cand95 / base95
    eligible = cand <= .9 * base and cand95 <= 1.05 * base95
    saving = base - cand
    break_even = math.ceil(extra_build_seconds * 1e9 / saving) if saving > 0 else None
    return {'medianImprovementFraction': improvement, 'p95Ratio': p95_ratio,
            'breakEvenCallsEstimate': break_even,
            'decision': 'REPEAT_EXPERIMENT' if eligible else 'KEEP_O3',
            'productionEnabled': False}
