"""Build the exact private plugin source as a reproducible ZIP; never publishes."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]

def prepare_private(source, output):
    source = Path(source).resolve()
    output = Path(output).resolve()
    if not source.is_dir() or output.is_relative_to(source):
        raise ValueError("Invalid source or output within source")
    files = {}
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise ValueError("Unexpected symlink")
        if not path.is_file():
            continue
        rel = path.relative_to(source).as_posix()
        if rel not in ("plugin.json", ".codex-plugin/plugin.json") and not rel.startswith(("skills/", "assets/")):
            raise ValueError("Unexpected packaged file: " + rel)
        if any(part.startswith(".") for part in rel.split("/") if part != ".codex-plugin"):
            raise ValueError("Unexpected hidden file: " + rel)
        files[rel] = path.read_bytes()
    try:
        manifest = json.loads(files["plugin.json"])
        compat = json.loads(files[".codex-plugin/plugin.json"])
        if (manifest["name"] != compat["name"] or manifest["version"] != compat["version"]
                or manifest["extensions"]["com.openai"]["interface"] != compat["interface"]):
            raise ValueError("Manifest mismatch")
    except (KeyError, TypeError) as exc:
        raise ValueError("Missing or invalid manifests") from exc
    if not any(path.startswith("skills/") and path.endswith("/SKILL.md") for path in files):
        raise ValueError("No skill in package")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w") as archive:
        for path, data in sorted(files.items()):
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(output) as archive:
        if (archive.testzip() is not None or len(archive.namelist()) != len(files)
                or set(archive.namelist()) != set(files)
                or any(archive.read(path) != data for path, data in files.items())):
            raise ValueError("Archive verification failed")
    return {"status": "PACKAGE_VERIFIED", "version": manifest["version"],
            "files": len(files), "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "fileSha256": {path: hashlib.sha256(data).hexdigest() for path,data in sorted(files.items())}}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(ROOT / "chatgpt-plugin"))
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare_private(args.source, args.output), indent=2))
