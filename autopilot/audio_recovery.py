"""Read-only reconciliation of a previously verified imported-audio batch.

A matching manifest and hashes prove consistency with saved bytes, not the
origin of a voice or authenticity of an untrusted manifest. Use an authorized
dedicated output directory and a trusted prior conversion receipt.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
from autopilot.audio_export import audio_profile, DEFAULT_BITS, DEFAULT_RATE, DEFAULT_FORMATS, FORMATS, _deadline, _remaining
from autopilot.browser_audio import _open_regular, _unique_pairs

_MAX_MANIFEST = 65536
_MAX_OUTPUT = 4 * 1024**3


def _digest(path, expected_size, *, deadline):
    _remaining(deadline)
    with _open_regular(path) as stream:
        before = os.fstat(stream.fileno())
        if before.st_size != expected_size:
            raise ValueError("Output size mismatch")
        digest = hashlib.sha256()
        total = 0
        while chunk := stream.read(1024 * 1024):
            _remaining(deadline)
            total += len(chunk)
            if total > expected_size:
                raise ValueError("Output grew during verification")
            digest.update(chunk)
        after = os.fstat(stream.fileno())
        if (total != expected_size or
                (before.st_size, before.st_mtime_ns, before.st_ctime_ns) !=
                (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
            raise ValueError("Output changed during verification")
        _remaining(deadline)
        return digest.hexdigest()


def verify_imported_export(output_dir, stem, *, source_sha256, formats=DEFAULT_FORMATS,
                           bits=DEFAULT_BITS, rate=DEFAULT_RATE, budget_seconds=300, expected_bwe=None):
    """Check all requested files, source identity and profile; never write."""
    return _verify_imported_export(output_dir, stem, source_sha256=source_sha256,
                                   formats=formats, bits=bits, rate=rate,
                                   deadline=_deadline(budget_seconds), expected_bwe=expected_bwe)


def _matches_bwe_source(receipt, source):
    prepared = receipt.get("sourcePreparation")
    model_input = receipt["input"]
    if "sourcePreparation" not in receipt:
        return model_input.get("sha256") == source["sha256"]
    return (receipt.get("contract") == "hifiganbwe-wavenet-48000-v1"
            and isinstance(prepared, dict)
            and set(prepared) == {"method", "originalSha256", "decodedSha256", "sampleRate"}
            and prepared["method"] == "decode-native-mono-pcm16-v1"
            and prepared["originalSha256"] == source["sha256"]
            and isinstance(prepared["decodedSha256"], str)
            and re.fullmatch(r"[a-f0-9]{64}", prepared["decodedSha256"]) is not None
            and prepared["decodedSha256"] == model_input.get("sha256")
            and type(prepared["sampleRate"]) is int
            and prepared["sampleRate"] == model_input.get("sampleRate") == source.get("sampleRate"))


def _verify_imported_export(output_dir, stem, *, source_sha256, formats, bits, rate, deadline, expected_bwe=None):
    _remaining(deadline)
    if not isinstance(stem, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", stem):
        raise ValueError("Invalid output stem")
    if not isinstance(source_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", source_sha256):
        raise ValueError("Invalid source hash")
    if (not isinstance(formats, (list, tuple)) or not formats or
            any(not isinstance(f, str) or f not in FORMATS for f in formats) or
            len(set(formats)) != len(formats)):
        raise ValueError("Invalid formats")
    profiles = {f: audio_profile(f, bits=bits, rate=rate) for f in formats}
    root = Path(output_dir)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected output directory")
    with _open_regular(root / (stem + ".json")) as stream:
        raw = stream.read(_MAX_MANIFEST + 1)
    _remaining(deadline)
    if len(raw) > _MAX_MANIFEST:
        raise ValueError("Manifest exceeds limit")
    data = json.loads(raw, object_pairs_hook=_unique_pairs)
    if not isinstance(data, dict) or data.get("provider") != "imported_audio":
        raise ValueError("Unexpected manifest provider")
    source = data.get("source")
    requested = data.get("requested")
    if (not isinstance(source, dict) or source.get("sha256") != source_sha256 or
            not isinstance(requested, dict) or type(requested.get("bitDepth")) is not int or
            type(requested.get("sampleRate")) is not int or
            requested != {"bitDepth": bits, "sampleRate": rate} or
            data.get("resampler") != "soxr-vhq" or data.get("precision") != 28):
        raise ValueError("Manifest source or profile mismatch")
    # Trust is supplied by a previously verified checkpoint, never by the manifest alone.
    if expected_bwe is None:
        if "bwe" in data:
            raise ValueError("Explicit trusted BWE receipt required")
    elif (not isinstance(expected_bwe, dict) or data.get("bwe") != expected_bwe
            or expected_bwe.get("qualityVerified") is not False
            or expected_bwe.get("technicalChecksPassed") is not True
            or not isinstance(expected_bwe.get("input"), dict)
            or not _matches_bwe_source(expected_bwe, source)):
        raise ValueError("BWE receipt mismatch")
    rows = data.get("files")
    if not isinstance(rows, list) or len(rows) != len(profiles):
        raise ValueError("Unexpected output file count")
    seen = set()
    for row in rows:
        _remaining(deadline)
        if not isinstance(row, dict):
            raise ValueError("Invalid output metadata")
        fmt = row.get("format")
        if not isinstance(fmt, str) or fmt not in profiles or fmt in seen:
            raise ValueError("Unexpected or duplicate output format")
        seen.add(fmt)
        name = stem + "." + fmt
        profile = profiles[fmt]
        duration, channels, size = (row.get(k) for k in ("durationSeconds", "channels", "bytes"))
        digest = row.get("sha256")
        depth = row.get("bitDepth")
        if (row.get("file") != name or row.get("codec") != profile["codec"] or
                type(row.get("sampleRate")) is not int or row["sampleRate"] != profile["sampleRate"] or
                (depth is not None and type(depth) is not int) or depth != profile["bitDepth"] or
                type(duration) not in (int, float) or not 0 < duration <= 10**9 or
                not math.isfinite(duration) or type(channels) is not int or not 1 <= channels <= 64 or
                type(size) is not int or not 1 <= size <= _MAX_OUTPUT or
                not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
            raise ValueError("Output metadata mismatch")
        if fmt == "mp3" and (type(row.get("bitRate")) is not int
                             or row["bitRate"] != profile["bitRate"]):
            raise ValueError("MP3 manifest does not prove current 320 kb/s profile")
        if _digest(root / name, size, deadline=deadline) != digest:
            raise ValueError("Output hash mismatch")
    _remaining(deadline)
    return data
