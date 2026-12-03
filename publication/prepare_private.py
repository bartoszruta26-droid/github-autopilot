"""Build the exact private plugin source as a reproducible ZIP; never publishes."""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate manifest key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("Non-finite manifest value")


def _finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("Non-finite manifest number")
    return parsed


def _manifest(data):
    return json.loads(data, object_pairs_hook=_unique_pairs,
                      parse_constant=_reject_constant, parse_float=_finite_float)


def _source_inventory(source):
    """Read an allowlisted regular-file inventory in a trusted source tree."""
    source = Path(source)
    if source.is_symlink() or not source.is_dir():
        raise ValueError("Invalid plugin source directory")
    files = {}
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise ValueError("Unexpected symlink")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("Unexpected nonregular source entry")
        rel = path.relative_to(source).as_posix()
        if rel not in ("plugin.json", ".codex-plugin/plugin.json") and not rel.startswith(("skills/", "assets/")):
            raise ValueError("Unexpected packaged file: " + rel)
        if rel != ".codex-plugin/plugin.json" and any(part.startswith(".") for part in rel.split("/")):
            raise ValueError("Unexpected hidden file: " + rel)
        files[rel] = path.read_bytes()
    if not any(path.startswith("skills/") and path.endswith("/SKILL.md") for path in files):
        raise ValueError("No skill in package")
    return files


def _manifest_pair(files):
    """Validate the common identity and interface before any overlay."""
    try:
        manifest = _manifest(files["plugin.json"])
        compat = _manifest(files[".codex-plugin/plugin.json"])
        name, version = manifest["name"], manifest["version"]
        interface = manifest["extensions"]["com.openai"]["interface"]
        if (not isinstance(name, str) or not name.strip()
                or not isinstance(version, str) or not re.fullmatch(
                    r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)", version)
                or not isinstance(interface, dict) or not isinstance(compat["interface"], dict)
                or name != compat["name"] or version != compat["version"]
                or interface != compat["interface"]):
            raise ValueError("Invalid or mismatched manifest identity")
    except (KeyError, TypeError) as exc:
        raise ValueError("Missing or invalid manifests") from exc
    return manifest, compat


def prepare_private(source, output):
    source = Path(source)
    output = Path(output)
    if output.is_symlink():
        raise ValueError("Unexpected output symlink")
    output = output.resolve()
    if output.is_relative_to(source.resolve()):
        raise ValueError("Invalid source or output within source")
    files = _source_inventory(source)
    manifest, compat = _manifest_pair(files)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".zip", delete=False) as handle:
            temporary = Path(handle.name)
        with zipfile.ZipFile(temporary, "w") as archive:
            for path, data in sorted(files.items()):
                info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(temporary) as archive:
            if (archive.testzip() is not None or len(archive.namelist()) != len(files)
                    or set(archive.namelist()) != set(files)
                    or any(archive.read(path) != data for path, data in files.items())):
                raise ValueError("Archive verification failed")
        digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
        os.replace(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {"status": "PACKAGE_VERIFIED", "version": manifest["version"],
            "files": len(files), "sha256": digest,
            "fileSha256": {path: hashlib.sha256(data).hexdigest() for path,data in sorted(files.items())}}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(ROOT / "chatgpt-plugin"))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare_private(args.source, args.output), indent=2))
