import json
from pathlib import Path
import unittest

from autopilot.bridge_local_status import LocalStatusEvidence as E, assess_local_status

ROOT = Path(__file__).resolve().parents[1] / "docs/contracts/mobywatel"


class LocalStatusTest(unittest.TestCase):
    def test_shared_fixture(self):
        data = json.loads((ROOT / "local-status-v1.fixtures.json").read_text(encoding="utf-8"))
        for case in data["cases"]:
            with self.subTest(case=case["name"]):
                self.assertIs(assess_local_status(case["value"]), E(case["expected"]))

    def test_invalid_input_types(self):
        for value in (None, True, 1, [], "OPEN", b"{}"):
            self.assertIs(assess_local_status(value), E.UNVERIFIED)

    def test_no_live_or_execution_result(self):
        self.assertEqual({value.value for value in E}, {"UNVERIFIED", "LOCAL_OPEN", "LOCAL_CLOSED"})
