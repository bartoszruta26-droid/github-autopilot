"""Build a separate, explicitly incomplete public candidate. Never submits."""
import argparse
import json
import os
import tempfile
from pathlib import Path
import struct
import zipfile

if __package__:
    from .prepare_private import _manifest, _manifest_pair, _source_inventory
else:
    from prepare_private import _manifest, _manifest_pair, _source_inventory

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "chatgpt-plugin"
LISTING = ROOT / "publication" / "listing-draft.json"


def prepare_public(output, logo_png=None):
    output = Path(output)
    if output.is_symlink():
        raise ValueError("Unexpected output symlink")
    output = output.resolve()
    if output.is_relative_to(PLUGIN.resolve()):
        raise ValueError("Keep public archive outside private source")
    contents = _source_inventory(PLUGIN)
    public, compat = _manifest_pair(contents)
    if LISTING.is_symlink() or not LISTING.is_file():
        raise ValueError("Invalid public listing source")
    draft = _manifest(LISTING.read_bytes())
    if (not isinstance(draft, dict) or any(not isinstance(draft.get(key), dict)
            for key in ("interface", "review", "publication"))):
        raise ValueError("Invalid public listing sections")
    notes = draft["publication"].get("release_notes")
    if not isinstance(notes, str) or not notes.startswith(public["version"] + " "):
        raise ValueError("Public listing version mismatch")
    ext = public["extensions"]["com.openai"]
    if public.get("apps") is not None or ext.get("apps") is not None or compat.get("apps") is not None:
        raise ValueError("Private app bindings cannot enter public upload")
    if (PLUGIN / ".app.json").exists():
        raise ValueError("Private .app.json cannot enter public upload")
    for name in (".mcp.json", "mcp.json"):
        if (PLUGIN / name).exists():
            raise ValueError("MCP configuration needs independent public review")
    ext["interface"].update(draft["interface"])
    ext["review"] = draft["review"]
    ext["publication"] = draft["publication"]
    interface = ext["interface"]
    if len(interface["displayName"]) > 30 or len(interface["shortDescription"]) > 30:
        raise ValueError("Listing title or subtitle too long")
    if len(interface["longDescription"]) > 4000:
        raise ValueError("Listing description too long")
    prompts = interface["defaultPrompt"]
    if not 1 <= len(prompts) <= 3 or len(set(prompts)) != len(prompts) or any(
            not p.strip() or len(p) > 128 or "\n" in p or "@" in p for p in prompts):
        raise ValueError("Invalid public start prompts")
    logo_bytes = None
    if logo_png is not None:
        logo_bytes = Path(logo_png).read_bytes()
        if (len(logo_bytes) > 5 * 1024 * 1024 or len(logo_bytes) < 33 or
                logo_bytes[:8] != b"\x89PNG\r\n\x1a\n" or logo_bytes[12:16] != b"IHDR"):
            raise ValueError("Expected PNG icon")
        width, height = struct.unpack(">II", logo_bytes[16:24])
        if width != height or width < 256:
            raise ValueError("Expected square PNG of at least 256 pixels")
        interface.update(logo="./assets/public-logo.png", composerIcon="./assets/public-logo.png")
    compat["interface"] = interface
    for path, data in (("plugin.json", public), (".codex-plugin/plugin.json", compat)):
        contents[path] = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if logo_bytes is not None:
        contents["assets/public-logo.png"] = logo_bytes
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".zip", delete=False) as handle:
            temporary = Path(handle.name)
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path, data in sorted(contents.items()):
                archive.writestr(path, data)
        with zipfile.ZipFile(temporary) as archive:
            if (archive.testzip() is not None or len(archive.namelist()) != len(contents)
                    or set(archive.namelist()) != set(contents)
                    or any(archive.read(path) != data for path, data in contents.items())):
                raise ValueError("Archive verification failed")
        os.replace(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {"status": "DRAFT_NOT_SUBMISSION_READY", "files": len(contents),
            "version": public["version"], "png_supplied": logo_bytes is not None,
            "missing": ["verified publisher", "four verified URLs", "countries and commerce",
                        "host integration evidence", "portal validation and attestations"] +
                       ([] if logo_bytes is not None else ["verified PNG logo"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--logo-png")
    args = parser.parse_args()
    print(json.dumps(prepare_public(args.output, args.logo_png), indent=2))
