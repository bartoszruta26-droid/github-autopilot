"""Diagnostic archive tests; no host or account calls."""
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from publication.prepare_skill_read_diagnostic import ARCHIVE, PRIMARY, MANIFESTS, build, make_overlay

ROOT = Path(__file__).resolve().parents[1] / "chatgpt-plugin"

class SkillReadDiagnosticTests(unittest.TestCase):
    def test_exact_source_preservation_and_smaller_entrypoint(self):
        old = (ROOT / PRIMARY).read_bytes()
        original = json.loads((ROOT / MANIFESTS[0]).read_bytes())
        overlay = make_overlay(ROOT, "1.0.0")
        self.assertEqual(overlay[ARCHIVE], old)
        self.assertLess(len(overlay[PRIMARY]), len(old))
        self.assertIn(b"operator-full-contract.md", overlay[PRIMARY])
        self.assertIn(b"SKILL_READ_FAILED", overlay[PRIMARY])
        self.assertEqual(set(overlay), set(MANIFESTS) | {PRIMARY, ARCHIVE})
        for path in MANIFESTS:
            prior = json.loads((ROOT / path).read_bytes())
            candidate = json.loads(overlay[path])
            self.assertEqual(candidate.pop("version"), "1.0.0")
            prior.pop("version")
            self.assertEqual(candidate, prior)
        self.assertEqual(json.loads((ROOT / MANIFESTS[0]).read_bytes()), original)

    def test_zip_readback_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "diagnostic.zip"
            report = build(ROOT, output, "1.0.0")
            self.assertEqual(report["observation"], "PACKAGE_ONLY")
            with zipfile.ZipFile(output) as z:
                self.assertEqual(z.read(ARCHIVE), (ROOT / PRIMARY).read_bytes())
                self.assertEqual(sorted(z.namelist()), report["overlay_files"])
            prior = output.read_bytes()
            with self.assertRaises(FileExistsError):
                build(ROOT, output, "1.0.0")
            self.assertEqual(output.read_bytes(), prior)

    def test_reject_downgrade_and_existing_archive(self):
        old = json.loads((ROOT / MANIFESTS[0]).read_bytes())["version"]
        with self.assertRaises(ValueError):
            make_overlay(ROOT, old)
        with self.assertRaises(ValueError):
            make_overlay(ROOT, "0.0.1")
        with tempfile.TemporaryDirectory() as d:
            from shutil import copytree
            fixture = Path(d) / "plugin"
            copytree(ROOT, fixture)
            (fixture / ARCHIVE).write_text("already exists", encoding="utf-8")
            with self.assertRaises(ValueError):
                make_overlay(fixture, "1.0.0")

    def test_reject_manifest_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            from shutil import copytree
            fixture = Path(d) / "plugin"
            copytree(ROOT, fixture)
            path = fixture / MANIFESTS[1]
            data = json.loads(path.read_bytes())
            data["version"] = "0.0.1"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                make_overlay(fixture, "1.0.0")
