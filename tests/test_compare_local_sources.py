"""Local source comparisons use the existing exact packaging inventory."""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

from publication.compare_local_sources import compare_sources, main


class CompareLocalSourcesTests(unittest.TestCase):
    def fixture(self, path, version="0.43.3-6.17", name="example"):
        (path / ".codex-plugin").mkdir(parents=True)
        (path / "skills/example").mkdir(parents=True)
        interface = {"displayName": "Example"}
        (path / "plugin.json").write_text(json.dumps({
            "name": name, "version": version,
            "extensions": {"com.openai": {"interface": interface}}}), encoding="utf-8")
        (path / ".codex-plugin/plugin.json").write_text(json.dumps({
            "name": name, "version": version, "interface": interface}), encoding="utf-8")
        (path / "skills/example/SKILL.md").write_text("Fixture", encoding="utf-8")
        return path

    def test_identical_trees(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            result = compare_sources(self.fixture(root / "a"), self.fixture(root / "b"))
            self.assertTrue(result["identical"])
            self.assertEqual("LOCAL_SOURCE_TREES_ONLY", result["scope"])

    def test_drift_reports_versions_and_missing_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            left = self.fixture(root / "a")
            right = self.fixture(root / "b", "0.43.3-6.16")
            (left / "skills/example/extra.md").write_text("Fixture", encoding="utf-8")
            result = compare_sources(left, right)
            self.assertFalse(result["identical"])
            self.assertEqual([".codex-plugin/plugin.json", "plugin.json"], result["changed"])
            self.assertEqual(["skills/example/extra.md"], result["missing"])
            self.assertEqual("0.43.3-6.17", result["expectedVersion"])

    def test_different_plugin_identity_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaises(ValueError):
                compare_sources(self.fixture(root / "a"), self.fixture(root / "b", name="other"))

    def test_invalid_source_rejected_without_modification(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            left = self.fixture(root / "a")
            right = self.fixture(root / "b")
            extra = right / "unexpected.txt"
            extra.write_text("Fixture", encoding="utf-8")
            with self.assertRaises(ValueError):
                compare_sources(left, right)
            self.assertEqual("Fixture", extra.read_text(encoding="utf-8"))

    def test_cli_exit_codes_and_local_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            left = self.fixture(root / "a")
            right = self.fixture(root / "b")
            def run():
                output = io.StringIO()
                with redirect_stdout(output):
                    code = main([str(left), str(right)])
                receipt = json.loads(output.getvalue())
                self.assertEqual("LOCAL_SOURCE_TREES_ONLY", receipt["scope"])
                self.assertNotIn(str(root), output.getvalue())
                return code, receipt
            code, receipt = run()
            self.assertEqual(0, code)
            self.assertTrue(receipt["identical"])
            changed = right / "skills/example/SKILL.md"
            changed.write_text("Changed", encoding="utf-8")
            code, receipt = run()
            self.assertEqual(1, code)
            self.assertEqual(["skills/example/SKILL.md"], receipt["changed"])
            self.assertEqual("Changed", changed.read_text(encoding="utf-8"))
            (right / "unexpected.txt").write_text("Fixture", encoding="utf-8")
            code, receipt = run()
            self.assertEqual(2, code)
            self.assertEqual("INVALID_SOURCE", receipt["result"])
