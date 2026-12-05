import unittest
from autopilot.native_identity import canonicalize_frame, MAGIC, MAX_INPUT, MAX_ROWS

SHA=b"a"*40
def row(repo=b"Owner/Repo",sha=SHA,path=b"src/a.py"):
    return b"\t".join((repo,sha,path))+b"\n"

class NativeIdentityReferenceTests(unittest.TestCase):
    def test_stable_dedup_case_and_unicode(self):
        path="źródła/Łódź.py".encode()
        frame=MAGIC+row(path=path)+row(path=b"b")+row(repo=b"owner/repo",path=path)
        self.assertEqual(canonicalize_frame(frame),MAGIC+row(repo=b"owner/repo",path=path)+row(repo=b"owner/repo",path=b"b"))
        self.assertEqual(canonicalize_frame(MAGIC),MAGIC)

    def test_invalid_framing_identity_and_encoding(self):
        for frame in (b"APNC2\n",MAGIC+row()[:-1],MAGIC+b"\n",MAGIC+row(repo=b"../repo"),
                      MAGIC+row(sha=b"A"*40),MAGIC+row(path=b"a/../b"),MAGIC+row(path=b"x\x00"),
                      MAGIC+row(path=b"x\xff"),MAGIC+row(path=b"a\\b"),MAGIC+row(path=b"a\rb")):
            with self.subTest(frame=frame),self.assertRaises(ValueError):
                canonicalize_frame(frame)

    def test_resource_limits(self):
        with self.assertRaises(ValueError):
            canonicalize_frame(MAGIC+b"x"*MAX_INPUT)
        with self.assertRaises(ValueError):
            canonicalize_frame(MAGIC+row()*(MAX_ROWS+1))
        self.assertEqual(canonicalize_frame(MAGIC+row()*MAX_ROWS),MAGIC+row(repo=b"owner/repo"))

    def test_equal_function_memoized_variant_preserves_complete_wire_contract(self):
        from autopilot.native_identity import canonicalize_frame_memoized
        good=MAGIC+row()*9+row(repo=b"owner/repo")+row(path="Łódź.py".encode())
        self.assertEqual(canonicalize_frame_memoized(good),canonicalize_frame(good))
        for bad in (good+row(path=b"../x"),good+b"\n",MAGIC+row()*(MAX_ROWS+1)):
            for fn in (canonicalize_frame,canonicalize_frame_memoized):
                with self.subTest(fn=fn.__name__),self.assertRaises(ValueError):
                    fn(bad)

    def test_comparison_includes_optimized_python_not_just_uncached_oracle(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from autopilot.native_identity_check import benchmark
        # Fixture simulates the native response solely to exercise report shape.
        with patch("autopilot.native_identity_check.invoke",
                   side_effect=lambda binary,frame: SimpleNamespace(
                       returncode=0,stdout=canonicalize_frame(frame))):
            report=benchmark("fixture",9,3,3)
        self.assertEqual(set(report["timings"]),{"python","pythonMemoized","rustProcess"})
        self.assertTrue(report["equivalent"])
        self.assertGreater(report["rustVsMemoizedMedianRatio"],0)

    def test_native_review_uses_predeclared_median_tail_and_evidence_gates(self):
        from autopilot.native_identity_check import local_review
        def report(median=50,p95=70,samples=7,equivalent=True):
            return {"equivalent":equivalent,"timings":{
                "pythonMemoized":{"medianNs":100,"p95Ns":120,"samples":7},
                "rustProcess":{"medianNs":median,"p95Ns":p95,"samples":samples}}}
        self.assertEqual(local_review(report(),115),"REPEAT_LOCAL_EXPERIMENT")
        self.assertEqual(local_review(report(median=90,p95=100),115),"KEEP_PYTHON")
        self.assertEqual(local_review(report(p95=121),115),"KEEP_PYTHON")
        self.assertEqual(local_review(report(samples=6),115),"PARTIAL")
        self.assertEqual(local_review(report(equivalent=False),115),"PARTIAL")
        self.assertEqual(local_review(report(),114),"PARTIAL")

    def test_native_review_rejects_malformed_evidence_without_false_go(self):
        from autopilot.native_identity_check import local_review
        def report():
            return {"equivalent":True,"timings":{
                "pythonMemoized":{"samples":7,"medianNs":100,"p95Ns":120},
                "rustProcess":{"samples":7,"medianNs":50,"p95Ns":70}}}
        for key,value in (("samples",True),("samples",7.0),("medianNs",0),
                          ("medianNs",float("nan")),("p95Ns",float("inf")),
                          ("p95Ns",49),("medianNs",10**1000)):
            r=report()
            r["timings"]["rustProcess"][key]=value
            with self.subTest(key=key):
                self.assertEqual(local_review(r,115),"PARTIAL")
        for bad in (None,{},{"equivalent":True}, {"equivalent":True,"timings":{}}):
            self.assertEqual(local_review(bad,115),"PARTIAL")
        self.assertEqual(local_review(report(),115.0),"PARTIAL")

    def test_typed_codec_preserves_order_and_checks_canonical_response(self):
        from autopilot.native_identity import encode_identities, decode_canonical_identities
        a=("Owner/Repo","a"*40,"Łódź.py")
        b=("owner/repo","b"*40,"Łódź.py")
        frame=encode_identities(iter([a,b,a]))
        self.assertIn(b"Owner/Repo",frame)
        with self.assertRaises(ValueError):
            decode_canonical_identities(frame)
        self.assertEqual(decode_canonical_identities(canonicalize_frame(frame)),
                         (("owner/repo","a"*40,"Łódź.py"),b))
        self.assertEqual(decode_canonical_identities(encode_identities([])),())

    def test_typed_codec_rejects_bad_triples_and_bounds(self):
        from autopilot.native_identity import encode_identities, MAX_INPUT, MAX_ROWS
        good=("owner/repo","a"*40,"x")
        for row in (("owner/repo","a"*40),("owner/repo","a"*40,False),
                    ("owner/repo","a"*40,"a\nb"),("owner/repo","a"*40,"../x"),
                    ("owner/repo","a"*40,"\ud800"),
                    ("owner/repo","a"*40,"ą"*MAX_INPUT)):
            with self.subTest(row_type=type(row)),self.assertRaises(ValueError):
                encode_identities([row])
        with self.assertRaises(ValueError):
            encode_identities(good for _ in range(MAX_ROWS+1))


    def test_identity_experiment_uses_shared_corpus(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from autopilot.native_identity_check import differential
        frames=[MAGIC, MAGIC+row(path="Łódź.py".encode()),b"INVALID"]
        def respond(binary,frame):
            try:
                result=canonicalize_frame(frame)
            except ValueError:
                return SimpleNamespace(returncode=2,stdout=b"")
            return SimpleNamespace(returncode=0,stdout=result)
        with patch("autopilot.native_compare.fixtures",return_value=iter(frames)), \
             patch("autopilot.native_identity_check.invoke",side_effect=respond) as run:
            self.assertEqual(differential("fixture"),len(frames))
            self.assertEqual(run.call_count,len(frames))

    def test_identity_benchmark_preflights_parameters(self):
        from unittest.mock import patch
        from autopilot.native_identity_check import benchmark
        with patch("autopilot.native_identity_check.invoke") as run:
            for n,u,r in ((True,1,1),(1,0,1),(MAX_ROWS+1,1,1),(1,1,101),(1,1,0)):
                with self.assertRaises(ValueError):
                    benchmark("fixture",n,u,r)
            run.assert_not_called()
