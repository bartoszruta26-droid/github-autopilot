"""Completed browser downloads: explicit receipt, bounded wait, no guessed origin."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import wave
from unittest.mock import patch
from autopilot.browser_audio import process_download, wait_for_receipt, record_completed_download

class BrowserAudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.inbox=self.root/"inbox"
        self.inbox.mkdir()
        self.out=self.root/"out"
        self.src=self.inbox/"narration.wav"
        with wave.open(str(self.src),"wb") as w:
            w.setparams((1,2,22050,0,"NONE","not compressed"))
            w.writeframes(b"\0\0"*2205)
        self.receipt={"jobId":"lesson-01","state":"complete","file":self.src.name,
                      "bytes":self.src.stat().st_size,
                      "sha256":hashlib.sha256(self.src.read_bytes()).hexdigest()}
    def process(self,receipt=None):
        return process_download(self.inbox,receipt or self.receipt,self.out,"lesson-01",
                                job_id="lesson-01",formats=["wav","flac"])
    def test_incomplete_rejected(self):
        with self.assertRaises(ValueError):
            self.process({**self.receipt,"state":"in_progress"})
    def test_wrong_job_rejected(self):
        with self.assertRaises(ValueError):
            self.process({**self.receipt,"jobId":"other"})
    def test_traversal_rejected(self):
        with self.assertRaises(ValueError):
            self.process({**self.receipt,"file":"../narration.wav"})
    def test_hash_and_size_mismatch(self):
        for change in ({"sha256":"0"*64},{"bytes":1}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.process({**self.receipt,**change})
    def test_symlink_rejected(self):
        link=self.inbox/"link.wav"
        link.symlink_to(self.src)
        with self.assertRaises(ValueError):
            self.process({**self.receipt,"file":link.name})
    def test_partial_download_rejected(self):
        (self.inbox/"narration.wav.crdownload").write_bytes(b"partial")
        with self.assertRaises(ValueError):
            self.process()
    def test_record_completed_download_no_overwrite(self):
        p=record_completed_download(self.inbox,self.src.name,job_id="lesson-01")
        self.assertEqual(p,self.receipt)
        self.assertEqual(wait_for_receipt(self.inbox,"lesson-01",timeout=1),p)
        with self.assertRaises(FileExistsError):
            record_completed_download(self.inbox,self.src.name,job_id="lesson-01")

    def test_wait_exact_receipt(self):
        (self.inbox/"lesson-01.ready.json").write_text(json.dumps(self.receipt))
        self.assertEqual(wait_for_receipt(self.inbox,"lesson-01",timeout=1),self.receipt)
    def test_wait_timeout_is_bounded(self):
        with patch("autopilot.browser_audio.time.monotonic",side_effect=[0,2]):
            with self.assertRaises(TimeoutError):
                wait_for_receipt(self.inbox,"missing",timeout=1)
    def test_invalid_job_or_timeout(self):
        for job,t in (("../x",1),("job",0),("job",True),("job",901)):
            with self.subTest(job=job,timeout=t),self.assertRaises(ValueError):
                wait_for_receipt(self.inbox,job,timeout=t)
    @unittest.skipUnless(all(shutil.which(x) for x in ("ffmpeg","ffprobe")),"audio tools required")
    def test_actual_conversion_and_no_overwrite(self):
        original=self.src.read_bytes()
        p=self.process()
        self.assertEqual(p["source"]["sha256"],self.receipt["sha256"])
        self.assertEqual(p["provider"],"imported_audio")
        self.assertEqual({f["format"] for f in p["files"]},{"wav","flac"})
        self.assertTrue(all(f["bitDepth"]==24 and f["sampleRate"]==96000 for f in p["files"]))
        self.assertEqual(self.src.read_bytes(),original)
        with self.assertRaises(FileExistsError):
            self.process()

    @unittest.skipUnless(__import__("os").name=="posix","POSIX permissions required")
    def test_receipt_is_private(self):
        import stat
        record_completed_download(self.inbox,self.src.name,job_id="lesson-01")
        self.assertEqual(stat.S_IMODE((self.inbox/"lesson-01.ready.json").stat().st_mode),0o600)


    def test_expired_snapshot_never_starts_conversion(self):
        from autopilot.audio_export import AudioBudgetExpired
        clock=[100.]
        def late(*args, **kw):
            clock[0]+=2
            return self.receipt["bytes"],self.receipt["sha256"]
        with patch("autopilot.audio_export.time.monotonic",side_effect=lambda:clock[0]), \
             patch("autopilot.browser_audio._snapshot",side_effect=late), \
             patch("autopilot.audio_export.subprocess.run") as run:
            with self.assertRaises(AudioBudgetExpired):
                process_download(self.inbox,self.receipt,self.out,"lesson-01",
                                 job_id="lesson-01",budget_seconds=1)
            run.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_snapshot_and_import_share_absolute_deadline(self):
        clock=[100.]
        def snapshot(*args, **kw):
            self.assertEqual(kw["deadline"],105.)
            clock[0]+=2
            return self.receipt["bytes"],self.receipt["sha256"]
        with patch("autopilot.audio_export.time.monotonic",side_effect=lambda:clock[0]), \
             patch("autopilot.browser_audio._snapshot",side_effect=snapshot), \
             patch("autopilot.browser_audio._import_audio",return_value={"fixture":True}) as convert:
            result=process_download(self.inbox,self.receipt,self.out,"lesson-01",
                                    job_id="lesson-01",budget_seconds=5)
        self.assertTrue(result["fixture"])
        self.assertEqual(convert.call_args.kwargs["deadline"],105.)


    def test_receipt_recovery_shares_budget_with_source_read(self):
        from autopilot.browser_audio import reconcile_completed_download
        from autopilot.audio_export import AudioBudgetExpired
        record_completed_download(self.inbox,self.src.name,job_id="lesson-01")
        before=(self.inbox/"lesson-01.ready.json").read_bytes()
        clock=[100.]
        from autopilot.browser_audio import _read_receipt
        def delayed(*args):
            result=_read_receipt(*args)
            clock[0]+=2
            return result
        with patch("autopilot.audio_export.time.monotonic",side_effect=lambda:clock[0]), \
             patch("autopilot.browser_audio._read_receipt",side_effect=delayed), \
             patch("autopilot.browser_audio._snapshot") as snapshot:
            with self.assertRaises(AudioBudgetExpired):
                reconcile_completed_download(self.inbox,self.src.name,job_id="lesson-01",budget_seconds=1)
            snapshot.assert_not_called()
        self.assertEqual((self.inbox/"lesson-01.ready.json").read_bytes(),before)
