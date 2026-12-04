"""AP-024: source is consumed once and retained locally for verified transfer."""
import hashlib
import io
import subprocess
import tempfile
import unittest
from autopilot.artifact_stream import CHUNK, verify_stream

DATA=(b"\x00\xff\x80artifact\n"*200000)
SHA=hashlib.sha256(DATA).hexdigest()
META=dict(expected_size=len(DATA),expected_sha256=SHA,repository="owner/repo",branch="dev",
          head="a"*40,path="courses/media/sample.bin",allowed_roots=["courses/media"],
          producer="fixture",artifact_id="p1",operation_key="op1",authorized=True,rules_reviewed=True)

class ArtifactRetentionTests(unittest.TestCase):
    def retain(self,stream,**kw):
        from autopilot.artifact_stream import retained_stream
        return retained_stream(stream,**{**META,**kw})
    def test_consumed_once_readback_and_readonly(self):
        source=io.BytesIO(DATA)
        with self.retain(source) as retained:
            self.assertEqual(source.tell(),len(DATA));source.close()
            self.assertEqual(retained.intent["sha256"],SHA)
            copy=retained.intent;copy["size"]=1
            self.assertEqual(retained.intent["size"],len(DATA))
            for _ in range(2):
                with retained.open_verified() as stream:
                    self.assertFalse(hasattr(stream,"write"))
                    result=hashlib.sha256()
                    while block:=stream.read(CHUNK): result.update(block)
                    self.assertEqual(result.hexdigest(),SHA)
            with self.assertRaises(ValueError):stream.read(1)
        with self.assertRaises(ValueError):
            with retained.open_verified():pass
    def test_concurrent_access_refused(self):
        with self.retain(io.BytesIO(DATA)) as r:
            with r.open_verified():
                with self.assertRaises(RuntimeError):
                    with r.open_verified():pass
    def test_invalid_source_or_authorization(self):
        class NoRead:
            def read(self,n):raise AssertionError("unauthorized source read")
        with self.assertRaises(PermissionError):
            with self.retain(NoRead(),authorized=False):pass
        for data in (DATA[:-1],DATA+b"x",b"x"+DATA[1:]):
            with self.subTest(length=len(data)),self.assertRaises(ValueError):
                with self.retain(io.BytesIO(data)):pass
    def test_actual_git_binary_object_roundtrip(self):
        with self.retain(io.BytesIO(DATA)) as retained,tempfile.TemporaryDirectory() as repo:
            subprocess.run(["git","init","-q",repo],check=True)
            with retained.open_verified() as stream,subprocess.Popen(
                 ["git","-C",repo,"hash-object","-w","--stdin"],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
                while block:=stream.read(CHUNK):proc.stdin.write(block)
                proc.stdin.close()
                blob=proc.stdout.read().decode().strip()
                self.assertEqual(proc.wait(timeout=10),0)
            self.assertEqual(blob,retained.intent["blobSha"])
            with subprocess.Popen(["git","-C",repo,"cat-file","blob",blob],stdout=subprocess.PIPE) as proc:
                receipt=verify_stream(retained.intent,proc.stdout,commit_sha="b"*40,observed_head="b"*40",
                    remote_blob_sha=blob,authenticated=True,ancestry_verified=True,diff_in_scope=True)
                self.assertTrue(receipt["verified"])
                self.assertEqual(proc.wait(timeout=10),0)
    def test_reader_cannot_request_unbounded_bytes(self):
        with self.retain(io.BytesIO(DATA)) as r,r.open_verified() as stream:
            for n in (-1,0,CHUNK+1,True):
                with self.assertRaises(ValueError):stream.read(n)
