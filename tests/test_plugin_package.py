import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "chatgpt-plugin"

class PluginPackageTests(unittest.TestCase):
    def test_manifests(self):
        a = json.loads((ROOT / "plugin.json").read_text())
        b = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())
        for key in ("name", "version", "description", "author"):
            self.assertEqual(a[key], b[key])
        self.assertEqual(a["extensions"]["com.openai"]["interface"], b["interface"])

    def test_references(self):
        skill = ROOT / "skills/github-batch-operator/SKILL.md"
        refs = re.findall(r"references/[\w.-]+\.(?:md|json)", skill.read_text())
        self.assertTrue(refs)
        for ref in refs:
            self.assertTrue((skill.parent / ref).is_file(), ref)

    def test_json_documents(self):
        for path in ROOT.rglob("*.json"):
            with self.subTest(path=path):
                json.loads(path.read_text())

if __name__ == "__main__":
    unittest.main()
