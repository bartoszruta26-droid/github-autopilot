"""BWE options are forwarded through verified browser audio handoff."""
import unittest
from unittest.mock import patch
from autopilot.browser_work import resume_browser_audio, recover_browser_audio
from autopilot.browser_audio import process_download


class BWEHandoffTests(unittest.TestCase):
    def test_resume_forwards_explicit_bwe(self):
        spec={'model':'trusted.onnx','model_sha256':'a'*64,'device':'cpu','authorized':True}
        receipt={'download':{'sha256':'b'*64}}
        plan={'action':'EXPORT_AUDIO','jobId':'lesson-1'}
        with patch('autopilot.browser_work.browser_work_decision',return_value=plan), \
             patch('autopilot.browser_work._process_download',return_value={'source':{'sha256':'b'*64}}) as convert:
            result=resume_browser_audio({},receipt,'inbox','out','lesson',bwe=spec)
        self.assertEqual(convert.call_args.kwargs['bwe'],spec)
        self.assertEqual(result['action'],'CONTINUE_AUTOPILOT')

    def test_recover_forwards_expected_evidence_without_inference(self):
        proof={'qualityVerified':False}
        receipt={'download':{'sha256':'b'*64}}
        with patch('autopilot.browser_work.browser_work_decision',return_value={'action':'EXPORT_AUDIO'}), \
             patch('autopilot.browser_work._verify_imported_export',return_value={'bwe':proof}) as verify, \
             patch('autopilot.browser_work._process_download') as convert:
            result=recover_browser_audio({},receipt,'out','lesson',expected_bwe=proof)
        self.assertEqual(verify.call_args.kwargs['expected_bwe'],proof)
        self.assertTrue(result['recovered'])
        convert.assert_not_called()

    def test_blocked_plan_never_converts(self):
        with patch('autopilot.browser_work.browser_work_decision',return_value={'action':'BLOCKED'}), \
             patch('autopilot.browser_work._process_download') as convert:
            self.assertEqual(resume_browser_audio({}, {}, 'inbox','out','lesson',bwe={})['action'],'BLOCKED')
        convert.assert_not_called()

    def test_public_download_entry_passes_option(self):
        with patch('autopilot.browser_audio._process_download') as convert:
            process_download('inbox',{},'out','lesson',job_id='lesson-1',bwe={'fixture':True})
        self.assertEqual(convert.call_args.kwargs['bwe'],{'fixture':True})
