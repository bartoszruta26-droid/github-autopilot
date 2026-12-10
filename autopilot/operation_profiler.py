"""Monotonic local-operation measurements; no host timing or evidence claims."""
from collections import defaultdict
from contextlib import contextmanager
import math
import re
import time

_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MAX_RECORDS = 10000


class OperationProfiler:
    """Private bounded measurement ledger for one actual local run."""

    def __init__(self, *, clock_ns=time.monotonic_ns):
        if not callable(clock_ns):
            raise ValueError("Expected monotonic clock callback")
        self._clock=clock_ns
        self._last=None
        self._start=self._now()
        self._first_emission=None
        self._rows=[]
        self._invalid_measurements=0
        self._active=False

    def _now(self):
        value=self._clock()
        if type(value) is not int or value<0 or (self._last is not None and value<self._last):
            raise ValueError("Invalid or regressing monotonic observation")
        self._last=value
        return value

    def local_emission(self):
        """Call only after actual local emission; not proof of UI delivery."""
        now=self._now()
        if self._first_emission is None:
            self._first_emission=(now-self._start)//1000000

    @contextmanager
    def measure(self, provider, operation):
        """Measure returned/raised duration, never infer provider success."""
        if any(not isinstance(x,str) or not _LABEL.fullmatch(x) for x in (provider,operation)):
            raise ValueError("Expected bounded safe measurement labels")
        if self._active or len(self._rows)+self._invalid_measurements>=_MAX_RECORDS:
            raise RuntimeError("Local measurement must be sequential and bounded")
        start=self._now()
        self._active=True
        outcome="RETURNED"
        try:
            yield
        except BaseException:
            outcome="RAISED"
            raise
        finally:
            self._active=False
            try:
                duration=(self._now()-start)//1000000
            except Exception:
                # Reject unusable timing evidence without replacing an already
                # raised executor failure. A successful return still fails closed.
                self._invalid_measurements+=1
                if outcome!="RAISED":
                    raise
            else:
                self._rows.append({"provider":provider,"operation":operation,
                                   "elapsedMs":duration,"outcome":outcome})

    def summary(self):
        groups=defaultdict(list)
        for row in self._rows:
            groups[(row["provider"],row["operation"])].append(row)
        operations=[]
        for (provider,operation),rows in sorted(groups.items()):
            values=sorted(row["elapsedMs"] for row in rows)
            middle=len(values)//2
            p50=values[middle] if len(values)%2 else (values[middle-1]+values[middle])/2
            operations.append({"provider":provider,"operation":operation,
                "count":len(rows),"raised":sum(row["outcome"]=="RAISED" for row in rows),
                "p50Ms":p50,"p95Ms":values[math.ceil(.95*len(values))-1],
                "totalMs":sum(values)})
        return {"observation":"LOCAL_MONOTONIC","hostEvidenceReady":False,
                "firstLocalEmissionMs":self._first_emission,
                "elapsedMs":(self._now()-self._start)//1000000,
                "activeMeasurement":self._active,"operations":operations,
                "invalidMeasurements":self._invalid_measurements}
