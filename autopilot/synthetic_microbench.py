"""Bounded local synthetic microbenchmark; no remote, host or quota attestation.

This helper executes only a caller-provided, already authorized local callable.
Never infer independent workers, optimization benefit, or host measurements.
"""
import re
from statistics import median
from time import perf_counter_ns, process_time_ns


def measure_synthetic(operation, *, head_sha, warmups=2, repeats=9,
                      wall_clock=perf_counter_ns, cpu_clock=process_time_ns):
    """Measure separate elapsed and process CPU time after unmeasured warmups.

    Clock injection permits deterministic offline tests. All reported values
    describe the caller's local synthetic execution only, not ChatGPT hosting.
    """
    if not callable(operation) or not callable(wall_clock) or not callable(cpu_clock):
        raise ValueError("A callable operation and both clocks are required")
    if not isinstance(head_sha, str) or re.fullmatch(r"[a-f0-9]{40}", head_sha) is None:
        raise ValueError("Full source SHA required")
    if type(warmups) is not int or type(repeats) is not int:
        raise ValueError("Integer warmup and repeat counts required")
    if not 0 <= warmups <= 64 or not 1 <= repeats <= 256:
        raise ValueError("Unbounded microbenchmark request")
    for _ in range(warmups):
        operation()
    wall_values, cpu_values = [], []
    for _ in range(repeats):
        wall_start = wall_clock()
        cpu_start = cpu_clock()
        operation()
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
    return {
        "observation": "SYNTHETIC",
        "sourceHead": head_sha,
        "warmups": warmups,
        "repeats": repeats,
        "medianWallNs": median(wall_values),
        "medianCpuNs": median(cpu_values),
        "minWallNs": min(wall_values),
        "maxWallNs": max(wall_values),
        "wallSamplesNs": tuple(wall_values),
        "cpuSamplesNs": tuple(cpu_values),
        "hostSpeedup": None,
        "quotaSavings": None,
    }
