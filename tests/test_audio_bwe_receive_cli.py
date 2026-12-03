"""Direct receive CLI validates opt-in BWE before waiting."""
import contextlib
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from autopilot.browser_audio import main


class BWEReceiveCLITests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.model=self.root/"trusted.onnx"
        self.model.write_bytes(b"fixture")
        self.sha=hashlib.sha256(b"fixture").hexdigest()
        self.args=["browser_audio","receive","--inbox",str(self.root),
                   "--job-id","lesson-1","--output-dir",str(self.root/"out"),
                   "--stem","lesson"]

    def invoke(self, extra):
        with patch("sys.argv",self.args+extra),contextlib.redirect_stdout(io.StringIO()), \
             contextlib.redirect_stderr(io.StringIO()):
            main()

    def test_receive_default_and_explicit_model(self):
        with patch("autopilot.browser_audio.wait_for_receipt",return_value={}) as wait, \
             patch("autopilot.browser_audio.process_download",return_value={}) as convert:
            self.invoke([])
            self.assertIsNone(convert.call_args.kwargs["bwe"])
            self.invoke(["--bwe-model",str(self.model),"--bwe-model-sha256",self.sha,
                         "--bwe-authorized"])
            self.assertEqual(convert.call_args.kwargs["bwe"],
                {"model":self.model,"model_sha256":self.sha,"device":"cpu","authorized":True})
            self.assertEqual(wait.call_count,2)

    def test_incomplete_or_invalid_model_does_not_wait(self):
        with patch("autopilot.browser_audio.wait_for_receipt") as wait:
            for args,error in ((["--bwe-device","cuda"],SystemExit),
                               (["--bwe-model",str(self.model),"--bwe-model-sha256",self.sha],SystemExit),
                               (["--bwe-model",str(self.model),"--bwe-model-sha256","bad",
                                 "--bwe-authorized"],ValueError)):
                with self.subTest(args=args),self.assertRaises(error):
                    self.invoke(args)
            wait.assert_not_called()
