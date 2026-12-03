"""Verify existing converted audio without starting a browser or conversion."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from autopilot.audio_recovery import verify_imported_export

class AudioRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.source_hash="a"*64
        self.payload=b"fixture audio"
        self.audio=self.root/"lesson.wav"
        self.audio.write_bytes(self.payload)
        self.manifest=self.root/"lesson.json"
        self.data={"provider":"imported_audio","language":None,"resampler":"soxr-vhq",
            "precision":28,"requested":{"bitDepth":24,"sampleRate":96000},
            "source":{"sha256":self.source_hash,"sampleRate":22050,"bitDepth":16,"codec":"pcm_s16le"},
            "files":[{"file":"lesson.wav","format":"wav","codec":"pcm_s24le",
                "durationSeconds":1.0,"sampleRate":96000,"channels":1,"bitDepth":24,
                "bytes":len(self.payload),"sha256":hashlib.sha256(self.payload).hexdigest()}]}
        self.write()

    def write(self):
        self.manifest.write_text(json.dumps(self.data),encoding="utf-8")

    def verify(self,**kw):
        return verify_imported_export(self.root,"lesson",**{
            "source_sha256":self.source_hash,"formats":["wav"],**kw})

    def test_existing_manifest_and_files_reused_read_only(self):
        before=self.audio.stat().st_mtime_ns
        self.assertEqual(self.verify(),self.data)
        self.assertEqual(self.audio.stat().st_mtime_ns,before)

    def test_wrong_source_or_profile_rejected(self):
        for kw in ({"source_sha256":"b"*64},{"rate":44100},{"bits":16},{"formats":["flac"]}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.verify(**kw)

    def test_changed_file_rejected(self):
        self.audio.write_bytes(b"fixture audix")
        with self.assertRaises(ValueError): self.verify()

    def test_path_traversal_rejected(self):
        self.data["files"][0]["file"]="../lesson.wav"
        self.write()
        with self.assertRaises(ValueError): self.verify()

    def test_missing_manifest_is_not_success(self):
        self.manifest.unlink()
        with self.assertRaises(FileNotFoundError): self.verify()
        self.assertTrue(self.audio.exists())

    def test_duplicate_format_rejected(self):
        self.data["files"].append(dict(self.data["files"][0]))
        self.write()
        with self.assertRaises(ValueError): self.verify()

    def test_symlink_audio_rejected(self):
        self.audio.unlink()
        other=self.root/"other.wav"
        other.write_bytes(self.payload)
        self.audio.symlink_to(other)
        with self.assertRaises(ValueError): self.verify()

    def test_invalid_numeric_metadata_rejected(self):
        for key,value in (("channels",True),("durationSeconds",float("nan")),("bytes",True)):
            original=self.data["files"][0][key]
            self.data["files"][0][key]=value
            self.write()
            with self.assertRaises(ValueError): self.verify()
            self.data["files"][0][key]=original

    def test_duplicate_json_keys_rejected(self):
        self.manifest.write_text(self.manifest.read_text()[:-1]+',"provider":"imported_audio"}')
        with self.assertRaises(ValueError): self.verify()

    def test_no_claim_for_other_provider(self):
        self.data["provider"]="piper"
        self.write()
        with self.assertRaises(ValueError): self.verify()


    def test_expired_recovery_never_reports_success_or_writes(self):
        from unittest.mock import patch
        from autopilot.audio_export import AudioBudgetExpired
        before={p.name:(p.stat().st_mtime_ns,p.read_bytes()) for p in self.root.iterdir()}
        clock=[100.]
        def late(*args, **kw):
            self.assertEqual(kw["deadline"],101.)
            clock[0]+=2
            return self.data["files"][0]["sha256"]
        with patch("autopilot.audio_export.time.monotonic",side_effect=lambda:clock[0]), \
             patch("autopilot.audio_recovery._digest",side_effect=late):
            with self.assertRaises(AudioBudgetExpired):
                self.verify(budget_seconds=1)
        self.assertEqual(before,{p.name:(p.stat().st_mtime_ns,p.read_bytes()) for p in self.root.iterdir()})

    def test_invalid_budget_rejected_before_io(self):
        from unittest.mock import patch
        with patch("autopilot.audio_recovery._open_regular") as read:
            with self.assertRaises(ValueError):
                self.verify(budget_seconds=True)
            read.assert_not_called()


    def test_mp3_recovery_requires_current_profile_not_legacy_or_forged_rate(self):
        self.audio.rename(self.root/"lesson.mp3")
        row=self.data["files"][0]
        row.update(file="lesson.mp3",format="mp3",codec="mp3",sampleRate=44100,bitDepth=None,
                   bitRate=320000)
        self.write()
        self.assertEqual(self.verify(formats=["mp3"]),self.data)
        for rate in (128000, True, "320000", None):
            with self.subTest(rate=rate):
                row["bitRate"]=rate
                self.write()
                with self.assertRaises(ValueError):
                    self.verify(formats=["mp3"])
        del row["bitRate"]
        self.write()
        with self.assertRaises(ValueError):
            self.verify(formats=["mp3"])
        self.assertEqual((self.root/"lesson.mp3").read_bytes(),self.payload)
