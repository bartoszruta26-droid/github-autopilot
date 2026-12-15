"""Build a reversible, private, diagnostic overlay; never publish it.

Isolates primary SKILL.md size from manifest metadata and skill inventory.
The full original is copied byte-for-byte to a supporting document in the
same directory, so its relative paths retain their original meaning.
A successful ZIP build is not evidence that the ChatGPT skill loader works.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

PRIMARY = "skills/github-batch-operator/SKILL.md"
ARCHIVE = "skills/github-batch-operator/operator-full-contract.md"
MANIFESTS = ("plugin.json", ".codex-plugin/plugin.json")
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([1-9][0-9]*(?:\.(?:0|[1-9][0-9]*))*))?\Z")

def version_key(value):
    m = VERSION.fullmatch(value) if isinstance(value, str) else None
    if not m:
        raise ValueError("Unsupported version")
    return (*map(int, m.groups()[:3]), m[4] is None,
            tuple(map(int, m[4].split("."))) if m[4] else ())

def read_regular(root, relative):
    path = root
    for part in relative.split("/"):
        path = path / part
        if path.is_symlink():
            raise ValueError("Symlink in source: " + relative)
    if not path.is_file():
        raise ValueError("Missing source: " + relative)
    return path.read_bytes()

def make_overlay(root, version):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected plugin source directory")
    source = read_regular(root, PRIMARY)
    text = source.decode("utf-8")
    header = re.match(r"\A---\r?\nname: github-batch-operator\r?\ndescription: [^\r\n]+\r?\n---\r?\n", text)
    if not header:
        raise ValueError("Unexpected primary skill frontmatter")
    archive = root / ARCHIVE
    if archive.exists() or archive.is_symlink():
        raise ValueError("Diagnostic archive already exists; start from baseline")
    manifests = [json.loads(read_regular(root, p)) for p in MANIFESTS]
    portable, compat = manifests
    if (portable.get("name") != "github-autopilot" or
            compat.get("name") != portable["name"] or
            portable.get("version") != compat.get("version") or
            portable["extensions"]["com.openai"]["interface"] != compat["interface"]):
        raise ValueError("Manifest identity or interface mismatch")
    if version_key(version) <= version_key(portable["version"]):
        raise ValueError("Diagnostic version must be newer")
    for manifest in manifests:
        manifest["version"] = version
    # Keep the header unchanged. The original source is mandatory before
    # execution; failure to load either document must not grant authority.
    entry = (header.group(0) + "\n# AutoPilot diagnostic entry point\n\n"
             "DIAGNOSTIC-ENTRYPOINT-V1: read operator-full-contract.md from "
             "this same skill and release before any execution. This document "
             "contains the complete original instructions; its relative paths "
             "remain relative to the skill directory. Read only the additional "
             "references required by the task.\n\n"
             "Verify actual authorization, scope, tool availability and required "
             "evidence independently. Preserve the existing queue, checkpoints, "
             "deadline and all canonical acceptance gates. Do not retry unknown "
             "writes or claim execution from discovery alone. If the full "
             "contract cannot be read, report SKILL_READ_FAILED and stop any "
             "dependent actions. No new permissions or background execution.\n").encode("utf-8")
    if len(entry) >= len(source):
        raise ValueError("Diagnostic entry point is not smaller")
    overlay = {p: (json.dumps(m, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
               for p, m in zip(MANIFESTS, manifests)}
    overlay.update({PRIMARY: entry, ARCHIVE: source})
    return overlay

def build(root, output, version):
    root, output = Path(root), Path(output)
    if output.resolve().is_relative_to(root.resolve()):
        raise ValueError("Output must be outside source")
    overlay = make_overlay(root, version)
    # Exclusive creation; no silent overwrite of existing evidence.
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for path, data in sorted(overlay.items()):
            z.writestr(path, data)
    with zipfile.ZipFile(output) as z:
        if sorted(z.namelist()) != sorted(overlay) or any(
                z.read(path) != data for path, data in overlay.items()):
            raise ValueError("ZIP readback differs")
    return {"version": version, "observation": "PACKAGE_ONLY",
            "source_bytes": len(overlay[ARCHIVE]),
            "entry_bytes": len(overlay[PRIMARY]),
            "original_sha256": hashlib.sha256(overlay[ARCHIVE]).hexdigest(),
            "overlay_files": sorted(overlay)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.source, args.output, args.version), sort_keys=True))

if __name__ == "__main__":
    main()
