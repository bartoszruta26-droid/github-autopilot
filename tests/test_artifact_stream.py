import hashlib
import io
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from autopilot.artifact_stream import prepare_stream, verify_stream, CHUNK
from autopilot.artifact_transfer import transfer_decision, MAX_INLINE_BYTES, MAX_STREAM_BYTES

DATA=b"\x00\xff\x80artifact\n" * 200000
BASE="a"*40
NEXT="b"*40
SHA=hashlib.sha256(DATA).hexdigest()


class ArtifactStreamTests(unittest.TestCase):
    def prepare(self,stream=None,**kw):
        return prepare_stream(io.BytesIO(DATA) if stream is None else stream,**dict(dict(
            expected_size=len(DATA),expected_sha256=SHA,repository="owner/repo",branch="dev",head=BASE,
            path="courses/media/sample.bin",allowed_roots=["courses/media"],producer="fixture",
            artifact_id="p1",operation_key="op1",authorized=True,rules_reviewed=True),**kw))
    def verify(self,intent,stream=None,**kw):
        return verify_stream(intent,io.BytesIO(DATA) if stream is None else stream,**dict(dict(
            commit_sha=NEXT,observed_head=NEXT,remote_blob_sha=intent["blobSha"],
            authenticated=True,ancestry_verified=True,diff_in_scope=True),**kw))
    def test_large_stream_and_inline_policy_remain_separate(self):
        i=self.prepare()
        self.assertGreater(i["size"],MAX_INLINE_BYTES)
        self.assertEqual(i["sha256"],SHA)
        self.assertNotIn("contentBase64",i)
        obs=dict(observed_head=BASE,existing_blob_sha=None,existence_confirmed=True,authorized=True,atomic_guard=True)
        with self.assertRaises(ValueError):transfer_decision(i,**obs)
        self.assertEqual(transfer_decision(i,max_bytes=MAX_STREAM_BYTES,**obs),"CAS_WRITE")
        self.assertTrue(self.verify(i)["verified"])
    def test_real_local_git_binary_object_readback(self):
        i=self.prepare()
        with tempfile.TemporaryDirectory() as repo:
            subprocess.run(["git","init","-q",repo],check=True)
            blob=subprocess.check_output(["git","-C",repo,"hash-object","-w","--stdin"],input=DATA).decode().strip()
            self.assertEqual(blob,i["blobSha"])
            with subprocess.Popen(["git","-C",repo,"cat-file","blob",blob],stdout=subprocess.PIPE) as proc:
                # The commit/head observations are synthetic; this tests the real Git object bytes only.
                self.assertTrue(self.verify(i,proc.stdout,remote_blob_sha=blob)["verified"])
                self.assertEqual(proc.wait(timeout=10),0)
    def test_short_reads_and_chunk_bound(self):
        class Partial(io.BytesIO):
            def read(self,n):
                assert n<=CHUNK
                return super().read(min(n,8191))
        self.assertEqual(self.prepare(Partial(DATA))["sha256"],SHA)
    def test_truncation_growth_and_tamper(self):
        for data in (DATA[:-1],DATA+b"x",b"x"+DATA[1:]):
            with self.subTest(n=len(data)),self.assertRaises(ValueError):self.prepare(io.BytesIO(data))
    def test_non_binary_read(self):
        with self.assertRaises(ValueError):self.prepare(io.StringIO("text"))
    def test_source_digest_required(self):
        for digest in (None,"bad","a"*64):
            with self.subTest(digest=digest),self.assertRaises(ValueError):self.prepare(expected_sha256=digest)
    def test_size_cap_before_read(self):
        class NoRead:
            def read(self,n):raise AssertionError("must not read")
        for size in (True,0,MAX_STREAM_BYTES+1):
            with self.assertRaises(ValueError):self.prepare(NoRead(),expected_size=size)
        with self.assertRaises(ValueError):self.prepare(NoRead(),max_bytes=MAX_INLINE_BYTES)
    def test_auth_scope_before_read(self):
        class NoRead:
            def read(self,n):raise AssertionError("must not read")
        for kw in (dict(authorized=False),dict(rules_reviewed=False),dict(path="elsewhere/data.bin")):
            with self.assertRaises(PermissionError):self.prepare(NoRead(),**kw)
    def test_conflict_and_unknown_effect_never_write(self):
        i=self.prepare()
        obs=dict(observed_head=BASE,existing_blob_sha="c"*40,existence_confirmed=True,authorized=True,
                 atomic_guard=True,max_bytes=MAX_STREAM_BYTES)
        self.assertEqual(transfer_decision(i,**obs),"PATH_CONFLICT")
        self.assertEqual(transfer_decision(i,**dict(obs,existence_confirmed=False)),"RECONCILE_EFFECT")
    def test_full_readback_and_receipt(self):
        i=self.prepare()
        self.assertEqual(self.verify(i)["url"],f"https://github.com/owner/repo/blob/{NEXT}/courses/media/sample.bin")
        with self.assertRaises(ValueError):self.verify(i,io.BytesIO(DATA[:-1]))
        with self.assertRaises(ValueError):self.verify(i,io.BytesIO(b"x"+DATA[1:]))
    def test_independent_observations(self):
        i=self.prepare()
        for kw in (dict(observed_head=BASE),dict(diff_in_scope=False),dict(ancestry_verified=False),
                   dict(remote_blob_sha=BASE),dict(git_lfs_pointer=True)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.verify(i,**kw)
        with self.assertRaises(PermissionError):self.verify(i,authenticated=False)
    def test_budget_expiry(self):
        with patch("autopilot.artifact_stream.time.monotonic",side_effect=[0,121]):
            with self.assertRaises(TimeoutError):self.prepare()
    def test_invalid_identity_rejected_before_stream_consumption(self):
        class NoRead:
            def read(self,n):raise AssertionError("must not read invalid intent")
        for kw in (dict(producer=""),dict(artifact_id=None),dict(operation_key="")):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.prepare(NoRead(),**kw)
    def test_budget_expiry_after_blocking_read(self):
        with patch("autopilot.artifact_stream.time.monotonic",side_effect=[0,1,121]):
            with self.assertRaises(TimeoutError):self.prepare()
