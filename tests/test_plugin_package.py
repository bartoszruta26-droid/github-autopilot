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
        self.assertRegex(a["version"], r"^(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-[1-9][0-9]*(?:\.(?:0|[1-9][0-9]*))*)?$")

    def test_compact_startup_metadata_and_preserved_profile(self):
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        interface = manifest["extensions"]["com.openai"]["interface"]
        prompts = interface["defaultPrompt"]
        self.assertEqual(prompts[0], "Uruchom AUTO ×3 w podanym repozytorium.")
        native = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(native["interface"]["defaultPrompt"], prompts)
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("DEFAULT-PROFILE-V2", skill)
        self.assertIn("references/auto-x3.md", skill)
        self.assertIn("COUNT=3", skill)
        self.assertIn("repair, develop, optimize", (REFS / "auto-x3.md").read_text(encoding="utf-8"))
        self.assertEqual(len(prompts), 3)
        self.assertEqual(len(set(prompts)), len(prompts))
        self.assertTrue(all(0 < len(p) <= 128 and "@" not in p and
                            all(ord(c) >= 32 and ord(c) != 127 for c in p)
                            for p in prompts))
        self.assertLessEqual(len(interface["longDescription"]), 4000)
        self.assertIn("DEFAULT-TIME-45-V2", (REFS / "manifest-startup-profile.md").read_text(encoding="utf-8"))

    def test_repository_readme_consistent_with_chatgpt_plugin(self):
        readme = (ROOT.parent / "README.md").read_text(encoding="utf-8")
        version = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertIn(f"wersja {version}", readme)
        self.assertIn("chatgpt-plugin/", readme)
        self.assertIn("GitHub Actions", readme)
        self.assertIn("nie ma godzinnego harmonogramu", readme.casefold())

    def test_adaptive_target_consistency(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        readme = (ROOT.parent / "README.md").read_text(encoding="utf-8")
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        prompts = (REFS / "manifest-startup-profile.md").read_text(encoding="utf-8")
        for content in (skill, readme, prompts):
            self.assertNotRegex(content, r"(?i)(?:cel\s+|celuj w\s+|cel adaptacyjny to\s+)(?:9|12|16)\b")
        self.assertNotIn("wieloprzebiegowy", prompts)
        self.assertIn("jedna aktywna wersja po 12 prac po 12 zadań", prompts)
        self.assertIn("cel początkowy 24", skill)
        self.assertIn("jedna najwcześniejsza niedokończona wersja roadmapy", skill)
        profile = (REFS / "default-profile.md").read_text(encoding="utf-8")
        self.assertIn("pierwszy przebieg naprawczy", profile)
        self.assertIn("144 zadania, do 1728 commitów", profile)
        self.assertIn("60 s", profile)
        self.assertIn("cel adaptacyjny to 24", readme)
        self.assertNotRegex(skill + readme + prompts, r"(?i)cel (?:początkowy |adaptacyjny to )?(?:9|12|16)\\b")

    def test_android_responsive_reporting_contract(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        guide = (REFS / "reporting.md").read_text(encoding="utf-8")
        self.assertIn("MOBILE-VERBOSE", guide)
        self.assertIn("punktach kontrolnych", guide)
        self.assertIn("bez utraty dowodów", guide)
        self.assertIn("nie ogranicza liczby zadań", guide)
        self.assertIn("references/reporting.md", skill)
        self.assertIn("MOBILE-VERBOSE", skill)
        self.assertIn("Plugin Creator", skill)

    def test_android_responsive_evaluation(self):
        evaluation = (REFS / "evaluation.md").read_text(encoding="utf-8")
        for code in ("E54:", "E55:", "E56:", "E57:", "E58:"):
            self.assertIn(code, evaluation)
        self.assertIn("Android", evaluation)
        readme = (ROOT.parent / "README.md").read_text(encoding="utf-8")
        self.assertIn("MOBILE-VERBOSE", readme)

    def test_verbosity_contract(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        guide = (REFS / "reporting.md").read_text(encoding="utf-8")
        readme = (ROOT.parent / "README.md").read_text(encoding="utf-8")
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        description = manifest["extensions"]["com.openai"]["interface"]["longDescription"]
        for level in range(5):
            for source in (skill, guide, readme, description):
                self.assertIn(f"VERBOSE {level}", source)
        self.assertIn("Domyślnie VERBOSE 4", skill)
        self.assertIn("Domyślnie VERBOSE 4", guide)
        for source in (skill, guide, readme, description):
            self.assertIn("DEBUG 3", source)
            self.assertIn("DEBUG 4", source)
            self.assertIn("🤖", source)
        self.assertIn("Samo VERBOSE oznacza VERBOSE 4", guide)
        self.assertIn("Samo DEBUG oznacza DEBUG 4", guide)
        self.assertEqual(len(manifest["extensions"]["com.openai"]["interface"]["defaultPrompt"]), 3)
        self.assertIn("DEBUG 3", description)
        codex = json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(codex["interface"]["longDescription"], description)
        self.assertIn("🤖 @GitHub @Superpowers @Replit @Context7", skill)
        self.assertIn("5–10 sekund", skill)
        self.assertIn("5–10 sekund", guide)
        self.assertIn("Raport cząstkowy, commit, PR ani rozpoczęcie CI nie kończą przebiegu", skill)

    def test_dynamic_integration_contract(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        guide = (REFS / "integrations.md").read_text(encoding="utf-8")
        evaluation = (REFS / "evaluation.md").read_text(encoding="utf-8")
        self.assertIn("references/integrations.md", skill)
        for name in ("GitHub", "Superpowers", "Context7", "Replit", "Plugin Creator"):
            self.assertIn(name, skill)
            self.assertIn(name, guide)
        for policy in ("UNKNOWN", "NOT_INSTALLED", "NOT_CONNECTED", "UNAVAILABLE",
                       "AVAILABLE", "bez tworzenia dodatkowych przebiegów",
                       "nie według sztywnej listy nazw", "Nie wysyłaj prywatnych danych",
                       "jawnego polecenia użytkownika"):
            self.assertIn(policy, guide)
        for number in range(73, 83):
            self.assertIn(f"E{number}:", evaluation)

    def test_startup_banner_consistent_in_skill_fallback_and_schedules(self):
        banner = "@GitHub @Superpowers @Replit @Context7"
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertLess(skill.index(banner), skill.index("## Bootstrap"))
        for path in (REFS / "initialization.md", REFS / "integrations.md",
                     REFS / "automation.md", ROOT.parent / "BOOTSTRAP.md",
                     ROOT.parent / "CUSTOM_INSTRUCTIONS.md"):
            with self.subTest(path=path):
                self.assertIn(banner, path.read_text(encoding="utf-8"))

    def test_ci_diagnostics_reference_is_loaded(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/ci-diagnostics.md", skill)
        for name in ("verification.md","recovery.md"):
            self.assertIn("ci-diagnostics.md",(REFS / name).read_text(encoding="utf-8"))

    def test_integration_retry_contract(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/integration-retry.md", skill)
        for name in ("initialization.md", "integrations.md", "automation.md"):
            self.assertIn("integration-retry.md", (REFS / name).read_text(encoding="utf-8"))
        guide = (REFS / "integration-retry.md").read_text(encoding="utf-8")
        self.assertIn("Jedna dodatkowa próba", guide)
        self.assertIn("Nie instaluj", guide)
        self.assertIn("Nie używaj tekstowych wzmianek", guide)

    def test_retry_not_counted_as_work(self):
        guide = (REFS / "reporting.md").read_text(encoding="utf-8")
        self.assertIn("ani jednostki wykonanej pracy", guide)
        self.assertIn("faktyczne ponowienie rozpoznania", guide)

    def test_code_review_reference_contract(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/code-review.md", skill)
        for name in ("verification.md","planning.md"):
            self.assertIn("code-review.md", (REFS / name).read_text(encoding="utf-8"))
        self.assertIn("Pusta lista bez dowodu pokrycia", (REFS / "code-review.md").read_text(encoding="utf-8"))

    def test_review_findings_not_counted_as_completed_tasks(self):
        guide = (REFS / "reporting.md").read_text(encoding="utf-8")
        self.assertIn("Oddziel liczbę ustaleń", guide)
        self.assertIn("zweryfikowanych zadań", guide)

    def test_release_gates_reference_contract(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/release-gates.md", skill)
        for name in ("verification.md","planning.md"):
            self.assertIn("release-gates.md", (REFS / name).read_text(encoding="utf-8"))
        guide = (REFS / "release-gates.md").read_text(encoding="utf-8")
        for stage in ("PREPARE","MERGE","PACKAGE","PUBLISH","READBACK"):
            self.assertIn(stage, guide)

    def test_release_reporting_does_not_conflate_publication(self):
        guide = (REFS / "reporting.md").read_text(encoding="utf-8")
        self.assertIn("Nie deklaruj publikacji po samym przygotowaniu pakietu", guide)

    def test_host_routing_contract(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/host-routing.md", skill)
        self.assertIn("quotaSavings = null", (REFS / "host-routing.md").read_text(encoding="utf-8"))

    def test_project_memory_contract(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/project-memory.md", skill)
        self.assertIn("PRIVATE nie trafia do publicznego repozytorium", (REFS / "project-memory.md").read_text(encoding="utf-8"))

    def test_work_handoff_contract(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/work-handoff.md", skill)
        guide = (REFS / "work-handoff.md").read_text(encoding="utf-8")
        for value in ("HANDOFF_READY", "WORK_PENDING", "RETURN_AUTOPILOT", "AWAIT_PLATFORM_CONFIRMATION"):
            self.assertIn(value, guide)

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

    def test_checkpoint_adaptation_schema_contract(self):
        schema = json.loads((REFS / "checkpoint.schema.json").read_text(encoding="utf-8"))
        self.assertIn("adaptation", schema["properties"])
        adapt = schema["properties"]["adaptation"]
        self.assertFalse(adapt["additionalProperties"])
        self.assertEqual(
            set(adapt["required"]),
            {"target", "verifiedUnits", "regressions", "interventions",
             "overloaded", "externalFailure", "nextTarget", "reason"},
        )
        self.assertEqual(adapt["properties"]["target"]["minimum"], 1)
        self.assertEqual(adapt["properties"]["nextTarget"]["minimum"], 1)

    def test_adaptive_target_policy(self):
        from autopilot.checkpoint import next_adaptive_target
        self.assertEqual(next_adaptive_target(13, 13, 0, 0, False, False), (14, "success"))
        self.assertEqual(next_adaptive_target(13, 12, 0, 0, False, False), (13, "incomplete"))
        self.assertEqual(next_adaptive_target(13, 13, 1, 0, False, False), (12, "regression"))
        self.assertEqual(next_adaptive_target(13, 13, 0, 1, False, False), (13, "intervention"))
        self.assertEqual(next_adaptive_target(13, 13, 0, 0, True, False), (12, "overload"))
        self.assertEqual(next_adaptive_target(13, 13, 0, 0, False, True), (13, "external_failure"))
        self.assertEqual(next_adaptive_target(1, 1, 1, 0, False, False), (1, "regression"))
        for args in [(0, 0, 0, 0, False, False), (13, -1, 0, 0, False, False),
                     (13, 13, -1, 0, False, False), (13, 13, 0, 0, 1, False)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                next_adaptive_target(*args)

    def test_checkpoint_validates_adaptation_policy(self):
        from autopilot.checkpoint import validate_checkpoint
        valid = {"tasks": [], "adaptation": {
            "target": 13, "verifiedUnits": 13, "regressions": 0,
            "interventions": 0, "overloaded": False, "externalFailure": False,
            "nextTarget": 14, "reason": "success",
        }}
        self.assertTrue(validate_checkpoint(valid))
        for key, value in (("nextTarget", 13), ("reason", "failure"), ("verifiedUnits", -1)):
            bad = {"tasks": [], "adaptation": {**valid["adaptation"], key: value}}
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_checkpoint(bad)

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

    def test_checkpoint_graph(self):
        from autopilot.checkpoint import validate_dependencies
        self.assertEqual(validate_dependencies([
            {"id": "A", "dependsOn": []},
            {"id": "B", "dependsOn": ["A"]},
        ]), {"A", "B"})

    def test_checkpoint_graph_rejects_invalid_dependencies(self):
        from autopilot.checkpoint import validate_dependencies
        cases = [
            [{"id": "A", "dependsOn": []}, {"id": "A", "dependsOn": []}],
            [{"id": "A", "dependsOn": ["missing"]}],
            [{"id": "A", "dependsOn": ["A"]}],
            [{"id": "A", "dependsOn": ["B"]}, {"id": "B", "dependsOn": ["A"]}],
        ]
        for tasks in cases:
            with self.subTest(tasks=tasks), self.assertRaises(ValueError):
                validate_dependencies(tasks)

    def test_checkpoint_graph_rejects_malformed_input(self):
        from autopilot.checkpoint import validate_dependencies
        cases = [
            None,
            {},
            [None],
            [{"id": "", "dependsOn": []}],
            [{"id": "A", "dependsOn": "B"}],
            [{"id": "A", "dependsOn": [None]}],
            [{"id": "A", "dependsOn": ["B", "B"]}, {"id": "B", "dependsOn": []}],
            [{"id": [], "dependsOn": []}],
        ]
        for tasks in cases:
            with self.subTest(tasks=tasks), self.assertRaises(ValueError):
                validate_dependencies(tasks)

    def test_checkpoint_semantics(self):
        from autopilot.checkpoint import validate_checkpoint
        valid = {"tasks": [
            {"id": "A", "dependsOn": [], "state": "DONE",
             "acceptance": ["test succeeds", "commit exists"],
             "evidence": ["CI green", "commit SHA"]},
            {"id": "B", "dependsOn": ["A"], "state": "READY",
             "acceptance": ["run checks"], "evidence": []},
        ]}
        self.assertTrue(validate_checkpoint(valid))

    def test_checkpoint_semantics_rejects_unproven_done(self):
        from autopilot.checkpoint import validate_checkpoint
        cases = [
            {"tasks": [{"id": "A", "dependsOn": [], "state": "DONE",
                        "acceptance": ["a", "b"], "evidence": ["only a"]}]},
            {"tasks": [{"id": "A", "dependsOn": [], "state": "DONE",
                        "acceptance": ["a"], "evidence": []}]},
            {"tasks": [{"id": "A", "dependsOn": [], "state": "INVALID",
                        "acceptance": ["a"], "evidence": []}]},
            {"tasks": [{"id": "A", "dependsOn": [], "state": "READY",
                        "acceptance": [], "evidence": []}]},
            {"tasks": [{"id": "A", "dependsOn": [], "state": "READY",
                        "acceptance": ["a"], "evidence": [None]}]},
        ]
        for item in cases:
            with self.subTest(item=item), self.assertRaises(ValueError):
                validate_checkpoint(item)

    def test_checkpoint_semantics_rejects_malformed_states_and_dependencies(self):
        from autopilot.checkpoint import validate_checkpoint
        cases = [
            {"tasks": [{"id": "A", "dependsOn": [], "state": [],
                        "acceptance": ["test"], "evidence": []}]},
            {"tasks": [{"id": "A", "dependsOn": [], "state": "DONE",
                        "acceptance": ["first", "second"],
                        "evidence": ["same", "same"]}]},
            {"tasks": [
                {"id": "A", "dependsOn": [], "state": "READY",
                 "acceptance": ["finish A"], "evidence": []},
                {"id": "B", "dependsOn": ["A"], "state": "DONE",
                 "acceptance": ["finish B"], "evidence": ["B evidence"]},
            ]},
        ]
        for item in cases:
            with self.subTest(item=item), self.assertRaises(ValueError):
                validate_checkpoint(item)

    def test_checkpoint_semantics_rejects_multiple_active_tasks(self):
        from autopilot.checkpoint import validate_checkpoint
        checkpoint = {"tasks": [
            {"id": "A", "dependsOn": [], "state": "ACTIVE",
             "acceptance": ["finish A"], "evidence": []},
            {"id": "B", "dependsOn": [], "state": "ACTIVE",
             "acceptance": ["finish B"], "evidence": []},
        ]}
        with self.assertRaises(ValueError):
            validate_checkpoint(checkpoint)

    def test_checkpoint_semantics_rejects_done_dep_without_state(self):
        from autopilot.checkpoint import validate_checkpoint
        checkpoint = {"tasks": [
            {"id": "A", "dependsOn": [], "acceptance": ["finish A"], "evidence": []},
            {"id": "B", "dependsOn": ["A"], "state": "DONE",
             "acceptance": ["finish B"], "evidence": ["verified"]},
        ]}
        with self.assertRaises(ValueError):
            validate_checkpoint(checkpoint)

    def test_automation_schema_contract(self):
        schema = json.loads((REFS / "automation.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(
            set(schema["required"]),
            {"repository", "branch", "task", "checkpoint", "scheduleAuthorized"},
        )
        self.assertEqual(schema["properties"]["scheduleAuthorized"]["const"], True)
        self.assertEqual(schema["anyOf"], [{"required":["targetUnits"]},{"required":["durationMinutes"]}])
        self.assertEqual(schema["properties"]["durationMinutes"]["minimum"], 1)
        self.assertEqual(schema["properties"]["durationMinutes"]["maximum"], 1440)
        self.assertEqual(schema["properties"]["targetUnits"]["default"], 24)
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



class ResumeQueueTests(unittest.TestCase):
    def setUp(self):
        self.head = "a" * 40
        self.checkpoint = {
            "version": 1, "repository": "a/b", "branch": "feature",
            "head": self.head, "checkpointRevision": 0,
            "tasks": [
                {"id": "A", "state": "DONE", "dependsOn": [],
                 "acceptance": ["verified"], "evidence": ["commit"],
                 "operationKey": "a/b:feature:A", "commitSha": "b" * 40},
                {"id": "B", "state": "READY", "dependsOn": ["A"],
                 "acceptance": ["work"], "evidence": [],
                 "operationKey": "a/b:feature:B", "attempts": 0},
            ],
            "adaptation": {
                "target": 13, "verifiedUnits": 13, "regressions": 0,
                "interventions": 0, "overloaded": False,
                "externalFailure": False, "nextTarget": 14,
                "reason": "success",
            },
        }

    def test_resume_selects_ready_task_and_restores_target(self):
        from autopilot.checkpoint import plan_resume, restored_target
        self.assertEqual(restored_target(self.checkpoint), 14)
        self.assertEqual(plan_resume(self.checkpoint, self.head)["action"], "EXECUTE")
        self.assertEqual(plan_resume(self.checkpoint, self.head)["taskId"], "B")

    def test_resume_requires_remote_check_for_active(self):
        from autopilot.checkpoint import plan_resume
        self.checkpoint["tasks"][1]["state"] = "ACTIVE"
        self.assertEqual(plan_resume(self.checkpoint, self.head)["action"], "RECONCILE_ACTIVE")

    def test_resume_prioritizes_verification(self):
        from autopilot.checkpoint import plan_resume
        self.checkpoint["tasks"][1]["state"] = "VERIFY"
        self.assertEqual(plan_resume(self.checkpoint, self.head)["action"], "VERIFY_REMOTE")

    def test_resume_deduplicates_confirmed_operation_without_marking_done(self):
        from autopilot.checkpoint import plan_resume
        decision = plan_resume(self.checkpoint, self.head, confirmed_operations={"a/b:feature:B"})
        self.assertEqual(decision["action"], "VERIFY_EXISTING")
        self.assertEqual(self.checkpoint["tasks"][1]["state"], "READY")

    def test_resume_reconciles_changed_head_before_write(self):
        from autopilot.checkpoint import plan_resume
        self.assertEqual(plan_resume(self.checkpoint, "f" * 40)["action"], "RECONCILE_HEAD")

    def test_completed_queue_is_not_replayed(self):
        from autopilot.checkpoint import plan_resume
        self.checkpoint["tasks"][1].update(
            state="DONE", evidence=["verified"], commitSha="c" * 40)
        self.assertEqual(plan_resume(self.checkpoint, self.head)["action"], "COMPLETE")

    def test_version_one_checkpoint_without_new_fields_still_works(self):
        from autopilot.checkpoint import plan_resume, restored_target
        legacy = {"tasks": [{"id": "old", "dependsOn": [],
                   "state": "READY", "acceptance": ["done"], "evidence": []}]}
        self.assertEqual(plan_resume(legacy)["action"], "EXECUTE")
        self.assertEqual(restored_target(legacy), 24)

    def test_revision_guard_is_monotonic_and_does_not_mutate_input(self):
        from autopilot.checkpoint import advance_revision
        new = advance_revision(self.checkpoint, expected_revision=0)
        self.assertEqual(new["checkpointRevision"], 1)
        self.assertEqual(self.checkpoint["checkpointRevision"], 0)
        with self.assertRaises(ValueError):
            advance_revision(new, expected_revision=0)

    def test_checkpoint_rejects_replayed_operation_keys(self):
        from autopilot.checkpoint import validate_checkpoint
        self.checkpoint["tasks"][1]["operationKey"] = "a/b:feature:A"
        with self.assertRaises(ValueError):
            validate_checkpoint(self.checkpoint)

    def test_checkpoint_rejects_invalid_resume_metadata(self):
        from autopilot.checkpoint import validate_checkpoint
        for field, value in [("checkpointRevision", -1),
                             ("checkpointRevision", True)]:
            bad = {**self.checkpoint, field: value}
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_checkpoint(bad)
        for field, value in [("attempts", -1), ("attempts", True),
                             ("commitSha", "invalid"), ("operationKey", "")]:
            bad = json.loads(json.dumps(self.checkpoint))
            bad["tasks"][1][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_checkpoint(bad)
        bad = {**self.checkpoint, "adaptation": None}
        with self.assertRaises(ValueError):
            validate_checkpoint(bad)

    def test_file_checkpoint_round_trip_and_target_persistence(self):
        import tempfile
        from autopilot.checkpoint import save_checkpoint_file, load_checkpoint_file, advance_revision
        with tempfile.TemporaryDirectory() as root:
            file_path = Path(root) / "checkpoint.json"
            save_checkpoint_file(self.checkpoint, file_path)
            recovered = load_checkpoint_file(file_path)
            self.assertEqual(recovered["adaptation"]["nextTarget"], 14)
            self.assertEqual(recovered["checkpointRevision"], 0)
            next_snapshot = advance_revision(recovered, expected_revision=0)
            save_checkpoint_file(next_snapshot, file_path, expected_revision=0)
            self.assertEqual(load_checkpoint_file(file_path)["checkpointRevision"], 1)

    def test_file_checkpoint_stale_revision_is_rejected(self):
        import tempfile
        from autopilot.checkpoint import save_checkpoint_file, advance_revision
        with tempfile.TemporaryDirectory() as root:
            file_path = Path(root) / "checkpoint.json"
            save_checkpoint_file(self.checkpoint, file_path)
            newer = advance_revision(self.checkpoint, 0)
            save_checkpoint_file(newer, file_path, expected_revision=0)
            with self.assertRaises(ValueError):
                save_checkpoint_file(newer, file_path, expected_revision=0)

    def test_checkpoint_schema_contains_optional_resume_fields(self):
        schema = json.loads((REFS / "checkpoint.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["checkpointRevision"]["minimum"], 0)
        task = schema["properties"]["tasks"]["items"]["properties"]
        self.assertEqual(task["operationKey"]["minLength"], 1)
        self.assertEqual(task["attempts"]["minimum"], 0)
        pattern = task["commitSha"]["pattern"]
        self.assertIsNotNone(re.search(pattern, "a" * 40))
        for invalid in ("a" * 40 + "\n", "A" * 40, "a" * 39, "a" * 41):
            with self.subTest(invalid=invalid):
                self.assertIsNone(re.search(pattern, invalid))


class ScheduledBootstrapPackageTests(unittest.TestCase):
    def test_scheduled_bootstrap_discoverability_and_no_activation_claim(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        guide = (REFS / "scheduled-bootstrap.md").read_text(encoding="utf-8")
        for source in (skill, guide, (REFS / "automation.md").read_text(encoding="utf-8"),
                       (ROOT.parent / "CUSTOM_INSTRUCTIONS.md").read_text(encoding="utf-8"),
                       (ROOT.parent / "BOOTSTRAP.md").read_text(encoding="utf-8")):
            self.assertIn("DIRECT_GITHUB", source)
        self.assertIn("references/scheduled-bootstrap.md", skill)
        self.assertIn("INITIALIZATION_NOT_ADVANCED", guide)
        self.assertIn("Nie zakończ na odczycie instrukcji", guide)
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        description = manifest["extensions"]["com.openai"]["interface"]["longDescription"]
        self.assertIn("GitHub-first", description)
        self.assertIn("nie gwarantuje natywnego", description)


class LiveStatusPackageTests(unittest.TestCase):
    def test_live_status_rules_are_packaged(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        guide = (REFS / "reporting.md").read_text(encoding="utf-8")
        for source in (skill, guide):
            self.assertIn("LIVE-STATUS-0.39.3", source)
            self.assertIn("15–20 sekund", source)
            self.assertIn("przed istotną operacją", source)
            self.assertIn("po jej wyniku", source) if source is skill else self.assertIn("po faktycznym wyniku", source)
        for icon in ("🤖", "🔎", "📝", "💾", "🧪", "✅", "⚠️", "🔄", "🎧", "🌐"):
            self.assertIn(icon, guide)
        self.assertIn("Nie używaj odpowiedzi końcowej jako kanału postępu", guide)
        self.assertIn("Nie ma gwarancji odświeżenia", guide)



class PatchReliabilityPackageTests(unittest.TestCase):
    def test_skill_version_matches_manifest(self):
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("# AutoPilot " + manifest["version"], skill.splitlines())

    def test_retry_and_checkpoint_rules_are_packaged(self):
        skill = (ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        recovery = (REFS / "recovery.md").read_text(encoding="utf-8")
        schedule = (REFS / "scheduled-bootstrap.md").read_text(encoding="utf-8")
        checkpoint = (REFS / "checkpoint.md").read_text(encoding="utf-8")
        self.assertIn("RETRY-0.39.4", skill)
        for token in ("operation_retry", "RECONCILE_WRITE", "WAIT_RETRY_AFTER", "CHANGE_STRATEGY"):
            self.assertIn(token, recovery)
        self.assertIn("WORK_VERIFIED", schedule)
        self.assertIn("operation_retry", schedule)
        for token in ("startedAt", "deadlineAt", "lastObservedAt", "save_checkpoint_file"):
            self.assertIn(token, checkpoint)

if __name__ == "__main__":
    unittest.main()


class ClockBudgetPackageTests(unittest.TestCase):
    def test_default_clock_and_budget_policy_packaged(self):
        skill=(ROOT / "skills/github-batch-operator/SKILL.md").read_text(encoding="utf-8")
        for path in ("default-profile.md", "reporting.md", "initialization.md", "scheduled-bootstrap.md"):
            with self.subTest(path=path):
                text=(REFS / path).read_text(encoding="utf-8")
                self.assertIn("CLOCK-PREFIX-V2",text)
                self.assertIn("TIME_UNKNOWN",text)
        for path in ("default-profile.md", "time-budget.md", "continuity.md", "scheduled-bootstrap.md"):
            with self.subTest(path=path):
                text=(REFS / path).read_text(encoding="utf-8")
                self.assertIn("DEFAULT-TIME-45-V2",text)
                self.assertIn("2700 s",text)
                self.assertIn("480 s",text)
        self.assertIn("CLOCK-PREFIX-V2",skill)
        self.assertIn("DEFAULT-TIME-45-V2",skill)


class InteractiveLivenessContractTests(unittest.TestCase):
    def test_interactive_policy_consistent(self):
        a=json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        b=json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        for interface in (a["extensions"]["com.openai"]["interface"], b["interface"]):
            for token in ("INTERACTIVE-LIVENESS-V1","PAUSE-HEARTBEAT-10-V1","WAIT_INTENT","[WAIT]","10 s","TIME_UNKNOWN"):
                self.assertIn(token, (REFS / "manifest-startup-profile.md").read_text(encoding="utf-8"))
        for path in (ROOT / "skills/github-batch-operator/SKILL.md", REFS / "host-execution-contract.md", REFS / "default-profile.md", REFS / "reporting.md", REFS / "scheduled-bootstrap.md", REFS / "automation.md"):
            self.assertIn("INTERACTIVE-LIVENESS-V1",path.read_text(encoding="utf-8"))


class TwoLinePolicyTests(unittest.TestCase):
    def test_manifest_and_contract_channel_split(self):
        a=json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        b=json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
        for i in (a["extensions"]["com.openai"]["interface"],b["interface"]):
            for token in ("TWO-LINE-TELEMETRY-V1","VERBOSE wyłącznie","DEBUG wyłącznie","[WAIT_INTENT]"):
                self.assertIn(token,(REFS / "manifest-startup-profile.md").read_text(encoding="utf-8"))
        for path in (ROOT / "skills/github-batch-operator/SKILL.md",REFS/"host-execution-contract.md",REFS/"reporting.md",REFS/"default-profile.md",REFS/"automation.md"):
            self.assertIn("TWO-LINE-TELEMETRY-V1",path.read_text(encoding="utf-8"))


class FastBootPackageTests(unittest.TestCase):
    def test_fast_boot_policy_is_consistent_across_core_entrypoints(self):
        for path in (ROOT / "skills/github-batch-operator/SKILL.md",
                     REFS / "host-execution-contract.md", REFS / "initialization.md",
                     REFS / "integrations.md", REFS / "scheduled-bootstrap.md",
                     REFS / "default-profile.md", ROOT.parent / "BOOTSTRAP.md",
                     ROOT.parent / "CUSTOM_INSTRUCTIONS.md"):
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertIn("FAST-BOOT-V1", text)
                self.assertIn("LAZY-LOADING-V1", text)
        a = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertIn("FAST-BOOT-V1", a["extensions"]["com.openai"]["interface"]["longDescription"])


class LivenessRecoveryPackageTests(unittest.TestCase):
    def test_recovery_contract_and_profile_remain_consistent(self):
        for path in (ROOT / "skills/github-batch-operator/SKILL.md",
                     REFS / "host-execution-contract.md", REFS / "initialization.md",
                     REFS / "recovery.md", REFS / "watchdog.md",
                     REFS / "context-selection.md", REFS / "scheduled-bootstrap.md"):
            with self.subTest(path=path):
                self.assertIn("LIVENESS-RECOVERY-V2",path.read_text(encoding="utf-8"))
        contract=(REFS / "host-execution-contract.md").read_text(encoding="utf-8")
        for marker in ("DIRECT-FALLBACK","CIRCUIT-BREAKER","CONTEXT-COMPACTOR","LIVE-STREAM",
                       "Retry-After","pełny checkpoint","DEFAULT-PROFILE-V2"):
            self.assertIn(marker,contract)


class LivenessContinuityPackageTests(unittest.TestCase):
    def test_continuity_policy_preserves_original_guards(self):
        for path in (ROOT / "skills/github-batch-operator/SKILL.md",
                     REFS / "host-execution-contract.md", REFS / "default-profile.md",
                     REFS / "continuity.md", REFS / "verification.md", REFS / "benchmark.md"):
            with self.subTest(path=path):
                self.assertIn("LIVENESS-CONTINUITY-V3",path.read_text(encoding="utf-8"))
        contract=(REFS / "host-execution-contract.md").read_text(encoding="utf-8")
        for marker in ("FINAL-GATE","MICRO-BATCH","AUTO-RECOVERY","ADAPTIVE-REASONING",
                       "NONBLOCKING-CI","PERFORMANCE-PROFILER","LIVENESS-RECOVERY-V2",
                       "FAST-BOOT-V1","DEFAULT-PROFILE-V2"):
            self.assertIn(marker,contract)
