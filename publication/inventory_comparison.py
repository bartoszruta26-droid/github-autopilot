"""Compare two already observed file-digest inventories, without I/O.

This is advisory evidence only. A matching inventory does not authenticate
the release, the source commit or the authority to publish.
"""
import hashlib
import json
import re

_SHA256 = re.compile(r"[0-9a-f]{64}")
MAX_FILES = 4096
MAX_PATH_LENGTH = 1024


def _validate(inventory):
    if type(inventory) is not dict or not inventory or len(inventory) > MAX_FILES:
        raise ValueError("Expected bounded nonempty file inventory")
    for path, digest in inventory.items():
        if (type(path) is not str or not path or len(path) > MAX_PATH_LENGTH
                or any(ord(ch) < 32 or ord(ch) == 127
                       or 0xD800 <= ord(ch) <= 0xDFFF for ch in path)
                or "\\" in path
                or any(part in ("", ".", "..") for part in path.split("/"))):
            raise ValueError("Expected relative inventory path")
        if type(digest) is not str or not _SHA256.fullmatch(digest):
            raise ValueError("Expected lowercase SHA-256")


def _fingerprint(inventory):
    # Stable identity of the supplied mapping, not a signature or source attestation.
    encoded = json.dumps(inventory, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":")).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def compare_inventories(expected, observed):
    """Classify exact supplied path/digest pairs; neither side is authenticated."""
    _validate(expected)
    _validate(observed)
    shared = expected.keys() & observed.keys()
    matching = sorted(path for path in shared if expected[path] == observed[path])
    changed = sorted(shared - set(matching))
    missing = sorted(expected.keys() - observed.keys())
    added = sorted(observed.keys() - expected.keys())
    return {
        "scope": "SUPPLIED_INVENTORIES_ONLY",
        "identical": not (changed or missing or added),
        "fingerprintFormat": "SORTED_ASCII_JSON_V1",
        "expectedFingerprint": _fingerprint(expected),
        "observedFingerprint": _fingerprint(observed),
        "matching": matching,
        "changed": changed,
        "missing": missing,
        "added": added,
    }
