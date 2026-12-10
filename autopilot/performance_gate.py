"""Conservative performance gate; caller observations are not host attestation."""
import hashlib
import json
import math
from autopilot.benchmark import analyze_benchmark

_FIELDS = {"minPairs","minThroughputGain","maxP95Slowdown","minVerifiedUnits"}


def policy_digest(policy):
    """Freeze a policy before collecting candidate measurements."""
    if not isinstance(policy,dict) or set(policy)!=_FIELDS:
        raise ValueError("Invalid performance policy fields")
    if type(policy["minPairs"]) is not int or not 3<=policy["minPairs"]<=10000:
        raise ValueError("Invalid minimum pair count")
    if type(policy["minVerifiedUnits"]) is not int or policy["minVerifiedUnits"]<1:
        raise ValueError("Invalid minimum verified work")
    for key in ("minThroughputGain","maxP95Slowdown"):
        value=policy[key]
        if type(value) not in (int,float) or not 0<=value<=100:
            raise ValueError("Invalid relative threshold")
    return hashlib.sha256(json.dumps(policy,sort_keys=True,separators=(",",":"),
                                     allow_nan=False).encode("ascii")).hexdigest()


def evaluate_gate(records, policy, *, expected_policy_digest, evidence_verified,
                  required_checks_passed):
    """Return a review recommendation; never authorize release or mutation.

    The expected digest must come from an independently retained pre-run
    policy. Boolean observations require authenticated external evidence.
    """
    digest=policy_digest(policy)
    if expected_policy_digest!=digest:
        raise ValueError("Performance policy changed")
    if type(evidence_verified) is not bool or type(required_checks_passed) is not bool:
        raise ValueError("Explicit evidence and mandatory check observations required")
    result=analyze_benchmark(records)
    metrics=result["metrics"]
    reasons=[]
    if not result["hostEvidenceReady"] or result["matchedPairs"]<policy["minPairs"]:
        reasons.append("INSUFFICIENT_HOST_EVIDENCE")
    if not evidence_verified:
        reasons.append("INDEPENDENT_EVIDENCE_REQUIRED")
    if not required_checks_passed:
        reasons.append("MANDATORY_CHECKS_UNCONFIRMED")
    if reasons:
        return {"decision":"PARTIAL","reasons":reasons,"policyDigest":digest}
    if any(row["regressions"]!=0 for row in records):
        reasons.append("REGRESSION_OBSERVED")
    # Require every candidate to perform real work, not just a fast exit.
    pairs={}
    for row in records:
        pairs.setdefault(row["pair"],{})[row["group"]]=row
    if any(p["B"]["verifiedUnits"]<max(policy["minVerifiedUnits"],p["A"]["verifiedUnits"])
           for p in pairs.values()):
        reasons.append("VERIFIED_WORK_REDUCED")
    a,b=metrics["verifiedUnitsPerHour"]["medianA"],metrics["verifiedUnitsPerHour"]["medianB"]
    pa,pb=metrics["seconds"]["p95A"],metrics["seconds"]["p95B"]
    gain=b/a-1 if a else None
    slowdown=pb/pa-1 if pa else None
    if any(v is not None and not math.isfinite(v) for v in (gain,slowdown)):
        raise ValueError("Nonfinite relative performance statistic")
    if gain is None or gain<policy["minThroughputGain"]:
        reasons.append("THROUGHPUT_TARGET_UNMET")
    if slowdown is None or slowdown>policy["maxP95Slowdown"]:
        reasons.append("P95_TARGET_UNMET")
    return {"decision":"NO_GO" if reasons else "REVIEW_READY","reasons":reasons,
            "policyDigest":digest,"throughputGain":gain,"p95Slowdown":slowdown,
            "matchedPairs":result["matchedPairs"]}
