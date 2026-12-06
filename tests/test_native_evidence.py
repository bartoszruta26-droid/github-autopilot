"""Synthetic validator fixtures; no real benchmark claims."""
import copy
import unittest
from autopilot.native_compare import WORKLOADS, benchmark_frame, fixtures, summarize
from autopilot.native_evidence import (validate_report, PROCESS_BACKENDS, FFI_BACKENDS,
                                        _unique_pairs, _invalid_constant)

SHA="a"*40
DIGESTS=dict.fromkeys(("rust","cpp","asm"),"b"*64)
REPEATS=7


def fixture(ffi=False):
    reports=[]
    for n,u,w in WORKLOADS:
        row={"requests":n,"unique":u,"pathPayloadBytes":w,
             "inputBytes":len(benchmark_frame(n,u,w,REPEATS)),"equivalent":True,
             ("iterationsPerSample" if ffi else "iterationsPerKernelSample"):
                 max(2,min(200,1000//n))}
        for key in (("timings",) if ffi else ("endToEnd","kernel")):
            row[key]={name:summarize(range(1,REPEATS+1))
                      for name in (FFI_BACKENDS if ffi else PROCESS_BACKENDS)}
        reports.append(row)
    result={"schema":"APNC1-FFI-2" if ffi else "APNC1-COMPARE-1",
            "sourceSha":SHA,"observation":"SYNTHETIC","productionEnabled":False,
            "hostSpeedup":None,"differentialCasesPerBackend":sum(1 for _ in fixtures()),
            ("librarySha256" if ffi else "binarySha256"):dict(DIGESTS),"reports":reports}
    if ffi:
        result.update(boundaryChecks=dict.fromkeys(DIGESTS,11),
                      initialLoadIncludingDigestNs=dict.fromkeys(DIGESTS,1))
    return result


class NativeEvidenceTests(unittest.TestCase):
    def validate(self,report):
        validate_report(report,source_sha=SHA,digests=DIGESTS,repeats=REPEATS)

    def test_complete_process_and_ffi_fixtures(self):
        for ffi in (False,True):
            self.validate(fixture(ffi))

    def test_invalid_claims_and_missing_coverage(self):
        baseline=fixture(True)
        for key,value in (("sourceSha","c"*40),("productionEnabled",True),
                          ("hostSpeedup",2),("observation","HOST"),
                          ("librarySha256",{}),("boundaryChecks",{}),
                          ("differentialCasesPerBackend",1),("reports",[])):
            report=copy.deepcopy(baseline)
            report[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.validate(report)

    def test_inconsistent_samples_and_workloads(self):
        baseline=fixture()
        for key,value in (("medianNs",99),("p95Ns",99),("samples",True),("samples",7.0),
                          ("rawNs",[0]*REPEATS),("rawNs",[1])):
            report=copy.deepcopy(baseline)
            report["reports"][0]["kernel"]["python"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.validate(report)
        for key,value in (("inputBytes",0),("requests",False),("equivalent",False)):
            report=copy.deepcopy(baseline)
            report["reports"][0][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.validate(report)
        report=copy.deepcopy(baseline)
        del report["reports"][0]["endToEnd"]["rust"]
        with self.assertRaises(ValueError):
            self.validate(report)

    def test_strict_json_helpers(self):
        with self.assertRaises(ValueError):
            _unique_pairs([("sourceSha",SHA),("sourceSha","c"*40)])
        with self.assertRaises(ValueError):
            _invalid_constant("NaN")


    def test_explicit_schema_cannot_be_substituted(self):
        for ffi,wrong in ((True,"APNC1-COMPARE-1"),(False,"APNC1-FFI-2")):
            with self.subTest(ffi=ffi),self.assertRaises(ValueError):
                validate_report(fixture(ffi),source_sha=SHA,digests=DIGESTS,repeats=REPEATS,
                                expected_schema=wrong)

    def test_exact_provenance(self):
        from autopilot.native_evidence import validate_provenance
        kw=dict(head_sha=SHA,tree_sha="d"*40,run_id=123,run_attempt=2,job="compare")
        record=dict(headSha=SHA,treeSha="d"*40,runId=123,runAttempt=2,job="compare")
        validate_provenance(record,**kw)
        for key,value in (("headSha","f"*40),("treeSha","f"*40),("runId",124),
                          ("runAttempt",2.0),("job","other")):
            with self.subTest(key=key),self.assertRaises(ValueError):
                validate_provenance(dict(record,**{key:value}),**kw)
        with self.assertRaises(ValueError):
            validate_provenance(dict(record,extra=True),**kw)
        for key,value in (("run_id",True),("run_attempt",0),("tree_sha","bad"),("job","")):
            with self.subTest(expected=key),self.assertRaises(ValueError):
                validate_provenance(record,**dict(kw,**{key:value}))
        with self.assertRaises(ValueError):
            validate_provenance(dict(record,runAttempt=True),**kw)

    def test_ffi_boundary_counts_are_exact_integers(self):
        for backend in DIGESTS:
            for value in (11.0, True, 10, 12):
                report=fixture(True)
                report["boundaryChecks"][backend]=value
                with self.subTest(backend=backend,value=value),self.assertRaises(ValueError):
                    self.validate(report)
        self.validate(fixture(True))


class NativeEvidenceFileTests(unittest.TestCase):
    def test_strict_file_and_numeric_bounds(self):
        import tempfile
        from pathlib import Path
        from autopilot.native_evidence import read_json
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            for value in (b"",b'{"n":1e999}',b'{"n":1,"n":2}',b'{"n":NaN}',
                          b"["*1500+b"0"+b"]"*1500):
                p.write_bytes(value)
                with self.subTest(value=value[:32]),self.assertRaises(ValueError):
                    read_json(p,4096)
            p.write_bytes(b'{"n":1.5}')
            self.assertEqual(read_json(p,4096),{"n":1.5})
            for limit in (True,0,4,2*1024*1024+1):
                with self.subTest(limit=limit),self.assertRaises(ValueError):
                    read_json(p,limit)
            alias=Path(tmp)/"alias"
            alias.symlink_to(p)
            with self.assertRaises(ValueError):
                read_json(alias,4096)

    def test_fifo_rejected_and_growth_detected(self):
        import os,tempfile
        from pathlib import Path
        from unittest.mock import patch
        from autopilot.native_evidence import read_json
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            if hasattr(os,"mkfifo"):
                os.mkfifo(p)
                with self.assertRaises(ValueError):
                    read_json(p,4096)
                p.unlink()
            p.write_bytes(b'{"n":1}')
            real_read=os.read
            def grow(fd,n):
                block=real_read(fd,n)
                if block:
                    with p.open("ab") as stream:
                        stream.write(b" ")
                return block
            with patch("autopilot.native_build_evidence.os.read",side_effect=grow):
                with self.assertRaises(ValueError):
                    read_json(p,4096)


    def test_depth_limit_ignores_brackets_and_escaped_quotes_in_strings(self):
        import json,tempfile
        from pathlib import Path
        from autopilot.native_evidence import read_json
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            expected={"text":'['*200+'"'+'\\'+']'*200}
            p.write_text(json.dumps(expected),encoding="utf-8")
            self.assertEqual(read_json(p,4096),expected)
            p.write_bytes(b"["*128+b"0"+b"]"*128)
            self.assertIsInstance(read_json(p,4096),list)
            p.write_bytes(b"["*129+b"0"+b"]"*129)
            with self.assertRaises(ValueError):
                read_json(p,4096)
