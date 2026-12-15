"""The closure overlay must preserve every canonical 0.43 task and dependency."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "docs" / "development"


class Close043PlanTests(unittest.TestCase):
    def test_exact_coverage_and_acyclic_serial_dependencies(self):
        plan = json.loads((ROOT / "CLOSE_043_20261214.json").read_text(encoding="utf-8"))
        canonical = json.loads((ROOT / "UNIFIED_ROADMAP_039_040.json").read_text(encoding="utf-8"))
        expected = {t["id"]: t for g in canonical["groups"]
                    if g["version"].startswith("0.43.") for t in g["tasks"]}
        self.assertEqual(plan["target"], "0.43.10")
        self.assertEqual(plan["mode"], "PLANNING_ONLY")
        self.assertTrue(plan["canonicalStatusesUnchanged"])
        self.assertEqual([l["lane"] for l in plan["lanes"]], list("ABC"))
        packages = {}
        owner = {}
        for lane in plan["lanes"]:
            self.assertEqual(len(lane["packages"]), 10)
            previous = None
            for i, p in enumerate(lane["packages"], 1):
                self.assertEqual(p["id"], f'43-{lane["lane"]}{i:02d}')
                self.assertNotIn(p["id"], packages)
                packages[p["id"]] = p
                if previous is not None:
                    self.assertIn(previous, p["dependsOn"])
                previous = p["id"]
                for ap in p["apIds"]:
                    self.assertNotIn(ap, owner)
                    owner[ap] = p["id"]
        self.assertEqual(set(owner), set(expected))
        self.assertEqual(len(owner), 60)
        self.assertEqual(len(packages), 30)
        for ap, task in expected.items():
            package = packages[owner[ap]]
            for dep in task["depends"]:
                if dep not in owner:
                    self.assertIn(dep, package["externalApDependencies"])
                elif owner[dep] != owner[ap]:
                    self.assertIn(owner[dep], package["dependsOn"])
        done = set()
        while len(done) < len(packages):
            ready = {k for k, p in packages.items()
                     if k not in done and set(p["dependsOn"]) <= done}
            self.assertTrue(ready, "Unresolved or cyclic package dependencies")
            done.update(ready)
