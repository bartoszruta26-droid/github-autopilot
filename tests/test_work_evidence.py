import unittest
from copy import deepcopy
from autopilot.work_evidence import verify_work_evidence, work_report, EvidenceError

BASE, RESULT = 'a' * 40, 'b' * 40


def packet():
    return dict(orderId='J1', sessionId='private-session', taskId='T1',
                operationKey='private-operation', repository='owner/repo',
                branch='feature', head=BASE, revision=2, attempts=1,
                workId='private-work', resultHead=RESULT, state='VERIFY_PENDING',
                scope='private scope', criteria=['compile', 'test'])


def evidence():
    p = packet()
    e = {k: p[k] for k in ('orderId', 'sessionId', 'taskId', 'operationKey',
                           'repository', 'branch', 'head', 'revision', 'workId', 'resultHead')}
    e.update(attempt=1, branchHead=RESULT, ancestryVerified=True, scopeVerified=True,
             criteria=[dict(index=0, passed=True, ref='build:1'),
                       dict(index=1, passed=True, ref='test:2')],
             checks=[dict(name='verify', head=RESULT, status='success', ref='ci:3')])
    return e


class EvidenceTests(unittest.TestCase):
    def verify(self, p=None, e=None, **kw):
        options = dict(required_checks=['verify'], authenticated=True)
        options.update(kw)
        return verify_work_evidence(packet() if p is None else p,
                                    evidence() if e is None else e, **options)

    def test_complete_receipt_verifies(self):
        p = self.verify()
        self.assertEqual(p['state'], 'VERIFIED')
        self.assertEqual(p['verification']['criteriaCount'], 2)
        self.assertEqual(p['verification']['checkCount'], 1)
        self.assertEqual(len(p['verification']['digest']), 64)

    def test_no_mutation(self):
        p, e = packet(), evidence()
        before = deepcopy((p, e))
        self.verify(p, e)
        self.assertEqual((p, e), before)

    def test_authentication(self):
        for flag in (False, 1, None):
            with self.subTest(flag=flag), self.assertRaises((EvidenceError, PermissionError)):
                self.verify(authenticated=flag)

    def test_identity_and_attempt_correlation(self):
        for field in ('orderId', 'sessionId', 'taskId', 'operationKey', 'repository',
                      'branch', 'head', 'revision', 'workId', 'resultHead', 'attempt'):
            with self.subTest(field=field), self.assertRaises(EvidenceError):
                e = evidence(); e[field] = 'wrong'
                self.verify(e=e)

    def test_boolean_attempt_rejected(self):
        e = evidence(); e['attempt'] = True
        with self.assertRaises(EvidenceError): self.verify(e=e)

    def test_scope_and_ancestry_required(self):
        for field in ('scopeVerified', 'ancestryVerified'):
            with self.subTest(field=field), self.assertRaises(EvidenceError):
                e = evidence(); e[field] = 1
                self.verify(e=e)

    def test_fresh_branch_head(self):
        e = evidence(); e['branchHead'] = BASE
        with self.assertRaises(EvidenceError): self.verify(e=e)

    def test_missing_duplicate_or_failed_criterion(self):
        for rows in ([dict(index=0, passed=True, ref='test:1')],
                     [dict(index=0, passed=True, ref='test:1')]*2,
                     [dict(index=0, passed=True, ref='test:1'), dict(index=1, passed=False, ref='test:2')]):
            with self.subTest(rows=rows), self.assertRaises(EvidenceError):
                e = evidence(); e['criteria'] = rows
                self.verify(e=e)

    def test_wrong_sha_or_skipped_ci(self):
        for field, value in (('head', BASE), ('status', 'skipped'), ('ref', '')):
            with self.subTest(field=field), self.assertRaises(EvidenceError):
                e = evidence(); e['checks'][0][field] = value
                self.verify(e=e)

    def test_required_ci_not_in_receipt(self):
        with self.assertRaises(EvidenceError): self.verify(required_checks=['verify','security'])

    def test_empty_ci_policy_rejected(self):
        with self.assertRaises(EvidenceError): self.verify(required_checks=[])

    def test_no_commit_for_code_change(self):
        p, e = packet(), evidence()
        p['resultHead'] = e['resultHead'] = e['branchHead'] = BASE
        e['checks'][0]['head'] = BASE
        with self.assertRaises(EvidenceError): self.verify(p,e)
        self.assertEqual(self.verify(p,e,require_change=False)['state'], 'VERIFIED')

    def test_pinned_policy_cannot_be_overridden_by_direct_helper(self):
        p = packet()
        p['verificationPolicy'] = dict(requiredChecks=['security', 'verify'],
                                       requireChange=True)
        with self.assertRaises(EvidenceError):
            self.verify(p=p)
        with self.assertRaises(EvidenceError):
            self.verify(p=p, required_checks=['security', 'verify'], require_change=False)
        e = evidence()
        e['checks'].append(dict(name='security', head=RESULT, status='success', ref='ci:4'))
        self.assertEqual(self.verify(p, e, required_checks=['verify','security'])['state'],
                         'VERIFIED')

    def test_malformed_pinned_policy_fails_closed(self):
        for bad in (None, {}, {'requiredChecks': ['verify'], 'requireChange': 1}):
            p = packet()
            p['verificationPolicy'] = bad
            with self.subTest(bad=bad), self.assertRaises(EvidenceError):
                self.verify(p=p)

    def test_not_pending(self):
        p = packet(); p['state'] = 'RUNNING'
        with self.assertRaises(EvidenceError): self.verify(p=p)

    def test_digest_independent_of_row_order(self):
        p, e = packet(), evidence()
        a = self.verify(p,e)
        e['criteria'].reverse()
        self.assertEqual(self.verify(p,e)['verification'], a['verification'])

    def test_redacted_report(self):
        p = self.verify()
        report = work_report(p)
        self.assertTrue(report['verified'])
        self.assertEqual(report['verifiedCommit'], RESULT)
        for value in ('private-session','private-operation','private-work','private scope','build:1'):
            self.assertNotIn(value, str(report))

    def test_legacy_verified_not_counted(self):
        p = packet(); p['state'] = 'VERIFIED'
        self.assertFalse(work_report(p)['verified'])
        self.assertIsNone(work_report(p)['verifiedCommit'])

if __name__ == '__main__':
    unittest.main()
