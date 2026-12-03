"""Receive completed browser audio downloads from an authorized local inbox.

The browser/extension must explicitly confirm download completion. This module
does not operate a browser, log in, inspect cookies, or retrieve web audio.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time

from autopilot.audio_export import (
    DEFAULT_BITS, DEFAULT_RATE, DEFAULT_FORMATS, FORMATS, IMPORT_FORMATS, PCM, RATES, import_audio, _import_audio, _deadline, _remaining,
)

_MAX_BYTES = 256 * 1024 * 1024
_MAX_RECEIPT_BYTES = 8192
_PARTIAL_SUFFIXES = (".crdownload", ".part", ".tmp", ".download")


def _job_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", value):
        raise ValueError("Invalid job identity")
    return value


def _inbox(value):
    path = Path(value)
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Expected an authorized local inbox directory")
    return path.resolve()


def _filename(value):
    if (not isinstance(value, str) or not value or len(value) > 255
            or value.startswith(".") or "/" in value or "\\" in value
            or any(ord(c) < 32 or ord(c) == 127 for c in value)
            or Path(value).suffix.lower() not in IMPORT_FORMATS):
        raise ValueError("Expected an audio filename, not a path")
    return value


def _validate_receipt(receipt, job_id):
    if (not isinstance(receipt, dict) or set(receipt) !=
            {"jobId", "state", "file", "bytes", "sha256"}):
        raise ValueError("Invalid download receipt")
    if receipt["jobId"] != _job_id(job_id) or receipt["state"] != "complete":
        raise ValueError("Download job or completion state mismatch")
    _filename(receipt["file"])
    if type(receipt["bytes"]) is not int or not 1 <= receipt["bytes"] <= _MAX_BYTES:
        raise ValueError("Invalid download size")
    if not isinstance(receipt["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", receipt["sha256"]):
        raise ValueError("Invalid download hash")
    return receipt


def _open_regular(path):
    # Local Linux bridge: no symbolic-link traversal at the file itself.
    if path.is_symlink():
        raise ValueError("Symbolic link not allowed")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Expected regular file")
        return os.fdopen(fd, "rb")
    except Exception:
        os.close(fd)
        raise


def _source(root, name):
    path = root / _filename(name)
    if any((root / (name + suffix)).exists() or (root / (name + suffix)).is_symlink()
           for suffix in _PARTIAL_SUFFIXES):
        raise ValueError("Partial download exists")
    return path


def _snapshot(path, target=None, *, deadline=None):
    """Hash a bounded stable file; optionally copy the exact bytes."""
    if deadline is not None:
        _remaining(deadline)
    with _open_regular(path) as src:
        before = os.fstat(src.fileno())
        if not 1 <= before.st_size <= _MAX_BYTES:
            raise ValueError("Source size outside supported range")
        digest = hashlib.sha256()
        total = 0
        while chunk := src.read(1024 * 1024):
            if deadline is not None:
                _remaining(deadline)
            total += len(chunk)
            if total > _MAX_BYTES:
                raise ValueError("Source exceeds limit")
            digest.update(chunk)
            if target is not None:
                target.write(chunk)
        after = os.fstat(src.fileno())
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns) or total != before.st_size:
            raise ValueError("Download changed during verification")
        if deadline is not None:
            _remaining(deadline)
        return total, digest.hexdigest()


def record_completed_download(inbox, filename, *, job_id, expected_bytes=None,
                              expected_sha256=None):
    """Record an already observed completed download, not proof by itself.

    Call only after the browser reports a completed download. The caller must
    correlate the file to the exact requested response and unique job identity.
    """
    root = _inbox(inbox)
    job = _job_id(job_id)
    if expected_bytes is not None and (type(expected_bytes) is not int or
            not 1 <= expected_bytes <= _MAX_BYTES):
        raise ValueError("Invalid expected transfer size")
    if expected_sha256 is not None and (not isinstance(expected_sha256, str) or
            not re.fullmatch(r"[a-f0-9]{64}", expected_sha256)):
        raise ValueError("Invalid expected transfer hash")
    size, digest = _snapshot(_source(root, filename))
    if ((expected_bytes is not None and size != expected_bytes) or
            (expected_sha256 is not None and digest != expected_sha256)):
        raise ValueError("Transferred file differs from expected evidence")
    receipt = {"jobId": job, "state": "complete", "file": filename,
               "bytes": size, "sha256": digest}
    # Atomic publication of a complete JSON marker, never overwrite a job.
    with tempfile.TemporaryDirectory(prefix=".receipt-", dir=root) as tmp:
        stage = Path(tmp) / "ready.json"
        stage.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        stage.chmod(0o600)
        os.link(stage, root / (job + ".ready.json"))
    return receipt


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate receipt key")
        result[key] = value
    return result


def _read_receipt(marker, job):
    with _open_regular(marker) as stream:
        raw = stream.read(_MAX_RECEIPT_BYTES + 1)
    if len(raw) > _MAX_RECEIPT_BYTES:
        raise ValueError("Receipt exceeds limit")
    return _validate_receipt(json.loads(raw, object_pairs_hook=_unique_pairs), job)


def reconcile_completed_download(inbox, filename, *, job_id, budget_seconds=300):
    """Read an existing job marker and verify the corresponding source.

    This is a read-only recovery step after an uncertain marker write. It
    does not create receipts, launch a browser, or establish response origin.
    The executor must already have correlated job and filename to the response.
    """
    return _reconcile_completed_download(inbox, filename, job_id=job_id,
                                         deadline=_deadline(budget_seconds))


def _reconcile_completed_download(inbox, filename, *, job_id, deadline):
    _remaining(deadline)
    root = _inbox(inbox)
    job = _job_id(job_id)
    name = _filename(filename)
    info = _read_receipt(root / (job + ".ready.json"), job)
    _remaining(deadline)
    if info["file"] != name:
        raise ValueError("Receipt filename mismatch")
    size, digest = _snapshot(_source(root, name), deadline=deadline)
    if (size, digest) != (info["bytes"], info["sha256"]):
        raise ValueError("Download receipt does not match the source")
    return info


def wait_for_receipt(inbox, job_id, *, timeout=120):
    """Bounded wait for the exact job's completion marker (not a browser call)."""
    root = _inbox(inbox)
    job = _job_id(job_id)
    if type(timeout) is not int or not 1 <= timeout <= 900:
        raise ValueError("Expected 1–900 seconds")
    end = time.monotonic() + timeout
    marker = root / (job + ".ready.json")
    while True:
        if marker.exists() or marker.is_symlink():
            return _read_receipt(marker, job)
        remaining = end - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("No completed download receipt for this job")
        time.sleep(min(0.25, remaining))


