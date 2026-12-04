import json
from pathlib import Path
import unittest

from autopilot.bridge_replay_key import local_replay_digest

ROOT = Path(__file__).resolve().parents[1] / "docs/contracts/mobywatel"


class LocalReplayDigestTest(unittest.TestCase):
    def test_shared_vectors(self):
        data = json.loads((ROOT / "replay-v1.fixtures.json").read_text(encoding="utf-8"))
        for case in data["cases"]:
            with self.subTest(case=case):
                self.assertEqual(local_replay_digest(case["principalId"], case["sessionId"], case["operationKey"]), case["digest"])

    def test_nonstring_inputs_rejected(self):
        for invalid in (None, 1, True, [], b"a"):
            self.assertIsNone(local_replay_digest(invalid, "s", "o"))
            self.assertIsNone(local_replay_digest("p", invalid, "o"))
            self.assertIsNone(local_replay_digest("p", "s", invalid))
