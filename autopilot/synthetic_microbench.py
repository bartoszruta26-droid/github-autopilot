"""Bounded local synthetic microbenchmark; no remote, host or quota attestation.

This helper executes only a caller-provided, already authorized local callable.
Never infer independent workers, optimization benefit, or host measurements.
"""
import re
from statistics import median
from time import perf_counter_ns, process_time_ns


def measure_synthetic(operation, *, head_sha, warmups=2, repeats=9,
                      wall_clock=perf_counter_ns, cpu_clock=process_time_ns,
                      verify_result=None):
    """Measure separate elapsed and process CPU time after unmeasured warmups.

    Clock injection permits deterministic offline tests. All reported values
    describe the caller's local synthetic execution only, not ChatGPT hosting.
    """
    if not callable(operation) or not callable(wall_clock) or not callable(cpu_clock):
        raise ValueError("A callable operation and both clocks are required")
    if verify_result is not None and not callable(verify_result):
        raise ValueError("Result verification must be callable")
    if not isinstance(head_sha, str) or re.fullmatch(r"[a-f0-9]{40}", head_sha) is None:
        raise ValueError("Full source SHA required")
    if type(warmups) is not int or type(repeats) is not int:
        raise ValueError("Integer warmup and repeat counts required")
    if not 0 <= warmups <= 64 or not 1 <= repeats <= 256:
        raise ValueError("Unbounded microbenchmark request")
    result_checks = 0

    def check(value):
        nonlocal result_checks
        if verify_result is None:
            return
        verdict = verify_result(value)
        if type(verdict) is not bool:
            raise ValueError("Synthetic result checker must return a boolean")
        if not verdict:
            raise ValueError("Synthetic operation failed caller result check")
        result_checks += 1

    for _ in range(warmups):
        check(operation())
    wall_values, cpu_values = [], []
    for _ in range(repeats):
        wall_start = wall_clock()
        cpu_start = cpu_clock()
        result = operation()
        cpu_end = cpu_clock()
        wall_end = wall_clock()
        if any(type(x) is not int or x < 0
               for x in (wall_start, wall_end, cpu_start, cpu_end)):
            raise ValueError("Invalid clock observation")
        wall_elapsed = wall_end - wall_start
        cpu_elapsed = cpu_end - cpu_start
        if wall_elapsed < 0 or cpu_elapsed < 0:
            raise ValueError("Clock regressed")
        wall_values.append(wall_elapsed)
        cpu_values.append(cpu_elapsed)
        # Caller-supplied result checks are outside the measured operation.
        check(result)
    rank = (95 * len(wall_values) + 99) // 100 - 1
    rank99 = (99 * len(wall_values) + 99) // 100 - 1
    sorted_wall = sorted(wall_values)
    sorted_cpu = sorted(cpu_values)
    wall_median = median(wall_values)
    cpu_median = median(cpu_values)
    min_cpu, max_cpu = sorted_cpu[0], sorted_cpu[-1]
    min_wall, max_wall = sorted_wall[0], sorted_wall[-1]
    return {
        "observation": "SYNTHETIC",
        "sourceHead": head_sha,
        "warmups": warmups,
        "repeats": repeats,
        "medianWallNs": wall_median,
        "medianCpuNs": cpu_median,
        "p95WallNs": sorted_wall[rank],
        "p95CpuNs": sorted_cpu[rank],
        "p99WallNs": sorted_wall[rank99],
        "p99CpuNs": sorted_cpu[rank99],
        "medianAbsoluteDeviationWallNs": median(abs(x - wall_median) for x in wall_values),
        "medianAbsoluteDeviationCpuNs": median(abs(x - cpu_median) for x in cpu_values),
        "minWallNs": min_wall,
        "maxWallNs": max_wall,
        "minCpuNs": min_cpu,
        "maxCpuNs": max_cpu,
        "wallSpreadNs": max_wall - min_wall,
        "cpuSpreadNs": max_cpu - min_cpu,
        "wallSamplesNs": tuple(wall_values),
        "cpuSamplesNs": tuple(cpu_values),
        "hostSpeedup": None,
        "quotaSavings": None,
        "callerResultChecks": result_checks,
        "independentEquivalenceProven": False,
    }
