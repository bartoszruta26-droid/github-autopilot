import tempfile
import hashlib
import os
from unittest.mock import patch
from pathlib import Path
import unittest
from autopilot.native_build_evidence import needed_sonames, compare_pair, _digest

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

    def test_digest_matches_exact_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"artifact"
            data=b"native"*200000
            p.write_bytes(data)
            self.assertEqual(_digest(p),{"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)})

    def test_growth_during_hash_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"artifact"
            p.write_bytes(b"native")
            real_read=os.read
            def grow(fd,n):
                result=real_read(fd,n)
                if result:
                    with p.open("ab") as stream:
                        stream.write(b"x")
                return result
            with patch("autopilot.native_build_evidence.os.read",side_effect=grow):
                with self.assertRaises(ValueError):
                    _digest(p)

    def test_path_replacement_during_hash_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"artifact"
            p.write_bytes(b"native")
            replacement=Path(tmp)/"replacement"
            replacement.write_bytes(b"native")
            real_read=os.read
            def replace(fd,n):
                result=real_read(fd,n)
                if replacement.exists():
                    replacement.replace(p)
                return result
            with patch("autopilot.native_build_evidence.os.read",side_effect=replace):
                with self.assertRaises(ValueError):
                    _digest(p)

    @unittest.skipUnless(hasattr(os,"mkfifo"),"FIFO unavailable")
    def test_fifo_rejected_without_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"fifo"
            os.mkfifo(p)
            with self.assertRaises(ValueError):
                _digest(p)


    def test_metadata_and_license_have_explicit_bounds(self):
        from autopilot.native_build_evidence import read_cargo_package
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"metadata.json"
            p.write_bytes(b'{"packages":[{"name":"autopilot-native-identity","version":"0.1.0","dependencies":[]}]}')
            self.assertEqual(read_cargo_package(p)["version"],"0.1.0")
            with patch("autopilot.native_build_evidence.MAX_METADATA",1):
                with self.assertRaises(ValueError):
                    read_cargo_package(p)
            with self.assertRaises(ValueError):
                _digest(p,max_bytes=1)

    def test_metadata_rejects_ambiguous_or_malformed_dependency_graph(self):
        from autopilot.native_build_evidence import read_cargo_package
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"metadata.json"
            for raw in (b'{"packages":[],"packages":[]}',b'{"packages":NaN}',
                        b'[]',b'{"packages":[null]}',
                        b'{"packages":[{"name":"autopilot-native-identity","version":"0.1.0","dependencies":null}]}'):
                p.write_bytes(raw)
                with self.subTest(raw=raw),self.assertRaises(ValueError):
                    read_cargo_package(p)
