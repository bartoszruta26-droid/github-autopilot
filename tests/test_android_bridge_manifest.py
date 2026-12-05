import json
from pathlib import Path
import unittest

from autopilot.android_bridge_protocol import matches_local_manifest, valid_local_manifest

ROOT = Path(__file__).resolve().parents[1] / "docs/contracts/mobywatel"


class LocalManifestTest(unittest.TestCase):
    def test_canonical_manifest(self):
        self.assertTrue(matches_local_manifest((ROOT / "bridge-v1.local-manifest.json").read_bytes()))

    def test_shared_cases(self):
        for case in json.loads((ROOT / "bridge-v1.manifest-fixtures.json").read_text())["cases"]:
            with self.subTest(case=case["name"]):
                self.assertIs(valid_local_manifest(case["value"]), case["valid"])
                self.assertIs(matches_local_manifest(json.dumps(case["value"]).encode()), case["valid"])

    def test_malformed_or_duplicate_manifest_rejected(self):
        raw = (ROOT / "bridge-v1.local-manifest.json").read_bytes()
        self.assertFalse(matches_local_manifest(raw.replace(b'"transport":', b'"transport":"NONE","transport":')))
        self.assertFalse(matches_local_manifest(raw + b"{}"))
