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
