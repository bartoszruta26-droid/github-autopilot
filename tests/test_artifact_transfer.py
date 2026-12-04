import unittest
from autopilot.artifact_transfer import prepare_transfer, transfer_decision, verify_transfer, MAX_INLINE_BYTES
from pathlib import Path
import base64
import hashlib
import json
BASE="a"*40
NEXT="b"*40
PNG=Path(__file__).parent.joinpath("fixtures","artifact-transfer","pixel.png").read_bytes()
class ArtifactTransferTests(unittest.TestCase):
    def prepare(self,data=PNG,**kw):
        return prepare_transfer(data,**dict(dict(repository="owner/repo",branch="dev",head=BASE,
            path="courses/media/pixel.png",allowed_roots=["courses/media"],producer="fixture",
            artifact_id="p1",operation_key="op1",authorized=True,rules_reviewed=True),**kw))
    def decide(self,intent,**kw):
        return transfer_decision(intent,**dict(dict(observed_head=BASE,existing_blob_sha=None,
            existence_confirmed=True,authorized=True,atomic_guard=True),**kw))
    def verify(self,p,**kw):
        return verify_transfer(p["intent"],**dict(dict(commit_sha=NEXT,observed_head=NEXT,
            remote_blob_sha=p["intent"]["blobSha"],remote_base64=p["contentBase64"],
            authenticated=True,ancestry_verified=True,diff_in_scope=True),**kw))
    def test_relative_link_and_media_registry_fixture(self):
        directory=Path(__file__).parent.joinpath("fixtures","artifact-transfer")
        row=json.loads((directory/"media-register.json").read_text())["materials"][0]
        self.assertIn("[pixel.png](pixel.png)",(directory/"README.md").read_text())
        data=(directory/row["path"]).read_bytes()
        self.assertEqual(len(data),row["bytes"])
        self.assertEqual(hashlib.sha256(data).hexdigest(),row["sha256"])
        self.assertEqual(row["importStatus"],"NOT_RUN")
    def test_exact_png_hash(self):
        p=self.prepare()
        self.assertEqual(p["intent"]["sha256"],"04960cc7f3b3bc7d873fc4edf42279fee2bcfc73b0ee86a736855d93cade91ba")
        self.assertEqual(p["intent"]["blobSha"],"2a7212d17a32986409a3f8046af024174a197991")
        self.assertEqual(base64.b64decode(p["contentBase64"]),PNG)
    def test_link_after_readback_only(self):
        p=self.prepare();self.assertNotIn("url",p)
        self.assertEqual(self.verify(p)["url"],f"https://github.com/owner/repo/blob/{NEXT}/courses/media/pixel.png")
    def test_wrapped_base64(self):
        p=self.prepare();x=p["contentBase64"]
        self.assertTrue(self.verify(p,remote_base64=x[:40]+"\r\n"+x[40:])["verified"])
    def test_only_exact_bytes(self):
        for x in (None,"https://example.org/file",b"",bytearray(PNG)):
            with self.subTest(x=x),self.assertRaises(ValueError):self.prepare(x)
    def test_limit(self):
        for limit in (True,0,MAX_INLINE_BYTES+1,1):
            with self.subTest(limit=limit),self.assertRaises(ValueError):self.prepare(max_bytes=limit)
    def test_scope_and_path(self):
        for path in ("../x","courses/media/../x","courses/media//x","/courses/media/x","courses/media/a%2fx","courses/media/.git/x","courses/media2/x"):
            with self.subTest(path=path),self.assertRaises((ValueError,PermissionError)):self.prepare(path=path)
    def test_denied(self):
        for flags in (dict(authorized=False),dict(rules_reviewed=False)):
            with self.assertRaises(PermissionError):self.prepare(**flags)
    def test_decisions(self):
        i=self.prepare()["intent"]
        for kw,action in [(dict(),"CAS_WRITE"),(dict(observed_head=None),"OBSERVE_HEAD"),
            (dict(observed_head=NEXT),"RECONCILE_HEAD"),(dict(atomic_guard=False),"ISOLATE_OR_BLOCK"),
            (dict(authorized=False),"BLOCKED"),(dict(existence_confirmed=False),"RECONCILE_EFFECT"),
            (dict(existing_blob_sha="c"*40),"PATH_CONFLICT"),
            (dict(existing_blob_sha=i["blobSha"],observed_head=NEXT),"VERIFY_EXISTING")]:
            with self.subTest(action=action):self.assertEqual(self.decide(i,**kw),action)
    def test_readback_mismatch(self):
        p=self.prepare()
        for kw in (dict(remote_base64="YQ=="),dict(remote_base64="!!!!"),dict(remote_blob_sha=BASE),
                   dict(observed_head=BASE),dict(ancestry_verified=False),dict(diff_in_scope=False),
                   dict(git_lfs_pointer=True)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.verify(p,**kw)
    def test_independent_authorization(self):
        with self.assertRaises(PermissionError):self.verify(self.prepare(),authenticated=False)
    def test_binary_not_text(self):
        p=self.prepare(b"\xff\x00\x80\n")
        self.assertEqual(base64.b64decode(p["contentBase64"]),b"\xff\x00\x80\n")
        self.assertTrue(self.verify(p)["verified"])
    def test_reject_noncanonical_padding_bits(self):
        p=self.prepare(b"a")
        self.assertEqual(p["contentBase64"],"YQ==")
        for value in ("YR==","YS==","Yf==","YQ===","YQ==\nYQ=="):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.verify(p,remote_base64=value)
    def test_accept_wrapped_canonical_padding(self):
        p=self.prepare(b"a")
        self.assertTrue(self.verify(p,remote_base64="YQ\r\n==")["verified"])
    def test_reject_encoded_length_not_matching_intent(self):
        p=self.prepare(b"abc")
        for value in ("","YQ==","YWJjZA==","YWJj===="):
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.verify(p,remote_base64=value)
