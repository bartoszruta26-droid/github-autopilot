import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "chatgpt-plugin"
REFS = ROOT / "skills/github-batch-operator/references"


class PluginPackageTests(unittest.TestCase):
    def test_manifests(self):
        a = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        b = json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        for key in ("name", "version", "description", "author"):
            self.assertEqual(a[key], b[key])
        self.assertEqual(a["extensions"]["com.openai"]["interface"], b["interface"])
        self.assertRegex(a["version"], r"^\d+\.\d+\.\d+$")

    def test_repository_readme_consistent_with_chatgpt_plugin(self):
        readme = (ROOT.parent / "README.md").read_text(encoding="utf-8")
        version = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertIn(f"wersja {version}", readme)
        self.assertIn("chatgpt-plugin/", readme)
        self.assertIn("GitHub Actions", readme)
        self.assertIn("nie ma godzinnego harmonogramu", readme.casefold())

    def test_references(self):
        skill = ROOT / "skills/github-batch-operator/SKILL.md"
        refs = re.findall(r"references/[\w.-]+\.(?:md|json)", skill.read_text(encoding="utf-8"))
        self.assertTrue(refs)
        for ref in refs:
            self.assertTrue((skill.parent / ref).is_file(), ref)

    def test_json_documents(self):
        for path in ROOT.rglob("*.json"):
            with self.subTest(path=path):
                json.loads(path.read_text(encoding="utf-8"))

    def test_checkpoint_schema_contract(self):
        schema = json.loads((REFS / "checkpoint.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["properties"]["version"]["const"], 1)
        self.assertEqual(
            set(schema["required"]), {"version", "repository", "branch", "head", "tasks"}
        )
        task = schema["properties"]["tasks"]["items"]
        self.assertEqual(
            set(task["required"]), {"id", "state", "dependsOn", "acceptance", "evidence"}
        )
        self.assertEqual(
            set(task["properties"]["state"]["enum"]),
            {"READY", "ACTIVE", "VERIFY", "DONE", "BLOCKED"},
        )
        self.assertTrue(task["properties"]["dependsOn"]["uniqueItems"])
        done_rules = task["allOf"]
        self.assertTrue(
            any(
                rule.get("if", {}).get("properties", {}).get("state", {}).get("const")
                == "DONE"
                and rule.get("then", {}).get("properties", {})
                .get("evidence", {})
                .get("minItems", 0) >= 1
                for rule in done_rules
            )
        )

    def test_multi_repo_schema_contract(self):
        schema = json.loads((REFS / "multi-repo.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["projects"])
        projects = schema["properties"]["projects"]
        self.assertEqual(projects["minItems"], 1)
        self.assertTrue(projects.get("uniqueItems", False))
        item = projects["items"]
        self.assertFalse(item["additionalProperties"])
        self.assertEqual(
            set(item["required"]), {"repository", "branch", "priority", "checkpoint"}
        )
        self.assertEqual(item["properties"]["priority"]["minimum"], 0)
        self.assertEqual(item["properties"]["priority"]["maximum"], 100)

    def test_benchmark_schema_contract(self):
        schema = json.loads((REFS / "benchmark.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]["group"]["enum"]), {"A", "B"})
        self.assertEqual(
            set(schema["properties"]["termination"]["enum"]),
            {"COMPLETE", "BATCH_END", "BLOCKED", "HOST_LIMIT", "USER_STOP", "UNKNOWN"},
        )
        for field in ("reads", "writes", "verifiedUnits", "interventions", "regressions"):
            spec = schema["properties"][field]
            self.assertIn("null", spec["type"])
            self.assertEqual(spec["minimum"], 0)

    def test_checkpoint_graph_example_is_acyclic(self):
        # The schema checks shape; this example demonstrates the required
        # semantic check without claiming JSON Schema validates graph cycles.
        tasks = [
            {"id": "T01", "dependsOn": []},
            {"id": "T02", "dependsOn": ["T01"]},
            {"id": "T03", "dependsOn": ["T02"]},
        ]
        graph = {task["id"]: task["dependsOn"] for task in tasks}
        self.assertEqual(len(graph), len(tasks))
        pending = set(graph)
        resolved = set()
        while pending:
            ready = {item for item in pending if set(graph[item]) <= resolved}
            self.assertTrue(ready, "Checkpoint contains a cycle or unknown dependency")
            resolved.update(ready)
            pending.difference_update(ready)
        self.assertEqual(resolved, set(graph))

    def test_automation_schema_contract(self):
        schema = json.loads((REFS / "automation.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(
            set(schema["required"]),
            {"repository", "branch", "task", "checkpoint", "targetUnits", "scheduleAuthorized"},
        )
        self.assertEqual(schema["properties"]["scheduleAuthorized"]["const"], True)
        self.assertEqual(schema["properties"]["targetUnits"]["default"], 16)
        self.assertEqual(schema["properties"]["targetUnits"]["minimum"], 1)
        self.assertEqual(schema["properties"]["hardLimit"]["minimum"], 1)
        self.assertIn("null", schema["properties"]["hardLimit"]["type"])

    def test_automation_references(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        guide = (REFS / "automation.md").read_text(encoding="utf-8")
        self.assertIn("references/automation.md", skill)
        self.assertIn("automation.schema.json", guide)
        self.assertIn("hardLimit", guide)
        self.assertIn("checkpoint", guide.lower())


if __name__ == "__main__":
    unittest.main()
