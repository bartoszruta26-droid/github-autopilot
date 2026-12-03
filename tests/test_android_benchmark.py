import unittest
from autopilot.android_benchmark import analyze_android, METRICS

def row(pair,mode,**kw):
    return dict(dict(pair=str(pair),mode=mode,host="ANDROID",observation="SYNTHETIC",
                     baseHead="a"*40,model="model",pluginVersion="0.39.5-5",
                     deviceClass="device",protocol="p",scope="scope",
                     branch=f"test/{pair}/{mode}",sessionId=f"s{pair}{mode}",
                     evidenceRef=f"ref{pair}{mode}",termination="COMPLETE",
                     **dict.fromkeys(METRICS,1)),**kw)
def rows():
    return [row(i,m) for i in range(3) for m in ("FULL","MOBILE")]

class AndroidBenchmarkTests(unittest.TestCase):
    def test_synthetic_never_host_ready(self):
        r=analyze_android(rows());self.assertEqual(r["matchedPairs"],3)
        self.assertFalse(r["hostEvidenceReady"]);self.assertFalse(r["androidFixConfirmed"])
    def test_host_gate_not_causal_proof(self):
        r=analyze_android([dict(x,observation="HOST") for x in rows()])
        self.assertTrue(r["hostEvidenceReady"]);self.assertIsNone(r["provenSpeedup"])
    def test_missing_stall_measurement(self):
        data=[dict(x,observation="HOST") for x in rows()];data[0]["uiStallMs"]=None
        r=analyze_android(data);self.assertEqual(r["metrics"]["uiStallMs"]["pairs"],2)
        self.assertFalse(r["hostEvidenceReady"])
    def test_paired_median(self):
        data=rows();data[1]["elapsedSeconds"]=3
        self.assertEqual(analyze_android(data)["metrics"]["elapsedSeconds"]["medianDelta"],0)
    def test_context_mismatch(self):
        for k in ("baseHead","model","pluginVersion","deviceClass","protocol","scope"):
            data=rows();data[1][k]="b"*40 if k=="baseHead" else "HOST" if k=="observation" else "other"
            with self.subTest(k=k):self.assertEqual(analyze_android(data)["matchedPairs"],2)
    def test_mixed_host_and_synthetic_rejected(self):
        data=rows();data[0]["observation"]="HOST"
        with self.assertRaises(ValueError):analyze_android(data)
    def test_same_branch_not_independent(self):
        data=rows();data[1]["branch"]=data[0]["branch"]
        self.assertEqual(analyze_android(data)["excluded"],{"NOT_INDEPENDENT":1})
    def test_mismatch_termination(self):
        data=rows();data[1]["termination"]="TIME_END"
        self.assertEqual(analyze_android(data)["matchedPairs"],2)
    def test_incomplete_pair(self):
        self.assertEqual(analyze_android(rows()[:-1])["excluded"],{"INCOMPLETE_PAIR":1})
    def test_duplicate_session_or_receipt(self):
        for k in ("sessionId","evidenceRef"):
            data=rows();data[1][k]=data[0][k]
            with self.assertRaises(ValueError):analyze_android(data)
    def test_duplicate_mode(self):
        data=rows();data[1]["mode"]="FULL"
        with self.assertRaises(ValueError):analyze_android(data)
    def test_invalid_metric(self):
        for v in (True,-1,1.5):
            with self.assertRaises(ValueError):analyze_android([row(0,"FULL",uiStalls=v)])
    def test_wrong_host(self):
        with self.assertRaises(ValueError):analyze_android([row(0,"FULL",host="WEB")])
    def test_no_private_identifiers(self):
        s=str(analyze_android(rows()))
        for v in ("test/0/FULL","ref0FULL","device","scope"):self.assertNotIn(v,s)
    def test_mixed_version_between_pairs_not_ready(self):
        data=[dict(x,observation="HOST") for x in rows()]
        for x in data[:2]:x["pluginVersion"]="0.39.5-4"
        self.assertFalse(analyze_android(data)["hostEvidenceReady"])
