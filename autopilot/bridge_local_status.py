"""Classify synthetic aggregate local status; not a wire message or device discovery."""
from enum import Enum


class LocalStatusEvidence(str, Enum):
    UNVERIFIED = "UNVERIFIED"
    LOCAL_OPEN = "LOCAL_OPEN"
    LOCAL_CLOSED = "LOCAL_CLOSED"


_FIELDS = frozenset(("profile", "transport", "phase", "activeConfirmations", "occupiedSlots", "inactiveSlots"))


def assess_local_status(value):
    """Check a local fixture's exact vocabulary and counts, never grant permission."""
    if type(value) is not dict or set(value) != _FIELDS:
        return LocalStatusEvidence.UNVERIFIED
    if any(type(value[key]) is not str for key in ("profile", "transport", "phase")):
        return LocalStatusEvidence.UNVERIFIED
    if value["profile"] != "LOCAL_MODEL" or value["transport"] != "NONE":
        return LocalStatusEvidence.UNVERIFIED
    active, occupied, inactive = (value[key] for key in ("activeConfirmations", "occupiedSlots", "inactiveSlots"))
    if any(type(count) is not int for count in (active, occupied, inactive)):
        return LocalStatusEvidence.UNVERIFIED
    if not (0 <= active <= occupied <= 256 and inactive == occupied - active):
        return LocalStatusEvidence.UNVERIFIED
    if value["phase"] == "OPEN":
        return LocalStatusEvidence.LOCAL_OPEN
    if value["phase"] == "CLOSED" and occupied == 0:
        return LocalStatusEvidence.LOCAL_CLOSED
    return LocalStatusEvidence.UNVERIFIED
