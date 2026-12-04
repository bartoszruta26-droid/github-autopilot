"""Local synthetic reservation observations, not receipts or authorization."""
from enum import Enum

from .bridge_replay_key import local_replay_digest


class LocalReservationEvidence(str, Enum):
    UNVERIFIED = "UNVERIFIED"
    LOCAL_RESERVED = "LOCAL_RESERVED"
    LOCAL_ALREADY_SEEN = "LOCAL_ALREADY_SEEN"
    LOCAL_FULL = "LOCAL_FULL"
    LOCAL_REJECTED = "LOCAL_REJECTED"
    LOCAL_UNAVAILABLE = "LOCAL_UNAVAILABLE"


_STATUS = {
    "RESERVED": LocalReservationEvidence.LOCAL_RESERVED,
    "ALREADY_SEEN": LocalReservationEvidence.LOCAL_ALREADY_SEEN,
    "FULL": LocalReservationEvidence.LOCAL_FULL,
    "INVALID_KEY": LocalReservationEvidence.LOCAL_REJECTED,
    "UNAVAILABLE": LocalReservationEvidence.LOCAL_UNAVAILABLE,
}


def assess_local_reservation(principal_id, session_id, operation_key, observed_digest, status):
    """Classify a scoped local fixture only; never authorize, dispatch or recommend retry.

    A matching digest does not authenticate the observation. In particular a reserved
    or already-seen key provides no evidence that the underlying operation ran.
    """
    expected = local_replay_digest(principal_id, session_id, operation_key)
    if expected is None or type(observed_digest) is not str or observed_digest != expected:
        return LocalReservationEvidence.UNVERIFIED
    if type(status) is not str:
        return LocalReservationEvidence.UNVERIFIED
    return _STATUS.get(status, LocalReservationEvidence.UNVERIFIED)
