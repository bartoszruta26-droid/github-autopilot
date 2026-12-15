"""Offline checks: one matching hash or HTTP-sized payload is not a receipt."""
import base64
from unittest import TestCase

from autopilot.artifact_transfer import prepare_transfer, verify_transfer

HEAD = "a" * 40
COMMIT = "b" * 40


class ArtifactReadbackHashesTests(TestCase):
    def setUp(self):
        self.data = b"synthetic lesson note\n"
        self.prepared = prepare_transfer(self.data, repository="example/course",
            branch="dev", head=HEAD, path="course/media/fixture.txt",
            allowed_roots=["course/media"], producer="fixture",
            artifact_id="note", operation_key="stage-note",
            authorized=True, rules_reviewed=True)
        self.intent = self.prepared["intent"]

    def verify(self, contents, *, intent=None):
        return verify_transfer(self.intent if intent is None else intent,
            commit_sha=COMMIT, observed_head=COMMIT, remote_blob_sha=self.intent["blobSha"],
            remote_base64=base64.b64encode(contents).decode("ascii"),
            authenticated=True, ancestry_verified=True, diff_in_scope=True)

    def test_matching_length_and_reported_blob_do_not_prove_bytes(self):
        self.assertTrue(self.verify(self.data)["verified"])
        changed = self.data.replace(b"note", b"copy")
        self.assertNotEqual(changed, self.data)
        self.assertEqual(len(changed), len(self.data))
        with self.assertRaisesRegex(ValueError, "Remote content mismatch"):
            self.verify(changed)

    def test_correct_bytes_and_git_blob_do_not_replace_sha256_check(self):
        altered = dict(self.intent, sha256="0" * 64)
        with self.assertRaisesRegex(ValueError, "Remote content mismatch"):
            self.verify(self.data, intent=altered)
