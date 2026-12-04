"""Classify local model observations without claiming live execution."""
from enum import Enum

from .android_bridge_protocol import (
    decode_message, matches_local_manifest, valid_request, valid_live_receipt,
)


class LocalBridgeEvidence(str, Enum):
    INVALID_MANIFEST = "INVALID_MANIFEST"
    INVALID_REQUEST = "INVALID_REQUEST"
    NO_LOCAL_RECEIPT = "NO_LOCAL_RECEIPT"
    INVALID_RECEIPT = "INVALID_RECEIPT"
    LOCAL_ERROR = "LOCAL_ERROR"
    LOCAL_CORRELATED = "LOCAL_CORRELATED"


def assess_local_observation(manifest_raw, request_raw, receipt_raw, now_ms):
    """Only assess local v1 fixtures; never dispatch or produce DONE/live evidence.

    Inputs are bounded raw messages. The result contains no raw payload, personal
    data or asserted transport identity. A correlated reply is not authenticity.
    """
    if not matches_local_manifest(manifest_raw):
        return LocalBridgeEvidence.INVALID_MANIFEST
    try:
        request = decode_message(request_raw)
    except ValueError:
        return LocalBridgeEvidence.INVALID_REQUEST
    if not valid_request(request, now_ms):
        return LocalBridgeEvidence.INVALID_REQUEST
    if receipt_raw is None:
        return LocalBridgeEvidence.NO_LOCAL_RECEIPT
    try:
        receipt = decode_message(receipt_raw)
    except ValueError:
        return LocalBridgeEvidence.INVALID_RECEIPT
    if not valid_live_receipt(receipt, request, now_ms):
        return LocalBridgeEvidence.INVALID_RECEIPT
    if receipt["result"]["kind"] == "error":
        return LocalBridgeEvidence.LOCAL_ERROR
    return LocalBridgeEvidence.LOCAL_CORRELATED
