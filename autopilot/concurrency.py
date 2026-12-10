"""Cooperative local locking and advisory remote concurrency decisions.

No host session IDs, network calls, global lock service or GitHub mutations are
provided here. Remote CAS must be implemented by the actual authorized tool.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from autopilot.bootstrap import validate_branch_name

try:
    import fcntl
except ImportError:
    fcntl = None


class ResourceBusy(RuntimeError):
    """A cooperating writer already holds the local resource."""


def validate_session_id(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 256
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("Invalid opaque session ID")


def session_state_key(repository, branch, session_id):
    """Stable namespace for an explicitly selected logical run, not a host ID."""
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Invalid repository")
    if any(part in (".", "..") for part in repository.split("/")):
        raise ValueError("Invalid repository")
    validate_branch_name(branch)
    if branch.startswith("refs/"):
        raise ValueError("Use a canonical short branch name")
    validate_session_id(session_id)
    payload = json.dumps([repository.lower(), branch, session_id], ensure_ascii=True,
                         separators=(",", ":")).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def session_branch(repository, base_branch, session_id):
    """Propose an isolated branch name; creation requires separate authority."""
    return "autopilot/session-" + session_state_key(repository, base_branch, session_id)


@contextmanager
def exclusive_file_lock(path):
    """Nonblocking POSIX advisory lock on a stable sibling file.

    Lock file is intentionally retained: unlinking it can split cooperating
    processes across different inodes. All writers must use this protocol.
    Unsupported hosts fail closed; this is not a distributed lock.
    """
    if fcntl is None or not hasattr(os, "O_NOFOLLOW"):
        raise RuntimeError("Safe local file locking unavailable")
    path = Path(path)
    if path.name.endswith(".lock"):
        raise ValueError("Reserved lock-file namespace")
    if path.is_symlink():
        raise ValueError("Cannot lock a symlink target")
    path = path.resolve()
    if path.name.endswith(".lock"):
        raise ValueError("Reserved lock-file namespace")
    lock = path.with_name(path.name + ".lock")
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        metadata = os.fstat(fd)
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1
                or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077):
            raise ValueError("Lock must be an owner-only regular file with one link")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ResourceBusy("Local resource already locked") from exc
        # Recheck the pathname after acquisition: an unlinked/replaced
        # sidecar would otherwise leave cooperating writers on different inodes.
        held = os.fstat(fd)
        named = lock.lstat()
        if (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino):
            raise ValueError("Lock pathname changed during acquisition")
        if (not stat.S_ISREG(held.st_mode) or held.st_nlink != 1
                or held.st_uid != os.geteuid() or held.st_mode & 0o077):
            raise ValueError("Lock metadata changed during acquisition")
        yield
    finally:
        os.close(fd)


def remote_write_decision(*, expected_head, observed_head, authorized,
                          atomic_guard, existing_effect):
    """Select a safe remote next step from independently observed facts."""
    for sha in (expected_head, observed_head):
        if sha is not None and (not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha)):
            raise ValueError("Invalid Git SHA")
    if expected_head is None:
        raise ValueError("Expected head is required")
    if type(authorized) is not bool or type(atomic_guard) is not bool:
        raise ValueError("Expected explicit capability observations")
    if existing_effect is not None and type(existing_effect) is not bool:
        raise ValueError("Expected observed effect or unknown")
    if not authorized:
        return "BLOCKED"
    if observed_head is None:
        return "OBSERVE_HEAD"
    if expected_head != observed_head:
        return "RECONCILE_HEAD"
    if existing_effect is True:
        return "VERIFY_EXISTING"
    if existing_effect is None:
        return "RECONCILE_EFFECT"
    if not atomic_guard:
        return "ISOLATE_OR_BLOCK"
    return "CAS_WRITE"
