"""Static package contract: explicit two-lane requests are not the default."""
from pathlib import Path
import unittest

SKILLS = Path(__file__).resolve().parents[1] / "chatgpt-plugin" / "skills"


class TwoLaneContractTests(unittest.TestCase):
    def test_explicit_two_lane_profile_has_canonical_entry_points(self):
        entry = (SKILLS / "github-batch-operator" / "SKILL.md").read_text(encoding="utf-8")
        contract = (SKILLS / "github-batch-operator" / "references" /
                    "host-execution-contract.md").read_text(encoding="utf-8")
        for text in (entry, contract):
            self.assertIn("TWO-LANE-EXPLICIT-V1", text)
            self.assertIn("parallel-task-manager/SKILL.md", text)
            self.assertIn("INTERACTIVE-LIVENESS-V1", text)

    def test_existing_default_and_parallel_profile_remain_present(self):
        entry = (SKILLS / "github-batch-operator" / "SKILL.md").read_text(encoding="utf-8")
        profile = (SKILLS / "parallel-task-manager" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("DEFAULT-PROFILE-V2", entry)
        self.assertIn("not twenty commits or administrative steps", profile)
        self.assertIn("not proof of live host concurrency", profile)

    def test_four_lane_explicit_profile_is_reachable_without_changing_default(self):
        entry = (SKILLS / "github-batch-operator" / "SKILL.md").read_text(encoding="utf-8")
        contract = (SKILLS / "github-batch-operator" / "references" /
                    "host-execution-contract.md").read_text(encoding="utf-8")
        profile = (SKILLS / "parallel-task-manager" / "SKILL.md").read_text(encoding="utf-8")
        for content in (entry, contract, profile):
            self.assertIn("FOUR-LANE-EXPLICIT-V1", content)
            self.assertIn("INTERACTIVE-LIVENESS-V1", content)
        self.assertIn("4 × 10", contract)
        self.assertIn("3 × 10", profile)
        self.assertIn("TWO-LANE-EXPLICIT-V1", entry)
        self.assertIn("DEFAULT-PROFILE-V2", entry)
        self.assertIn("not proof of live host concurrency", profile)
