"""Validate static Qwen metadata. No transport, model loading or execution."""
import json
import math

DEFAULT_MODEL_ID = ("Qwen2.5-Coder-0.5B-Instruct-GGUF/"
                    "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf")
MAX_BYTES = 4096


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _reject_nonfinite(_value: str):
    raise ValueError("nonfinite JSON value")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("nonfinite JSON value")
    return number


def _decode_metadata(raw: bytes) -> tuple[object, str | None]:
    """One strict decoding boundary for both static metadata entry points."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        return None, "INPUT_LIMIT"
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                          parse_constant=_reject_nonfinite, parse_float=_finite_float)
        # Escaped lone surrogates can survive JSON decoding despite valid input bytes.
        pending = [data]
        while pending:
            value = pending.pop()
            if isinstance(value, str):
                value.encode("utf-8", errors="strict")
            elif isinstance(value, dict):
                pending.extend(value.keys())
                pending.extend(value.values())
            elif isinstance(value, list):
                pending.extend(value)
        return data, None
    except (ValueError, RecursionError):
        return None, "INVALID_JSON"


def diagnose_profile(raw: bytes) -> tuple[str, str]:
    """Return a static profile classification and a fixed diagnostic reason."""
    data, error = _decode_metadata(raw)
    if error is not None:
        return "UNVERIFIED", error
    classification = _classify_profile(data)
    return classification, ("STATIC_ONLY" if classification == "STATIC_SKELETON_COMPATIBLE"
                            else "PROFILE_MISMATCH")


def classify_profile(raw: bytes) -> str:
    """Return a static compatibility classification, never a live readiness claim."""
    return diagnose_profile(raw)[0]


def _classify_profile(data: object) -> str:
    if type(data) is not dict or set(data) != {
        "defaultModelId", "status", "inferenceAvailable", "autonomousExecutionAvailable"
    }:
        return "UNVERIFIED"
    if (data["defaultModelId"] == DEFAULT_MODEL_ID
            and data["status"] == "SKELETON_ONLY"
            and data["inferenceAvailable"] is False
            and data["autonomousExecutionAvailable"] is False):
        return "STATIC_SKELETON_COMPATIBLE"
    return "UNVERIFIED"

def diagnose_capabilities(raw: bytes) -> tuple[str, str]:
    """Static validation with a fixed, content-free reason suitable for diagnostics."""
    data, error = _decode_metadata(raw)
    if error is not None:
        return "UNVERIFIED", error
    if type(data) is not dict or set(data) != {
        "transport", "remoteExecution", "handoffActions",
        "handoffRequiresUserConfirmation", "agentProfile"
    }:
        return "UNVERIFIED", "INVALID_SHAPE"
    if (data["transport"] != "LOCAL_ONLY"
            or data["remoteExecution"] is not False
            or data["handoffRequiresUserConfirmation"] is not True
            or data["handoffActions"] != ["SHOW_MESSAGE", "OPEN_APP"]):
        return "UNVERIFIED", "CAPABILITY_MISMATCH"
    classification = _classify_profile(data["agentProfile"])
    return classification, ("STATIC_ONLY" if classification == "STATIC_SKELETON_COMPATIBLE"
                            else "PROFILE_MISMATCH")


def classify_capabilities(raw: bytes) -> str:
    """Check static metadata, never a live connection or execution receipt."""
    return diagnose_capabilities(raw)[0]
