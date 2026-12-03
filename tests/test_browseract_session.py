import tempfile
import unittest
from pathlib import Path

from autopilot.browseract_session import prepare_local_session, read_local_session

URL = 'https://chatgpt.com/c/conversation-1'
PACKET = {'taskId':'T1','operationKey':'audio:T1','revision':4,'head':'a'*40,
          'scope':'authorized narration','phase':'WORK_PENDING','escalations':1,
          'jobId':'lesson-1','responseId':'response-1'}

class LocalSessionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.journal=self.root/'journal'; self.journal.mkdir()
        self.inbox=self.root/'inbox'; self.inbox.mkdir()
        self.args={'packet':PACKET,'session':'existing-1','expected_url':URL,
                   'journal_dir':self.journal,'inbox':self.inbox,'authorized':True}

    def prepare(self, **kw):
        return prepare_local_session(**{**self.args,'correlation_verified':True,**kw})

    def read(self, **kw):
        return read_local_session(**{**self.args,**kw})

    def test_persisted_binding_matches_without_raw_url_scope_or_paths(self):
        binding=self.prepare()
        self.assertEqual(self.read(),binding)
        self.assertEqual(binding['responseId'],'response-1')
        raw=(self.journal/'session.binding.json').read_text()
        for value in (URL,PACKET['scope'],str(self.inbox)):
            self.assertNotIn(value,raw)
        with self.assertRaises(FileExistsError): self.prepare()

    def test_nonempty_or_shared_directories_block_preparation(self):
        (self.inbox/'old.wav').write_bytes(b'old')
        with self.assertRaises(FileExistsError): self.prepare()
        (self.inbox/'old.wav').unlink()
        with self.assertRaises(ValueError): self.prepare(inbox=self.journal)
        child=self.journal/'child'; child.mkdir()
        with self.assertRaises(ValueError): self.prepare(inbox=child)
        self.assertFalse((self.journal/'session.binding.json').exists())

    def test_stale_identity_or_wrong_inbox_rejected(self):
        self.prepare()
        another=self.root/'another'; another.mkdir()
        for kw in ({'inbox':another},{'session':'another-1'},
                   {'expected_url':'https://chatgpt.com/c/other'},
                   {'packet':{**PACKET,'head':'b'*40}},
                   {'packet':{**PACKET,'revision':5}},
                   {'packet':{**PACKET,'scope':'changed'}},
                   {'packet':{**PACKET,'responseId':'other'}}):
            with self.subTest(kw=kw),self.assertRaises(ValueError): self.read(**kw)

    def test_denial_and_unobserved_correlation_do_not_publish_binding(self):
        for kw in ({'authorized':False},{'correlation_verified':False},
                   {'packet':{**PACKET,'phase':'AUTOPILOT'}}):
            with self.subTest(kw=kw),self.assertRaises((ValueError,PermissionError)):
                self.prepare(**kw)
        self.assertEqual(list(self.journal.iterdir()),[])

    def test_inbox_may_contain_completed_file_after_preparation(self):
        binding=self.prepare()
        (self.inbox/'voice.wav').write_bytes(b'audio')
        self.assertEqual(self.read(),binding)
