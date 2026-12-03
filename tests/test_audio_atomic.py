"""Publish staged audio without partial writes or clobbering other files."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.audio_export import _publish_outputs

class AtomicAudioPublicationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.stage=self.root/"stage"
        self.stage.mkdir()
        self.names=["voice.wav","voice.flac","voice.json"]
        for name in self.names:
            (self.stage/name).write_bytes(name.encode())

    def test_complete_files_and_manifest_last(self):
        seen=[]
        def link(source, dest):
            if dest.name=="voice.json":
                for name in self.names[:-1]:
                    self.assertEqual((self.root/name).read_bytes(),name.encode())
            real_link(source,dest)
            seen.append(dest.name)
        real_link=os.link
        with patch("autopilot.audio_export.os.link",side_effect=link):
            _publish_outputs(self.stage,self.root,self.names)
        self.assertEqual(seen,self.names)
        for name in self.names:
            self.assertEqual((self.root/name).read_bytes(),name.encode())

    def test_existing_file_is_untouched_and_rollback(self):
        (self.root/"voice.flac").write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            _publish_outputs(self.stage,self.root,self.names)
        self.assertEqual((self.root/"voice.flac").read_bytes(),b"existing")
        self.assertFalse((self.root/"voice.wav").exists())
        self.assertFalse((self.root/"voice.json").exists())

    def test_symlink_is_not_overwritten(self):
        other=self.root/"other"
        other.write_bytes(b"original")
        (self.root/"voice.wav").symlink_to(other)
        with self.assertRaises(FileExistsError):
            _publish_outputs(self.stage,self.root,self.names)
        self.assertTrue((self.root/"voice.wav").is_symlink())
        self.assertEqual(other.read_bytes(),b"original")

    def test_rollback_does_not_remove_already_replaced_destination(self):
        real_link=os.link
        def link(source,dest):
            if dest.name=="voice.flac":
                (self.root/"voice.wav").unlink()
                (self.root/"voice.wav").write_bytes(b"replacement")
                raise OSError("simulated failure")
            real_link(source,dest)
        with patch("autopilot.audio_export.os.link",side_effect=link):
            with self.assertRaises(OSError):
                _publish_outputs(self.stage,self.root,self.names)
        self.assertEqual((self.root/"voice.wav").read_bytes(),b"replacement")
        self.assertFalse((self.root/"voice.json").exists())


    @unittest.skipUnless(os.name=="posix","POSIX permissions required")
    def test_published_files_private_and_existing_destination_untouched(self):
        import stat
        for name in self.names:
            (self.stage/name).chmod(0o644)
        _publish_outputs(self.stage,self.root,self.names)
        for name in self.names:
            self.assertEqual(stat.S_IMODE((self.root/name).stat().st_mode),0o600)

    def test_staged_symlink_or_shared_inode_rejected_before_publication(self):
        import stat
        other=self.root/"original"
        other.write_bytes(b"untouched")
        other.chmod(0o644)
        staged=self.stage/self.names[0]
        for kind in ("symlink","hardlink"):
            with self.subTest(kind=kind):
                staged.unlink()
                if kind=="symlink":
                    staged.symlink_to(other)
                else:
                    os.link(other,staged)
                with self.assertRaises(ValueError):
                    _publish_outputs(self.stage,self.root,self.names)
                self.assertEqual(other.read_bytes(),b"untouched")
                self.assertEqual(stat.S_IMODE(other.stat().st_mode),0o644)
                self.assertFalse((self.root/self.names[0]).exists())
                self.assertFalse((self.root/self.names[-1]).exists())
