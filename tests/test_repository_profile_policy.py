"""Static consistency checks; not a measurement of ChatGPT host behavior."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RepositoryProfilePolicyTests(unittest.TestCase):
    def test_repository_guidance_preserves_current_and_saved_limits(self):
        for name in ("AGENTS.md", "ROADMAP.md"):
            with self.subTest(path=name):
                source = (ROOT / name).read_text(encoding="utf-8")
                for marker in ("CYCLIC-PASS-5-V1", "45 min", "480 s",
                               "jedna aktywna wersja", "12 prac × 12 zadań",
                               "bez resetu terminu", "32 min", "180 s"):
                    self.assertIn(marker, source)
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("nie używaj force push", agents)
        self.assertIn("trzy próby błędu i trwałe checkpointy", agents)
        roadmap = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")
        self.assertIn("merge main", roadmap)
        self.assertIn("wymagają właściwej autoryzacji", roadmap)
