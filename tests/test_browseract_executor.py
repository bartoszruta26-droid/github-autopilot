import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from autopilot.browseract_executor import observe_state, click_once, ExecutorError

PAGE = 'url=https://chatgpt.com/c/conversation-1\ntitle=ChatGPT\n*[7]<button />\n  Read aloud\n'
URL = 'https://chatgpt.com/c/conversation-1'

class ExecutorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        p = patch('autopilot.browseract_executor._run')
        self.run = p.start()
        self.addCleanup(p.stop)
        self.run.return_value = PAGE

    def observe(self, **kw):
        return observe_state(**{'session':'existing-1','expected_url':URL,
            'authorized':True,'within_budget':True,'guide_verified':True,**kw})

    def click(self, snapshot, **kw):
        return click_once(snapshot, **{'session':'existing-1','expected_url':URL,
            'response_id':'response-1','job_id':'lesson-1','action':'read-aloud',
            'index':7,'label':'Read aloud','journal_dir':self.root,
            'authorized':True,'within_budget':True,'guide_verified':True,
            'correlation_verified':True,'confirmation_required':False,'export_verified':True,**kw})

    def test_existing_session_click_once_and_no_replay(self):
        snapshot = self.observe()
        self.run.return_value = PAGE.replace('*[7]', '[7]')
        result = self.click(snapshot)
        self.assertEqual(result['action'], 'CLICK_COMMAND_RETURNED')
        self.assertEqual(self.run.call_args.args[1], ['click','7'])
        self.assertNotIn(PAGE, str(result))
        count = self.run.call_count
        with self.assertRaises(FileExistsError): self.click(snapshot)
        self.assertEqual(self.run.call_count, count)

    def test_denied_or_unconfirmed_never_clicks(self):
        snapshot = self.observe()
        self.run.reset_mock()
        for kw in ({'authorized':False},{'within_budget':False},{'guide_verified':False},
                   {'correlation_verified':False},{'confirmation_required':True},{'export_verified':False}):
            with self.subTest(kw=kw), self.assertRaises(ExecutorError): self.click(snapshot, **kw)
        self.run.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_page_change_or_wrong_label_no_click(self):
        snapshot = self.observe()
        self.run.return_value = PAGE.replace('Read aloud','Delete')
        with self.assertRaises(ExecutorError): self.click(snapshot)
        self.run.return_value = PAGE
        with self.assertRaises(ExecutorError): self.click(snapshot, label='Delete')
        self.assertTrue(all(c.args[1] == ['state'] for c in self.run.call_args_list))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_wrong_origin_rejected(self):
        self.run.return_value = PAGE.replace('chatgpt.com','other.example')
        with self.assertRaises(ExecutorError): self.observe()
        with self.assertRaises(ValueError): self.observe(expected_url='https://chatgpt.com.evil.example/c/x')

    def test_uncertain_click_keeps_journal(self):
        snapshot = self.observe()
        self.run.side_effect = [PAGE, ExecutorError('unknown result')]
        with self.assertRaises(ExecutorError): self.click(snapshot)
        self.assertEqual(len(list(self.root.iterdir())),1)
        count=self.run.call_count
        with self.assertRaises(FileExistsError): self.click(snapshot)
        self.assertEqual(self.run.call_count,count)


    def test_non_button_and_ambiguous_labels_never_click(self):
        for page in (PAGE.replace('<button />', '<a />'),
                     PAGE.replace('<button />', '<button disabled />'),
                     PAGE.replace('<button />', '<button aria-disabled="true" />'),
                     PAGE + '  Delete\n',
                     PAGE.replace('<button />', '<button aria-label="Delete" />')):
            with self.subTest(page=page), tempfile.TemporaryDirectory() as journal:
                self.root = Path(journal)
                self.run.return_value = page
                snapshot = self.observe()
                self.run.reset_mock()
                with self.assertRaises(ExecutorError):
                    self.click(snapshot)
                self.assertTrue(all(c.args[1] == ['state'] for c in self.run.call_args_list))
                self.assertEqual(list(self.root.iterdir()), [])

    def test_duplicate_index_rejected(self):
        self.run.return_value = PAGE + '[7]<button />\n  Read aloud\n'
        snapshot = self.observe()
        with self.assertRaises(ExecutorError):
            self.click(snapshot)
        self.assertEqual(list(self.root.iterdir()), [])


    def test_expired_budget_after_state_stops_before_marker(self):
        snapshot = self.observe()
        self.run.reset_mock()
        clock = [100.0]
        def slow_state(*args):
            clock[0] += 2
            return PAGE
        self.run.side_effect = slow_state
        with patch('autopilot.browseract_executor.time.monotonic', side_effect=lambda: clock[0]):
            with self.assertRaises(ExecutorError):
                self.click(snapshot, budget_seconds=1)
        self.assertEqual(len(self.run.call_args_list), 1)
        self.assertEqual(self.run.call_args.args[1], ['state'])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_small_budget_caps_both_commands(self):
        snapshot = self.observe()
        self.run.reset_mock()
        clock = [100.0]
        def transport(*args):
            clock[0] += 0.25
            return PAGE
        self.run.side_effect = transport
        with patch('autopilot.browseract_executor.time.monotonic', side_effect=lambda: clock[0]):
            self.click(snapshot, budget_seconds=1)
        self.assertEqual(self.run.call_args_list[0].args[2], 1.0)
        self.assertEqual(self.run.call_args_list[1].args[2], 0.75)

    def test_overrun_after_click_keeps_pending_marker(self):
        snapshot = self.observe()
        clock = [100.0]
        def transport(session, args, timeout):
            if args[0] == 'click':
                clock[0] += 2
            return PAGE
        self.run.side_effect = transport
        with patch('autopilot.browseract_executor.time.monotonic', side_effect=lambda: clock[0]):
            with self.assertRaises(ExecutorError):
                self.click(snapshot, budget_seconds=1)
        self.assertTrue((self.root / 'lesson-1.read-aloud.json').is_file())

    def test_invalid_budget_rejected_without_transport(self):
        self.run.reset_mock()
        for value in (True, 0, 301, '1'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.observe(budget_seconds=value)
        self.run.assert_not_called()


    def inspect(self, **kw):
        from autopilot.browseract_executor import inspect_click_journal
        return inspect_click_journal(**{'session':'existing-1','expected_url':URL,
            'response_id':'response-1','job_id':'lesson-1','action':'read-aloud',
            'journal_dir':self.root,'authorized':True,**kw})

    def test_returned_command_journal_is_read_only_not_audio_completion(self):
        snapshot = self.observe()
        self.click(snapshot)
        self.run.reset_mock()
        before = {p.name:p.read_bytes() for p in self.root.iterdir()}
        self.assertEqual(len(before),2)
        result = self.inspect()
        self.assertEqual(result['action'],'CLICK_COMMAND_RETURNED')
        self.assertFalse(result['audioVerified'])
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})
        self.run.assert_not_called()

    def test_pending_record_requires_reconciliation_without_replay(self):
        snapshot = self.observe()
        self.run.side_effect = [PAGE,ExecutorError('uncertain')]
        with self.assertRaises(ExecutorError): self.click(snapshot)
        self.run.reset_mock()
        result=self.inspect()
        self.assertEqual(result['action'],'RECONCILE_CLICK')
        self.assertFalse(result['audioVerified'])
        self.run.assert_not_called()

    def test_journal_requires_exact_identity(self):
        snapshot=self.observe()
        self.click(snapshot)
        self.run.reset_mock()
        for kw in ({'expected_url':'https://chatgpt.com/c/other'},
                   {'response_id':'response-2'},{'session':'other-2'}):
            with self.subTest(kw=kw),self.assertRaises(ExecutorError): self.inspect(**kw)
        self.run.assert_not_called()

    def test_corrupt_or_duplicate_return_marker_fails_closed(self):
        snapshot=self.observe()
        self.click(snapshot)
        marker=self.root/'lesson-1.read-aloud.returned.json'
        marker.write_text('{"state":"CLICK_COMMAND_RETURNED","state":"CLICK_PENDING"}')
        with self.assertRaises(ExecutorError): self.inspect()
        marker.unlink()
        marker.symlink_to(self.root/'lesson-1.read-aloud.json')
        with self.assertRaises(ExecutorError): self.inspect()

    def test_orphan_return_marker_blocks_new_click(self):
        snapshot=self.observe()
        self.click(snapshot)
        (self.root/'lesson-1.read-aloud.json').unlink()
        with self.assertRaises(ExecutorError): self.inspect()
        count=self.run.call_count
        with self.assertRaises(FileExistsError): self.click(snapshot)
        self.assertEqual(count,self.run.call_count)
