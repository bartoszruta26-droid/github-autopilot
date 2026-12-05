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


class ProvenanceTests(unittest.TestCase):
    def test_explicit_report_schema_cannot_be_substituted(self):
        for ffi in (False, True):
            report=fixture(ffi)
            wrong="APNC1-COMPARE-1" if ffi else "APNC1-FFI-2"
            with self.assertRaises(ValueError):
                validate_report(report,source_sha=SHA,digests=DIGESTS,repeats=REPEATS,expected_schema=wrong)

    def test_exact_provenance_receipt(self):
        from autopilot.native_evidence import validate_provenance
        receipt=dict(headSha=SHA,treeSha="d"*40,runId=42,runAttempt=1,job="compare")
        expected=dict(source_sha=SHA,tree_sha="d"*40,run_id=42,run_attempt=1,job="compare")
        validate_provenance(receipt,**expected)
        for key,value in (("headSha","e"*40),("treeSha","e"*40),("runId",43),("runAttempt",True),("job","other")):
            with self.subTest(key=key),self.assertRaises(ValueError):
                validate_provenance(dict(receipt,**{key:value}),**expected)
        with self.assertRaises(ValueError):
            validate_provenance(dict(receipt,extra=True),**expected)
        for key,value in (("run_id",True),("run_attempt",0),("tree_sha","bad"),("job","")):
            with self.subTest(key=key),self.assertRaises(ValueError):
                validate_provenance(receipt,**dict(expected,**{key:value}))


class NativeEvidenceFileTests(unittest.TestCase):
    def test_strict_file_and_numeric_bounds(self):
        import tempfile
        from pathlib import Path
        from autopilot.native_evidence import load_json
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            for value in (b"",b'{"n":1e999}',b'{"n":1,"n":2}',b'{"n":NaN}'):
                p.write_bytes(value)
                with self.subTest(value=value),self.assertRaises(ValueError):
                    load_json(p,4096)
            p.write_bytes(b'{"n":1.5}')
            self.assertEqual(load_json(p,4096),{"n":1.5})
            for limit in (True,0,4,2*1024*1024+1):
                with self.subTest(limit=limit),self.assertRaises(ValueError):
                    load_json(p,limit)
            link=Path(tmp)/"alias"
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                load_json(link,4096)

    def test_fifo_rejected_and_growth_detected(self):
        import os,tempfile
        from pathlib import Path
        from unittest.mock import patch
        from autopilot.native_evidence import load_json
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.json"
            if hasattr(os,"mkfifo"):
                os.mkfifo(p)
                with self.assertRaises(ValueError):
                    load_json(p,4096)
                p.unlink()
            p.write_bytes(b'{"n":1}')
            real_read=os.read
            def grow(fd,n):
                block=real_read(fd,n)
                if block:
                    with p.open("ab") as stream: stream.write(b" ")
                return block
            with patch("autopilot.native_evidence.os.read",side_effect=grow):
                with self.assertRaises(ValueError):
                    load_json(p,4096)
