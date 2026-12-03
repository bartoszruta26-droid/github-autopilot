import unittest
from autopilot.continuity import decide_run
from autopilot.project_rules import resolve_rules
from autopilot.operation_guard import preflight, verify_write

SHA="a"*40
NEW="b"*40
BLOB="c"*40
def task(key,state="READY",deps=()):
    return dict(id=key,state=state,dependsOn=list(deps),acceptance=["verified"],
                evidence=["source"] if state=="DONE" else [])
def cp(*tasks):
    return dict(repository="o/r",branch="work",head=SHA,tasks=list(tasks))
def entry(path,mode="100644",kind="blob"):
    return dict(path=path,type=kind,mode=mode,sha=BLOB)
class ContinuityTests(unittest.TestCase):
    def pick(self,*tasks,**kw):
        return decide_run(cp(*tasks),**{"observed_head":SHA,**kw})
    def test_two_of_24_continues(self):
        p=self.pick(task("a","DONE"),task("b","DONE"),task("c"),verified_ids=["a","b"])
        self.assertEqual((p["action"],p["verifiedUnits"],p["targetUnits"]),("EXECUTE",2,24))
        self.assertFalse(p["terminal"])
    def test_goal_not_cap(self):
        rows=[task(str(i),"DONE") for i in range(24)]
        p=self.pick(*rows,task("next"),verified_ids=[str(i) for i in range(24)])
        self.assertEqual(p["action"],"EXECUTE")
        self.assertTrue(p["targetReached"])
    def test_explicit_limit(self):
        self.assertEqual(self.pick(task("a","DONE"),task("b"),verified_ids=["a"],hard_limit=1)["action"],"BATCH_END")
    def test_unverified_units_rejected(self):
        for ids in (["a"],["missing"],["a","a"]):
            with self.subTest(ids=ids),self.assertRaises(ValueError):
                self.pick(task("a"),verified_ids=ids)
    def test_current_goal_done_not_entire_scope(self):
        self.assertEqual(self.pick(task("a","DONE"))["action"],"PLAN_NEXT_GOAL")
    def test_exhausted_scope(self):
        self.assertEqual(self.pick(task("a","DONE"),scope_exhausted=True)["action"],"COMPLETE")
    def test_blocked_task_not_end_if_independent_scope_remains(self):
        self.assertEqual(self.pick(task("a","BLOCKED"))["action"],"PLAN_NEXT_GOAL")
    def test_blocked_scope_requires_evidence(self):
        self.assertEqual(self.pick(task("a","BLOCKED"),scope_exhausted=True)["action"],"REVIEW_BLOCKERS")
        self.assertEqual(self.pick(task("a","BLOCKED"),scope_exhausted=True,blocker_evidence="no authorized alternative")["action"],"BLOCKED")
    def test_active_recovery_before_explicit_cap(self):
        p=self.pick(task("a","DONE"),task("b","ACTIVE"),verified_ids=["a"],hard_limit=1)
        self.assertEqual(p["action"],"RECONCILE_ACTIVE")
    def test_pending_ci_not_terminal(self):
        self.assertFalse(self.pick(task("a","VERIFY"))["terminal"])
    def test_host_limit_requires_observation(self):
        with self.assertRaises(ValueError):
            self.pick(task("a"),stop_reason="HOST_LIMIT")
        self.assertEqual(self.pick(task("a"),stop_reason="HOST_LIMIT",stop_evidence="observed host error")["action"],"HOST_LIMIT")
    def test_invalid_budget_values(self):
        for kw in (dict(target=True),dict(hard_limit=0),dict(scope_exhausted=1)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.pick(task("a"),**kw)

class RulesTests(unittest.TestCase):
    def resolve(self,paths,entries,**kw):
        return resolve_rules("o/r",SHA,paths,entries,**kw)
    def test_root_and_nested_only(self):
        p=self.resolve(["src/a/b.py"],[entry("AGENTS.md"),entry("src/AGENTS.md"),entry("src/a/AGENTS.md"),entry("other/AGENTS.md")])
        self.assertEqual([x["path"] for x in p["rules"]],["AGENTS.md","src/AGENTS.md","src/a/AGENTS.md"])
    def test_root_cline_and_contributing(self):
        p=self.resolve(["a.py"],[entry(".clinerules","040000","tree"),entry(".clinerules/style.md"),entry("CONTRIBUTING.md"),entry("AGENTS.md")])
        self.assertEqual(set(x["path"] for x in p["rules"]),{"AGENTS.md",".clinerules/style.md","CONTRIBUTING.md"})
    def test_no_symlink_rule(self):
        p=self.resolve(["a.py"],[entry("AGENTS.md","120000")])
        self.assertFalse(p["complete"])
        self.assertEqual(p["rules"],[])
    def test_truncated_is_incomplete(self):
        self.assertFalse(self.resolve(["a.py"],[],truncated=True)["complete"])
    def test_multiple_targets_dedupe(self):
        p=self.resolve(["src/a.py","src/b.py"],[entry("src/AGENTS.md")])
        self.assertEqual(len(p["rules"]),1)
    def test_duplicate_and_unsafe_rejected(self):
        for entries in ([entry("AGENTS.md"),entry("AGENTS.md")],[entry("../AGENTS.md")]):
            with self.subTest(entries=entries),self.assertRaises(ValueError):
                self.resolve(["a.py"],entries)

class GateTests(unittest.TestCase):
    def pre(self,**kw):
        return preflight(**{"repository":"o/r","branch":"work","planned_head":SHA,"observed_head":SHA,
            "authorized":True,"mode":"ACT","allowed_paths":["src"],"changed_paths":["src/a.py"],
            "rules_reviewed":True,**kw})
    def post(self,**kw):
        return verify_write(**{"commit_sha":NEW,"observed_commit":NEW,"content_match":True,
            "diff_in_scope":True,"tests_required":True,"ci_head":NEW,"ci_status":"success",**kw})
    def test_preflight_valid(self):
        self.assertTrue(self.pre()["ready"])
    def test_preflight_outside_scope(self):
        self.assertFalse(self.pre(changed_paths=["src2/a.py"])["ready"])
    def test_preflight_read_only(self):
        self.assertFalse(self.pre(mode="PLAN")["ready"])
    def test_preflight_rules_not_reviewed(self):
        self.assertFalse(self.pre(rules_reviewed=False)["ready"])
    def test_preflight_changed_head(self):
        self.assertFalse(self.pre(observed_head=NEW)["ready"])
    def test_preflight_no_authorization(self):
        self.assertFalse(self.pre(authorized=False)["ready"])
    def test_post_success(self):
        self.assertTrue(self.post()["verified"])
    def test_post_wrong_sha(self):
        self.assertFalse(self.post(ci_head=SHA)["verified"])
    def test_post_pending_ci(self):
        self.assertFalse(self.post(ci_status="pending")["verified"])
    def test_post_content_or_scope_mismatch(self):
        self.assertFalse(self.post(content_match=False)["verified"])
        self.assertFalse(self.post(diff_in_scope=False)["verified"])
    def test_post_no_required_tests(self):
        self.assertTrue(self.post(tests_required=False,ci_head=None,ci_status=None)["verified"])
    def test_invalid_boolean_not_accepted(self):
        with self.assertRaises(ValueError):
            self.pre(authorized=1)
        with self.assertRaises(ValueError):
            self.post(content_match=1)


class RuleTreeIntegrityTests(unittest.TestCase):
    def resolve(self, entries, paths=("src/a.py",), **kwargs):
        return resolve_rules("o/r", SHA, paths, entries, **kwargs)

    def test_plain_clinerules_file_remains_supported(self):
        result = self.resolve([entry(".clinerules")])
        self.assertTrue(result["complete"])
        self.assertEqual([x["path"] for x in result["rules"]], [".clinerules"])

    def test_symlink_ancestor_cannot_supply_nested_rules(self):
        for rows in ([entry("src", "120000"), entry("src/AGENTS.md")],
                     [entry("src/AGENTS.md"), entry("src", "120000")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.resolve(rows)

    def test_regular_file_ancestor_cannot_supply_nested_rules(self):
        for rows in ([entry(".clinerules"), entry(".clinerules/style.md")],
                     [entry(".clinerules/style.md"), entry(".clinerules")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.resolve(rows)

    def test_submodule_ancestor_cannot_supply_nested_rules(self):
        for rows in ([entry("src", "160000", "commit"), entry("src/AGENTS.md")],
                     [entry("src/AGENTS.md"), entry("src", "160000", "commit")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.resolve(rows)

    def test_malformed_tree_mode_is_not_a_directory(self):
        with self.assertRaises(ValueError):
            self.resolve([entry("src", "100644", "tree"), entry("src/AGENTS.md")])

    def test_omitted_ancestor_in_partial_tree_remains_incomplete(self):
        result = self.resolve([entry("src/AGENTS.md")], truncated=True)
        self.assertFalse(result["complete"])
        self.assertEqual([x["path"] for x in result["rules"]], ["src/AGENTS.md"])

    def test_valid_directory_ancestor_preserves_rule_scope(self):
        result = self.resolve([entry("src", "040000", "tree"), entry("src/AGENTS.md")])
        self.assertTrue(result["complete"])
        self.assertEqual(result["rules"][0]["scope"], "src")
