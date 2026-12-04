import tempfile
from pathlib import Path
import unittest
from autopilot.native_build_evidence import needed_sonames, compare_pair

class BuildEvidenceTests(unittest.TestCase):
    def test_sonames_are_sorted_unique(self):
        raw=" 0x0001 (NEEDED) Shared library: [libz.so.1]\n 0x0001 (NEEDED) Shared library: [libc.so.6]\n 0x0001 (NEEDED) Shared library: [libc.so.6]\n"
        self.assertEqual(needed_sonames(raw),["libc.so.6","libz.so.1"])
    def test_malformed_needed_is_not_ignored(self):
        for raw in ("(NEEDED) Shared library: [../lib.so]", "(NEEDED) unparsed"):
            with self.assertRaises(ValueError): needed_sonames(raw)
    def test_reproducibility_is_byte_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/"a",Path(tmp)/"b"
            a.write_bytes(b"same");b.write_bytes(b"same")
            self.assertTrue(compare_pair(a,b)["identical"])
            b.write_bytes(b"diff")
            self.assertFalse(compare_pair(a,b)["identical"])
    def test_empty_or_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/"a",Path(tmp)/"b"
            a.write_bytes(b"");b.write_bytes(b"x")
            with self.assertRaises(ValueError): compare_pair(a,b)
            a.unlink();a.symlink_to(b)
            with self.assertRaises(ValueError): compare_pair(a,b)
