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