def process_download(inbox, receipt, output_dir, stem, *, job_id, formats=DEFAULT_FORMATS,
                     bits=DEFAULT_BITS, rate=DEFAULT_RATE, budget_seconds=300, bwe=None):
    """Convert a verified immutable snapshot, keeping the original untouched."""
    return _process_download(inbox, receipt, output_dir, stem, job_id=job_id,
                             formats=formats, bits=bits, rate=rate,
                             deadline=_deadline(budget_seconds), bwe=bwe)


def _process_download(inbox, receipt, output_dir, stem, *, job_id, formats, bits, rate, deadline, bwe=None):
    _remaining(deadline)
    root = _inbox(inbox)
    info = _validate_receipt(receipt, job_id)
    path = _source(root, info["file"])
    with tempfile.TemporaryDirectory(prefix="autopilot-browser-audio-") as tmp:
        snapshot = Path(tmp) / info["file"]
        with snapshot.open("xb") as target:
            size, digest = _snapshot(path, target, deadline=deadline)
        if size != info["bytes"] or digest != info["sha256"]:
            raise ValueError("Download receipt does not match the source")
        # No origin inference: a browser download is imported_audio, not proof
        # of ChatGPT synthesis. Existing outputs are rejected by import_audio.
        return _import_audio(snapshot, output_dir, stem, formats=formats,
                             bits=bits, rate=rate, deadline=deadline, bwe=bwe)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser("record", help="Record a browser-confirmed completed download")
    receive = commands.add_parser("receive", help="Wait for a completion receipt and convert")
    verify = commands.add_parser("verify", help="Reconcile an existing receipt and source without writing")
    for p in (record, receive, verify):
        p.add_argument("--inbox", required=True, type=Path)
        p.add_argument("--job-id", required=True)
    record.add_argument("--file", required=True)
    record.add_argument("--expected-bytes", type=int)
    record.add_argument("--expected-sha256")
    verify.add_argument("--file", required=True)
    receive.add_argument("--output-dir", required=True, type=Path)
    receive.add_argument("--stem", required=True)
    receive.add_argument("--timeout", type=int, default=120)
    receive.add_argument("--budget-seconds", type=int, default=300,
                         help="Conversion budget after receipt is available")
    receive.add_argument("--formats", nargs="+", choices=FORMATS, default=list(DEFAULT_FORMATS))
    receive.add_argument("--bits", type=int, choices=sorted(PCM), default=DEFAULT_BITS)
    receive.add_argument("--rate", type=int, choices=RATES, default=DEFAULT_RATE)
    receive.add_argument("--bwe-model", type=Path)
    receive.add_argument("--bwe-model-sha256")
    receive.add_argument("--bwe-device", choices=("cpu", "cuda"))
    receive.add_argument("--bwe-authorized", action="store_true")
    args = parser.parse_args()
    if args.command == "record":
        result = record_completed_download(args.inbox, args.file, job_id=args.job_id,
                    expected_bytes=args.expected_bytes, expected_sha256=args.expected_sha256)
    elif args.command == "verify":
        result = reconcile_completed_download(args.inbox, args.file, job_id=args.job_id)
    else:
        bwe = None
        if any((args.bwe_model, args.bwe_model_sha256, args.bwe_device, args.bwe_authorized)):
            if not (args.bwe_model and args.bwe_model_sha256 and args.bwe_authorized):
                parser.error("BWE requires local model, SHA-256 and explicit authorization")
            bwe = {"model": args.bwe_model, "model_sha256": args.bwe_model_sha256,
                   "device": args.bwe_device or "cpu", "authorized": True}
            from autopilot.audio_bwe_pipeline import validate_spec
            validate_spec(bwe)
        receipt = wait_for_receipt(args.inbox, args.job_id, timeout=args.timeout)
        result = process_download(args.inbox, receipt, args.output_dir, args.stem,
                                  job_id=args.job_id, formats=args.formats, bits=args.bits, rate=args.rate,
                                  budget_seconds=args.budget_seconds, bwe=bwe)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
