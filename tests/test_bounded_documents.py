import io
import stat
import unittest
import warnings
import zipfile
from autopilot.bounded_documents import inspect_zip, ArchiveLimits

def archive(entries, compression=zipfile.ZIP_DEFLATED):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=compression) as z:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            for name,data in entries: z.writestr(name,data)
    return out.getvalue()

class BoundedDocumentsTests(unittest.TestCase):
    def test_exact_hashes_and_order(self):
        import hashlib
        r=inspect_zip(archive([("z.md",b"xyz"),("a.txt",b"abc")]))
        self.assertEqual(list(r),["a.txt","z.md"])
        self.assertEqual(r["a.txt"],{"bytes":3,"sha256":hashlib.sha256(b"abc").hexdigest()})
    def test_no_traversal_or_ambiguous_names(self):
        for name in ("../a","/a","a/../b","a//b","a\\b","C:/a","a/./b","a. ","a\x01"):
            with self.subTest(name=name),self.assertRaises(ValueError):
                inspect_zip(archive([(name,b"x")]))
    def test_duplicate_and_unicode_collision(self):
        for names in (("x","x"),("a","A"),("é","e\u0301"),("a","a/b")):
            with self.subTest(names=names),self.assertRaises(ValueError):
                inspect_zip(archive([(x,b"x") for x in names]))
    def test_symlink_rejected(self):
        z=zipfile.ZipInfo("link")
        z.create_system=3
        z.external_attr=(stat.S_IFLNK|0o777)<<16
        with self.assertRaises(ValueError): inspect_zip(archive([(z,b"/etc/passwd")]))
    def test_declared_and_actual_limits(self):
        raw=archive([("a",b"x"*100),("b",b"y"*100)])
        for limits in (ArchiveLimits(archive_bytes=32),ArchiveLimits(entries=1),
                       ArchiveLimits(entry_bytes=99),ArchiveLimits(total_bytes=199)):
            with self.subTest(limits=limits),self.assertRaises(ValueError): inspect_zip(raw,limits=limits)
    def test_directory_and_empty_file(self):
        r=inspect_zip(archive([("a/",b""),("a/b",b"")]))
        self.assertEqual(list(r),["a/b"])
        self.assertEqual(r["a/b"]["bytes"],0)
    def test_invalid_archive_or_method(self):
        for raw in (b"not a zip",archive([("a",b"abc")],zipfile.ZIP_BZIP2)):
            with self.assertRaises(ValueError): inspect_zip(raw)
    def test_corruption(self):
        raw=archive([("a",b"UNIQUE_PAYLOAD")],zipfile.ZIP_STORED)
        with self.assertRaises(ValueError): inspect_zip(raw.replace(b"UNIQUE_PAYLOAD",b"UNIQUE_PAYLOAX"))
    def test_invalid_limits(self):
        for kw in ({"entries":True},{"archive_bytes":0},{"entry_bytes":2**31}):
            with self.assertRaises(ValueError): ArchiveLimits(**kw)

    def test_implicit_directory_aliases_rejected(self):
        for names in (("A/x","a/y"),("é/x","e\u0301/y"),("a/B/x","a/b/y"),
                      ("A/","a/x")):
            with self.subTest(names=names),self.assertRaises(ValueError):
                inspect_zip(archive([(name,b"" if name.endswith("/") else b"x")
                                     for name in names]))
        result=inspect_zip(archive([("a/x",b"x"),("a/y",b"y"),("a/",b"")]))
        self.assertEqual(list(result),["a/x","a/y"])

    def test_file_directory_conflict_is_independent_of_entry_order(self):
        for names in (("a","a/b"),("a/b","a"),("a/","a"),("a","a/")):
            with self.subTest(names=names),self.assertRaises(ValueError):
                inspect_zip(archive([(name,b"" if name.endswith("/") else b"x")
                                     for name in names]))

    def test_deep_valid_directory_is_supported(self):
        prefix="/".join(["a"]*400)
        names=[prefix+"/x",prefix+"/y"]
        self.assertEqual(list(inspect_zip(archive([(n,b"x") for n in names]))),names)

    def test_document_sample_budget_validated_before_fixture_creation(self):
        from unittest.mock import patch
        from autopilot.document_compare import benchmark
        with patch("autopilot.document_compare.fixture") as fixture:
            for repeats in (False,0,32,1.5):
                with self.assertRaises(ValueError):
                    benchmark("markdown",repeats)
            fixture.assert_not_called()


    def test_preflight_actual_entry_count_before_zipfile_allocation(self):
        import struct
        from unittest.mock import patch
        raw=bytearray(archive([("a",b"x"),("b",b"y")]))
        end=raw.rfind(b"PK\x05\x06")
        struct.pack_into("<HH",raw,end+8,1,1)
        with patch("autopilot.bounded_documents.zipfile.ZipFile") as opened:
            with self.assertRaises(ValueError):
                inspect_zip(bytes(raw),limits=ArchiveLimits(entries=1))
            opened.assert_not_called()

    def test_preflight_rejects_split_zip64_and_truncated_central_directory(self):
        import struct
        original=archive([("a",b"x")])
        end=original.rfind(b"PK\x05\x06")
        central=struct.unpack_from("<I",original,end+16)[0]
        for offset,fmt,value in ((end+4,"<H",1),(end+10,"<H",0xffff),
                                 (end+16,"<I",0xffffffff),(central+28,"<H",65535),
                                 (central+20,"<I",0xffffffff)):
            raw=bytearray(original)
            struct.pack_into(fmt,raw,offset,value)
            with self.subTest(offset=offset),self.assertRaises(ValueError):
                inspect_zip(bytes(raw))

    def test_standard_empty_archive_and_comment(self):
        self.assertEqual(inspect_zip(archive([])),{})
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as z:
            z.writestr("a",b"x")
            z.comment=b"bounded comment"
        self.assertEqual(list(inspect_zip(stream.getvalue())),["a"])
        with self.assertRaises(ValueError):
            inspect_zip(stream.getvalue()+b"trailing")
