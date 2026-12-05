import copy
import hashlib
import unittest
from unittest.mock import patch
from autopilot.native_pgo_compare import TRAINING,EVALUATION,PROFILE_FLAGS
from autopilot.native_pgo_evidence import validate_pgo,NAMES,BACKENDS,PGO_FLAGS
from autopilot.native_compare import benchmark_frame,summarize


class PGOEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.artifacts={k:{"bytes":20,"sha256":"a"*64} for k in NAMES}
        self.profiles=[{"path":"x.gcda","bytes":5,"sha256":"b"*64}]
        rows=[]
        for n,u,w in EVALUATION:
            groups={k:summarize([100]*11) for k in BACKENDS}
            rows.append({"requests":n,"unique":u,"pathPayloadBytes":w,
                         "inputBytes":len(benchmark_frame(n,u,w,11)),
                         "iterationsPerKernelSample":max(2,min(200,1000//n)),
                         "equivalent":True,"endToEnd":copy.deepcopy(groups),"kernel":groups})
        self.report={"schema":"AP112-PGO-1","observation":"SYNTHETIC","sourceSha":"c"*40,
                     "architecture":"x86_64","productionEnabled":False,"hostSpeedup":None,
                     "builds":{k:{**v,"buildNs":500,"flags":PGO_FLAGS if k=="pgo" else list(PROFILE_FLAGS[k])}
                               for k,v in self.artifacts.items()},
                     "trainingBuild":{"bytes":21,"sha256":"d"*64,"buildNs":300},
                     "profileInventory":self.profiles,"differentialCasesPerBackend":2,
                     "training":[{"workload":list(w),"iterations":50,
                                  "inputSha256":hashlib.sha256(benchmark_frame(*w,1)).hexdigest()}
                                 for w in TRAINING],"reports":rows}

    def validate(self,r):
        with patch("autopilot.native_pgo_evidence.fixtures",return_value=[b"a",b"b"]):
            validate_pgo(r,source_sha="c"*40,architecture="x86_64",artifacts=self.artifacts,
                         profiles=self.profiles,repeats=11)

    def test_exact_report(self):
        self.validate(self.report)

    def test_reject_tampered_measurements_and_scope(self):
        edits=[lambda r:r["reports"][0]["kernel"]["pgo"].update(medianNs=99),
               lambda r:r["reports"][1]["endToEnd"].pop("o2"),
               lambda r:r["builds"]["pgo"].update(sha256="e"*64),
               lambda r:r["builds"]["lto"].update(flags=["-O3"]),
               lambda r:r["training"][0].update(inputSha256="e"*64),
               lambda r:r.update(productionEnabled=True),
               lambda r:r.update(hostSpeedup=1.5),
               lambda r:r.update(architecture="aarch64")]
        for edit in edits:
            r=copy.deepcopy(self.report)
            edit(r)
            with self.assertRaises(ValueError):
                self.validate(r)
