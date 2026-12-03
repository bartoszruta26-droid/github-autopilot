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


class PngPayloadTests(unittest.TestCase):
    reject = PngStructureTests.reject
    def test_crc_valid_invalid_payload_rejected(self):
        sig, hdr, data, end = png_parts()
        pixels = (b"\0" * (1 + 256 * 3)) * 256
        invalid = (b"not zlib", zlib.compress(pixels)[:-2],
                   zlib.compress(pixels) + zlib.compress(b"extra"),
                   zlib.compress(pixels[:-1]), zlib.compress(pixels + b"\0"),
                   zlib.compress(b"\x05" + pixels[1:]))
        for value in invalid:
            with self.subTest(length=len(value)):
                self.reject(sig + hdr + chunk(b"IDAT", value) + end)

    def test_decoded_size_budget_rejects_large_dimensions(self):
        sig, hdr, data, end = png_parts()
        oversized = chunk(b"IHDR", struct.pack(">IIBBBBB", 8192, 8192, 8, 2, 0, 0, 0))
        self.reject(sig + oversized + data + end)

    def test_valid_interlaced_and_indexed_images(self):
        sig, _, _, end = png_parts()
        passes = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8),
                  (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
        interlaced = b"".join(b"\0" * ((1 + ((256-x+dx-1)//dx)*3) * ((256-y+dy-1)//dy))
                             for x, y, dx, dy in passes)
        images = (sig + chunk(b"IHDR", struct.pack(">IIBBBBB", 256, 256, 8, 2, 0, 0, 1))
                    + chunk(b"IDAT", zlib.compress(interlaced)) + end,
                  sig + chunk(b"IHDR", struct.pack(">IIBBBBB", 256, 256, 1, 3, 0, 0, 0))
                    + chunk(b"PLTE", b"\0\0\0\xff\xff\xff")
                    + chunk(b"IDAT", zlib.compress(b"\0" * 33 * 256)) + end)
        for data in images:
            with self.subTest(size=len(data)), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                icon = root / "icon.png"
                icon.write_bytes(data)
                output = root / "draft.zip"
                self.assertTrue(public.prepare_public(output, icon)["png_supplied"])
                with zipfile.ZipFile(output) as archive:
                    self.assertEqual(archive.read("assets/public-logo.png"), data)

    def test_logo_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            target = root / "target.png"
            target.write_bytes(b"".join(png_parts()))
            icon = root / "link.png"
            icon.symlink_to(target)
            with self.assertRaises(ValueError):
                public.prepare_public(root / "draft.zip", icon)

    def test_logo_read_is_bounded(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            icon = root / "icon.png"
            icon.write_bytes(b"".join(png_parts()))
            real_read = Path.read_bytes
            def forbid_unbounded(path):
                if path == icon:
                    raise AssertionError("Unbounded icon read")
                return real_read(path)
            with patch.object(Path, "read_bytes", forbid_unbounded):
                self.assertTrue(public.prepare_public(root / "draft.zip", icon)["png_supplied"])
