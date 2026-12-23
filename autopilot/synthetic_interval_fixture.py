"""Repeatable local-only time-window fixtures, never evidence of host concurrency."""
from collections import Counter
from datetime import datetime, timedelta, timezone

ORIGIN = datetime(2026, 12, 15, tzinfo=timezone.utc)


def synthetic_interval_fixture(*, count=10, duration_seconds=10,
                               stride_seconds=10):
    """Build bounded UTC interval events without measuring an executor.

    Stride below duration models overlap, equality models adjacency, and a
    greater stride models gaps. The synthetic source is always unverified.
    """
    if (type(count) is not int or not 0 <= count <= 4096 or
            type(duration_seconds) is not int or not 0 <= duration_seconds <= 3600 or
            type(stride_seconds) is not int or not 0 <= stride_seconds <= 3600):
        raise ValueError("Invalid bounded synthetic interval parameters")
    events = Counter()
    for i in range(count):
        start = ORIGIN + timedelta(seconds=i * stride_seconds)
        end = start + timedelta(seconds=duration_seconds)
        events[start] += 1
        events[end] -= 1
    return {
        "observation": "SYNTHETIC", "observedRuns": count,
        "totalRuns": count, "events": events,
        "hostConcurrencyProven": False, "hostSpeedup": None,
        "quotaSavings": None,
    }
