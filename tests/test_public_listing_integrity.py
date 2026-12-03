"""Public drafts must validate listing field shapes and PNG chunk integrity."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib
from publication import prepare_public as public


def chunk(kind, payload):
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))


def png_parts(width=256, height=256, depth=8, colour=2):
    signature = b"\x89PNG\r\n\x1a\n"
    header = chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, colour, 0, 0, 0))
    pixels = chunk(b"IDAT", zlib.compress((b"\0" * (1 + width * 3)) * height))
    end = chunk(b"IEND", b"")
    return signature, header, pixels, end


class PublicListingShapeTests(unittest.TestCase):
    def reject_listing(self, field, value, section="interface"):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            listing = root / "listing.json"
            data = json.loads(public.LISTING.read_text(encoding="utf-8"))
            data[section][field] = value
            listing.write_text(json.dumps(data), encoding="utf-8")
            output = root / "draft.zip"
            output.write_bytes(b"previous")
            with patch.object(public, "LISTING", listing):
                with self.assertRaises(ValueError):
                    public.prepare_public(output)
            self.assertEqual(output.read_bytes(), b"previous")

    def test_listing_text_requires_nonblank_strings(self):
        for field in ("displayName", "shortDescription", "longDescription"):
            for value in (" ", [], 17):
                with self.subTest(field=field, value=value):
                    self.reject_listing(field, value)

    def test_default_prompts_require_array_of_strings(self):
        for value in ("abc", {"a": 1}, [17], ["valid", None]):
            with self.subTest(value=value):
                self.reject_listing("defaultPrompt", value)

    def test_default_prompts_reject_control_characters(self):
        for value in ("line\rbreak", "a\tb", "a\x7fb"):
            with self.subTest(value=value):
                self.reject_listing("defaultPrompt", [value])

    def test_review_prompts_require_nonempty_string_list(self):
        for value in ([], "review", [" "], [False]):
            with self.subTest(value=value):
                self.reject_listing("prompts", value, section="review")


class PngStructureTests(unittest.TestCase):
    def reject(self, data):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            icon = root / "icon.png"
            icon.write_bytes(data)
            output = root / "draft.zip"
            output.write_bytes(b"previous")
            with self.assertRaises(ValueError):
                public.prepare_public(output, icon)
            self.assertEqual(output.read_bytes(), b"previous")

    def test_header_only_and_missing_end_rejected(self):
        sig, hdr, data, end = png_parts()
        for value in (sig + hdr, sig + hdr + data, sig + hdr + end):
            with self.subTest(length=len(value)):
                self.reject(value)

    def test_invalid_crc_and_truncated_chunk_rejected(self):
        sig, hdr, data, end = png_parts()
        for value in (sig + hdr[:-1] + bytes([hdr[-1] ^ 1]) + data + end,
                      sig + hdr + data[:-2], sig + hdr + data + end[:-1]):
            with self.subTest(length=len(value)):
                self.reject(value)

    def test_duplicate_header_and_trailing_bytes_rejected(self):
        sig, hdr, data, end = png_parts()
        for value in (sig + hdr + hdr + data + end, sig + hdr + data + end + b"extra"):
            with self.subTest(length=len(value)):
                self.reject(value)

    def test_invalid_ihdr_and_noncontiguous_idat_rejected(self):
        sig, hdr, data, end = png_parts(depth=3)
        self.reject(sig + hdr + data + end)
        sig, hdr, data, end = png_parts()
        self.reject(sig + hdr + data + chunk(b"tEXt", b"x\0y") + data + end)

    def test_valid_png_is_packaged_exactly(self):
        data = b"".join(png_parts())
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            icon = root / "icon.png"
            icon.write_bytes(data)
            output = root / "draft.zip"
            report = public.prepare_public(output, icon)
            self.assertTrue(report["png_supplied"])
            self.assertEqual(report["status"], "DRAFT_NOT_SUBMISSION_READY")
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(archive.read("assets/public-logo.png"), data)
