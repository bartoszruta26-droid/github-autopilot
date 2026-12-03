"""Build a separate, explicitly incomplete public candidate. Never submits."""
import argparse
import json
import os
import tempfile
from pathlib import Path
import struct
import zipfile
import zlib

if __package__:
    from .prepare_private import _manifest, _manifest_pair, _source_inventory, _validate_portable_inventory
else:
    from prepare_private import _manifest, _manifest_pair, _source_inventory, _validate_portable_inventory

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "chatgpt-plugin"
LISTING = ROOT / "publication" / "listing-draft.json"


def _validate_listing_fields(interface, review):
    for key, limit in (("displayName", 30), ("shortDescription", 30), ("longDescription", 4000)):
        value = interface.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError("Invalid public listing field: " + key)
    prompts = interface.get("defaultPrompt")
    if (not isinstance(prompts, list) or not 1 <= len(prompts) <= 3
            or any(not isinstance(p, str) or not p.strip() or len(p) > 128
                   or "@" in p or any(ord(ch) < 32 or ord(ch) == 127 for ch in p)
                   for p in prompts) or len(set(prompts)) != len(prompts)):
        raise ValueError("Invalid public start prompts")
    prompts = review.get("prompts")
    if (not isinstance(prompts, list) or not prompts
            or any(not isinstance(p, str) or not p.strip() for p in prompts)):
        raise ValueError("Invalid public review prompts")


MAX_PNG_BYTES = 5 * 1024 * 1024
MAX_PNG_SCANLINES = 64 * 1024 * 1024


def _read_png(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid PNG source")
    with path.open("rb") as handle:
        data = handle.read(MAX_PNG_BYTES + 1)
    if len(data) > MAX_PNG_BYTES:
        raise ValueError("PNG exceeds input size limit")
    return data


def _validate_png_scanlines(compressed, width, height, depth, colour, interlace):
    """Bound decompression and validate exact filtered scanline layout."""
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
    passes = (((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
               (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
              if interlace else ((0, 0, 1, 1),))
    layout = []
    for x, y, dx, dy in passes:
        cols = max(0, (width - x + dx - 1) // dx)
        rows = max(0, (height - y + dy - 1) // dy)
        if cols and rows:
            layout.append((1 + (cols * channels * depth + 7) // 8, rows))
    expected = sum(stride * rows for stride, rows in layout)
    if expected > MAX_PNG_SCANLINES:
        raise ValueError("PNG exceeds decoded scanline budget")
    try:
        stream = zlib.decompressobj()
        raw = stream.decompress(compressed, expected + 1)
    except zlib.error as exc:
        raise ValueError("Invalid PNG compressed data") from exc
    if (len(raw) != expected or not stream.eof or stream.unused_data
            or stream.unconsumed_tail):
        raise ValueError("PNG scanline length or zlib framing mismatch")
    offset = 0
    for stride, rows in layout:
        end = offset + stride * rows
        if any(value > 4 for value in raw[offset:end:stride]):
            raise ValueError("Invalid PNG scanline filter")
        offset = end


def _validate_png_structure(data):
    """Check PNG framing, CRCs and bounded scanlines; not portal approval."""
    if len(data) > MAX_PNG_BYTES or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Expected PNG icon")
    offset = 8
    header_seen = False
    data_seen = False
    data_closed = False
    idat = bytearray()
    palette_seen = False
    colour = None
    depth = None
    valid_depths = {0: {1, 2, 4, 8, 16}, 2: {8, 16}, 3: {1, 2, 4, 8},
                    4: {8, 16}, 6: {8, 16}}
    while offset < len(data):
        if len(data) - offset < 12:
            raise ValueError("Truncated PNG chunk")
        length, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + 12 + length
        if end > len(data) or length > 0x7fffffff:
            raise ValueError("Truncated PNG chunk data")
        payload = data[offset + 8:end - 4]
        expected = struct.unpack_from(">I", data, end - 4)[0]
        if zlib.crc32(kind + payload) != expected:
            raise ValueError("PNG chunk CRC mismatch")
        if (not all(65 <= ch <= 90 or 97 <= ch <= 122 for ch in kind)
                or not 65 <= kind[2] <= 90):
            raise ValueError("Invalid PNG chunk type")
        if not header_seen and kind != b"IHDR":
            raise ValueError("PNG must start with IHDR")
        if kind == b"IHDR":
            if header_seen or length != 13:
                raise ValueError("Invalid PNG IHDR")
            width, height, depth, colour, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            if (width != height or not 256 <= width <= 0x7fffffff
                    or depth not in valid_depths.get(colour, ())
                    or compression != 0 or filtering != 0 or interlace not in (0, 1)):
                raise ValueError("Invalid PNG dimensions or IHDR fields")
            header_seen = True
        elif kind == b"PLTE":
            if (palette_seen or data_seen or colour in (0, 4) or not 0 < length <= 768
                    or length % 3 or (colour == 3 and length // 3 > 2 ** depth)):
                raise ValueError("Invalid PNG palette")
            palette_seen = True
        elif kind == b"IDAT":
            if data_closed or (colour == 3 and not palette_seen):
                raise ValueError("Invalid PNG IDAT sequence")
            data_seen = True
            idat.extend(payload)
        elif kind == b"IEND":
            if length or not data_seen or not idat or end != len(data):
                raise ValueError("Invalid PNG end")
            _validate_png_scanlines(idat, width, height, depth, colour, interlace)
            return
        elif 65 <= kind[0] <= 90:
            raise ValueError("Unknown critical PNG chunk")
        if data_seen and kind != b"IDAT":
            data_closed = True
        offset = end
    raise ValueError("Missing PNG IEND")


def prepare_public(output, logo_png=None):
    output = Path(output)
    if output.is_symlink():
        raise ValueError("Unexpected output symlink")
    output = output.resolve()
    if output.is_relative_to(PLUGIN.resolve()):
        raise ValueError("Keep public archive outside private source")
    if output == LISTING.resolve() or (logo_png is not None and output == Path(logo_png).resolve()):
        raise ValueError("Output cannot replace public listing or input logo")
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
    _validate_listing_fields(interface, draft["review"])
    logo_bytes = None
    if logo_png is not None:
        logo_bytes = _read_png(logo_png)
        _validate_png_structure(logo_bytes)
        interface.update(logo="./assets/public-logo.png", composerIcon="./assets/public-logo.png")
    compat["interface"] = interface
    for path, data in (("plugin.json", public), (".codex-plugin/plugin.json", compat)):
        contents[path] = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if logo_bytes is not None:
        contents["assets/public-logo.png"] = logo_bytes
    _validate_portable_inventory(contents)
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
