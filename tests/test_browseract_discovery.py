import hashlib
import unittest
from unittest.mock import patch
from autopilot.browseract_executor import discover_existing, ExecutorError

class DiscoveryTests(unittest.TestCase):
    def run_discovery(self, **kw):
        return discover_existing(**{'kind':'sessions','authorized':True,
            'within_budget':True,'guide_verified':True,**kw})

    def test_only_documented_read_commands_and_hidden_output(self):
        with patch('autopilot.browseract_executor._run_cli',return_value='private session') as run:
            for kind,session,args in [('sessions',None,['session','list']),
                                       ('browsers',None,['browser','list']),
                                       ('tabs','existing-1',['--session','existing-1','tab','list'])]:
                result=self.run_discovery(kind=kind,session=session)
                self.assertEqual(run.call_args.args[0],args)
                self.assertEqual(result['outputSha256'],hashlib.sha256(b'private session').hexdigest())
                self.assertNotIn('private session',str(result))
                self.assertFalse(result['sessionVerified'])
                self.assertFalse(result['exportVerified'])

    def test_private_output_only_on_explicit_request(self):
        with patch('autopilot.browseract_executor._run_cli',return_value='private session'):
            self.assertEqual(self.run_discovery(show_private=True)['privateOutput'],'private session')

    def test_denial_invalid_session_or_mutating_command_never_runs(self):
        with patch('autopilot.browseract_executor._run_cli') as run:
            for kw in ({'authorized':False},{'guide_verified':False},{'within_budget':False},
                       {'kind':'open'},{'kind':'tabs','session':'../x'},
                       {'kind':'tabs'},{'session':'other'},{'show_private':1}):
                with self.subTest(kw=kw),self.assertRaises((ValueError,ExecutorError)):
                    self.run_discovery(**kw)
            run.assert_not_called()
