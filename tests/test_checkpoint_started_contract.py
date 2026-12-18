"""A local checkpoint preserves what already-started work was meant to verify."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from autopilot.checkpoint import load_checkpoint_file, save_checkpoint_file


def prior(name):
    return {"id":name,"state":"DONE","dependsOn":[],
            "acceptance":["check local fixture"],"evidence":["verified "+name]}


class CheckpointStartedContractTest(unittest.TestCase):
    def test_dependency_order_is_not_identity_but_replacing_a_prerequisite_is(self):
        started = {"id":"working","state":"ACTIVE","dependsOn":["one","two"],
                   "acceptance":["scope one","scope two"],"evidence":[],
                   "attempts":1,"operationKey":"local-fixture-attempt"}
        cold = {"id":"later","state":"READY","dependsOn":["one"],
                "acceptance":["unstarted check"],"evidence":[]}
        base = {"version":1,"repository":"example/project","branch":"fixture",
                "head":"a"*40,"checkpointRevision":0,
                "tasks":[prior("one"),prior("two"),prior("three"),started,cold]}
        with TemporaryDirectory() as work:
            path=Path(work)/"state.json"
            save_checkpoint_file(base,path)
            saved=path.read_bytes()
            for field,value,error in (
                ("dependsOn",["one","three"],"Started task dependencies cannot change"),
                ("acceptance",["scope one","different scope"],"Started task acceptance cannot change"),
            ):
                with self.subTest(field=field):
                    proposed=deepcopy(base)
                    proposed["checkpointRevision"]=1
                    proposed["tasks"][3][field]=value
                    with self.assertRaisesRegex(ValueError,error):
                        save_checkpoint_file(proposed,path,expected_revision=0)
                    self.assertEqual(path.read_bytes(),saved)
                    self.assertEqual(load_checkpoint_file(path),base)
            proposed=deepcopy(base)
            proposed["checkpointRevision"]=1
            proposed["tasks"][3]["dependsOn"]=["two","one"]
            proposed["tasks"][4]["dependsOn"]=["three"]
            save_checkpoint_file(proposed,path,expected_revision=0)
            self.assertEqual(load_checkpoint_file(path),proposed)
