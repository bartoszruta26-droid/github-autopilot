"""Deterministic metadata-only fixtures for local context-selection tests.

Every generated blob identifier is synthetic, never verified Git provenance.
Do not use these fixtures as authority to read a source or claim host speedup.
"""
from hashlib import sha256
from autopilot.bootstrap import immutable_read_key


def synthetic_context_fixture(repository, head, *, count=256, required_count=4,
                              seed=0, prefix="synthetic/context"):
    repo, _, _ = immutable_read_key(repository, head, "README.md")
    if (type(count) is not int or not 0 <= count <= 4096 or
            type(required_count) is not int or not 0 <= required_count <= count or
            type(seed) is not int or not 0 <= seed <= 2**32 - 1):
        raise ValueError("Invalid bounded synthetic fixture parameters")
    if not isinstance(prefix, str):
        raise ValueError("Invalid fixture path prefix")
    immutable_read_key(repo, head, prefix + "/fixture_00000.py")
    entries = []
    for index in range(count):
        path = f"{prefix}/fixture_{index:05d}.py"
        blob = sha256(f"{repo}\0{head}\0{seed}\0{index}".encode("utf-8")).hexdigest()[:40]
        entries.append({
            "path": path, "head": head, "blobSha": blob,
            "size": 1 + ((index * 131 + seed * 17) % 4096),
            "priority": (index * 17 + seed) % 101,
            "required": index < required_count,
            "type": "blob", "mode": "100644",
        })
    return {
        "observation": "SYNTHETIC", "repository": repo, "head": head,
        "seed": seed, "entries": tuple(entries), "requiredCount": required_count,
        "verifiedGitBlobs": False, "hostSpeedup": None,
    }
