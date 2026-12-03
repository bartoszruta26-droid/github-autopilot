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
