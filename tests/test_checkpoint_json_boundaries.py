"""Preserve unambiguous local checkpoint state across JSON reads."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file


class CheckpointJsonBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "checkpoint.json"
        self.valid = {
            "version": 1, "repository": "demo/example", "branch": "draft",
            "head": "a" * 40, "checkpointRevision": 2,
            "tasks": [{"id": "one", "state": "READY", "acceptance": ["check"],
                       "evidence": [], "dependsOn": []}],
        }

    def load_text(self, text):
        self.path.write_text(text, encoding="utf-8")
        return load_checkpoint_file(self.path)

    def test_regular_snapshot_is_unchanged(self):
        self.assertEqual(self.load_text(json.dumps(self.valid)), self.valid)

    def test_nested_task_keys_collide_after_json_unescaping(self):
        original = json.dumps(self.valid)
        repeated = original.replace('"state": "READY"',
                                    r'"state": "BLOCKED", "\u0073tate": "READY"')
        self.assertEqual(json.loads(repeated), self.valid)
        with self.assertRaisesRegex(ValueError, r"Duplicate JSON key: state"):
            self.load_text(repeated)

    def test_exponent_overflow_rejected_even_in_legacy_extra_metadata(self):
        original = json.dumps({**self.valid, "localMetric": 1e300})
        self.assertEqual(self.load_text(original)["localMetric"], 1e300)
        for literal in ("1e999", "-1e999"):
            with self.subTest(literal=literal), self.assertRaisesRegex(ValueError, "Nonfinite JSON number"):
                self.load_text(original.replace("1e+300", literal))
