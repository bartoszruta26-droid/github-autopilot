"""Bounded handoff over a shared checkpoint, never an agent launcher."""
import unittest
from autopilot.handoff import handoff_decision
SHA="a"*40
OTHER="b"*40
def request(**kw):
    return {"taskId":"T1","operationKey":"repo:dev:T1","revision":4,
            "head":SHA,"scope":"test authorized UI","phase":"AUTOPILOT",
            "escalations":0,**kw}
def choose(**kw):
    return handoff_decision(**{"packet":request(),"observed_head":SHA,
        "observed_revision":4,"scope_authorized":True,"direct_sufficient":False,
        "work_necessary":True,"work_available":True,"host":"WORK",
        "platform_confirmation_required":False,"receipt":None,**kw})
def receipt(**kw):
    return {"taskId":"T1","operationKey":"repo:dev:T1","revision":4,
            "head":SHA,"verified":True,"evidence":["artifact: observed test result"],**kw}

class HandoffTests(unittest.TestCase):
    def test_direct_preferred(self):
        self.assertEqual(choose(direct_sufficient=True)["action"],"CONTINUE_AUTOPILOT")
    def test_one_authorized_work_operation(self):
        p=choose()
        self.assertEqual(p["action"],"USE_EXISTING_WORK")
        self.assertEqual(p["nextEscalations"],1)
    def test_no_repeated_user_confirmation_for_authorized_scope(self):
        self.assertEqual(choose()["action"],"USE_EXISTING_WORK")
    def test_platform_confirmation_respected(self):
        self.assertEqual(choose(platform_confirmation_required=True)["action"],"AWAIT_PLATFORM_CONFIRMATION")
    def test_no_authority(self):
        self.assertEqual(choose(scope_authorized=False)["action"],"BLOCKED")
    def test_chat_cannot_launch_work(self):
        self.assertEqual(choose(host="CHAT")["action"],"HANDOFF_READY")
    def test_unknown_host_cannot_launch_work(self):
        self.assertEqual(choose(host="UNKNOWN")["action"],"HANDOFF_READY")
    def test_work_unavailable(self):
        self.assertEqual(choose(work_available=False)["action"],"HANDOFF_READY")
    def test_not_necessary_no_escalation(self):
        self.assertEqual(choose(work_necessary=False)["action"],"REPLAN")
    def test_once_per_task(self):
        self.assertEqual(choose(packet=request(escalations=1))["action"],"REVIEW_BLOCKER")
    def test_stale_head(self):
        self.assertEqual(choose(observed_head=OTHER)["action"],"RECONCILE")
    def test_stale_revision(self):
        self.assertEqual(choose(observed_revision=5)["action"],"RECONCILE")
    def test_pending_work_no_duplicate(self):
        self.assertEqual(choose(packet=request(phase="WORK_PENDING",escalations=1))["action"],"VERIFY_WORK")
    def test_verified_return(self):
        self.assertEqual(choose(packet=request(phase="WORK_PENDING",escalations=1),receipt=receipt())["action"],"RETURN_AUTOPILOT")
    def test_wrong_receipt_cannot_return(self):
        for kw in ({"taskId":"T2"},{"operationKey":"other"},{"revision":3},{"head":OTHER},{"verified":False},{"evidence":[]}):
            with self.subTest(kw=kw):
                self.assertEqual(choose(packet=request(phase="WORK_PENDING",escalations=1),receipt=receipt(**kw))["action"],"VERIFY_WORK")
    def test_unexpected_receipt_reconcile(self):
        self.assertEqual(choose(receipt=receipt())["action"],"RECONCILE")
    def test_invalid_inputs(self):
        for kw in ({"scope_authorized":1},{"observed_revision":True},{"host":"AUTO"},{"packet":request(escalations=-1)}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                choose(**kw)
