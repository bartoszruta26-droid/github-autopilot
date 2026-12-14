"""Validate static Qwen metadata. No transport, model loading or execution."""
import json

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


def classify_profile(raw: bytes) -> str:
    """Return a static compatibility classification, never a live readiness claim."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        return "UNVERIFIED"
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError):
        return "UNVERIFIED"
    return _classify_profile(data)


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

def classify_capabilities(raw: bytes) -> str:
    """Check the complete static read-only capabilities object, not a live receipt."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        return "UNVERIFIED"
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError):
        return "UNVERIFIED"
    if type(data) is not dict or set(data) != {
        "transport", "remoteExecution", "handoffActions",
        "handoffRequiresUserConfirmation", "agentProfile"
    }:
        return "UNVERIFIED"
    if (data["transport"] != "LOCAL_ONLY"
            or data["remoteExecution"] is not False
            or data["handoffRequiresUserConfirmation"] is not True
            or data["handoffActions"] != ["SHOW_MESSAGE", "OPEN_APP"]
            or type(data["agentProfile"]) is not dict):
        return "UNVERIFIED"
    return _classify_profile(data["agentProfile"])
