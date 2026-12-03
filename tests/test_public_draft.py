import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from publication.prepare_public import prepare_public, PLUGIN

class PublicDraftTests(unittest.TestCase):
    def test_candidate_is_separate_and_explicitly_incomplete(self):
        original = (PLUGIN / "plugin.json").read_bytes()
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "draft.zip"
            report = prepare_public(out)
            self.assertEqual(report["status"], "DRAFT_NOT_SUBMISSION_READY")
            self.assertIn("verified PNG logo", report["missing"])
            with zipfile.ZipFile(out) as z:
                self.assertIsNone(z.testzip())
                self.assertNotIn(".app.json", z.namelist())
                self.assertNotIn("mcp.json", z.namelist())
                manifest = json.loads(z.read("plugin.json"))
                compat = json.loads(z.read(".codex-plugin/plugin.json"))
                ext = manifest["extensions"]["com.openai"]
                self.assertEqual(ext["interface"], compat["interface"])
                self.assertEqual(ext["interface"]["category"], "Developer Tools")
                self.assertTrue(ext["publication"]["release_notes"].startswith(manifest["version"] + " "))
                self.assertTrue(all(len(p) <= 128 for p in ext["interface"]["defaultPrompt"]))
                self.assertEqual(len(ext["review"]["prompts"]), 5)
                self.assertNotIn("privacyPolicyURL", ext["interface"])
            self.assertEqual((PLUGIN / "plugin.json").read_bytes(), original)

    def test_rejects_non_png_and_private_output(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "bad.png"
            p.write_bytes(b"not png")
            with self.assertRaises(ValueError):
                prepare_public(Path(root) / "draft.zip", p)
        with self.assertRaises(ValueError):
            prepare_public(PLUGIN / "draft.zip")


class PublicDraftIntegrityTests(unittest.TestCase):
    def fixture(self, root):
        from shutil import copytree
        from unittest.mock import patch
        from publication import prepare_public as builder
        source = root / "source"
        copytree(PLUGIN, source)
        self.enterContext(patch.object(builder, "PLUGIN", source))
        return source

    def test_output_symlink_preserves_target(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            target = root / "keep.zip"
            target.write_bytes(b"keep")
            alias = root / "alias.zip"
            alias.symlink_to(target)
            with self.assertRaises(ValueError):
                prepare_public(alias)
            self.assertEqual(target.read_bytes(), b"keep")

    def test_failed_zip_verification_preserves_previous_draft(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output = root / "draft.zip"
            output.write_bytes(b"previous")
            with patch.object(zipfile.ZipFile, "testzip", return_value="plugin.json"):
                with self.assertRaises(ValueError):
                    prepare_public(output)
            self.assertEqual(output.read_bytes(), b"previous")
            self.assertEqual(set(root.iterdir()), {output})

    def test_hidden_asset_is_not_packaged(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            (source / "assets" / ".private-fixture").write_text("synthetic private data")
            with self.assertRaises(ValueError):
                prepare_public(root / "draft.zip")
            self.assertFalse((root / "draft.zip").exists())

    def test_manifest_version_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            compat = source / ".codex-plugin" / "plugin.json"
            data = json.loads(compat.read_text())
            data["version"] = "0.0.0"
            compat.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                prepare_public(root / "draft.zip")
            self.assertFalse((root / "draft.zip").exists())

    def test_duplicate_manifest_key_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            manifest = source / "plugin.json"
            raw = manifest.read_text()
            manifest.write_text(raw.replace('"name":', '"name": "shadow", "name":', 1))
            with self.assertRaises(ValueError):
                prepare_public(root / "draft.zip")
            self.assertFalse((root / "draft.zip").exists())

    def test_archive_byte_mismatch_preserves_previous_draft(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output = root / "draft.zip"
            output.write_bytes(b"previous")
            real_read = zipfile.ZipFile.read
            def wrong_bytes(archive, name, *args, **kwargs):
                if name == "plugin.json":
                    return b"wrong bytes"
                return real_read(archive, name, *args, **kwargs)
            with patch.object(zipfile.ZipFile, "read", wrong_bytes):
                with self.assertRaises(ValueError):
                    prepare_public(output)
            self.assertEqual(output.read_bytes(), b"previous")


    def test_nonfinite_exponent_in_public_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = self.fixture(root)
            manifest = source / "plugin.json"
            raw = manifest.read_text(encoding="utf-8")
            manifest.write_text(raw.replace('"name":', '"fixtureNumber": 1e309, "name":', 1),
                                encoding="utf-8")
            output = root / "draft.zip"
            output.write_bytes(b"previous")
            with self.assertRaises(ValueError):
                prepare_public(output)
            self.assertEqual(output.read_bytes(), b"previous")

    def test_nonfinite_exponent_in_public_listing_rejected(self):
        from unittest.mock import patch
        from publication import prepare_public as builder
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            listing = root / "listing.json"
            raw = builder.LISTING.read_text(encoding="utf-8")
            listing.write_text(raw.replace('"publication": {',
                '"publication": {"fixtureNumber": -1e309,', 1), encoding="utf-8")
            output = root / "draft.zip"
            with patch.object(builder, "LISTING", listing):
                with self.assertRaises(ValueError):
                    prepare_public(output)
            self.assertFalse(output.exists())


class PublicDraftReproducibilityTests(unittest.TestCase):
    def test_public_draft_bytes_do_not_depend_on_build_clock(self):
        from unittest.mock import patch
        import time
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            a, b = root / "a.zip", root / "b.zip"
            with patch("zipfile.time.localtime", return_value=time.struct_time((2025,1,1,0,0,0,2,1,-1))):
                prepare_public(a)
            with patch("zipfile.time.localtime", return_value=time.struct_time((2026,1,1,0,0,0,3,1,-1))):
                prepare_public(b)
            self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_public_draft_member_metadata_is_stable(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "draft.zip"
            prepare_public(out)
            with zipfile.ZipFile(out) as archive:
                self.assertEqual(archive.namelist(), sorted(archive.namelist()))
                for info in archive.infolist():
                    with self.subTest(path=info.filename):
                        self.assertEqual(info.date_time, (1980,1,1,0,0,0))
                        self.assertEqual(info.create_system, 3)
                        self.assertEqual(info.external_attr >> 16, 0o100644)

    def test_public_receipt_hashes_actual_overlay_and_logo(self):
        import hashlib
        from test_public_listing_integrity import png_parts
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            logo = root / "logo.png"
            logo.write_bytes(b"".join(png_parts()))
            out = root / "draft.zip"
            report = prepare_public(out, logo)
            self.assertEqual(report["status"], "DRAFT_NOT_SUBMISSION_READY")
            self.assertIn("portal validation and attestations", report["missing"])
            self.assertEqual(report.get("sha256"), hashlib.sha256(out.read_bytes()).hexdigest())
            with zipfile.ZipFile(out) as archive:
                expected = {name: hashlib.sha256(archive.read(name)).hexdigest()
                            for name in archive.namelist()}
            self.assertEqual(report.get("fileSha256"), expected)
            self.assertEqual(report["files"], len(expected))
            self.assertIn("assets/public-logo.png", expected)
