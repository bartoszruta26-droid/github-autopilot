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
        "platform_confirmation_required":False,"receipt":None,
        "observed_scope":"test authorized UI",**kw})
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

    def test_scoped_handoff_requires_independent_current_scope(self):
        packet = request(sessionId="session-a")
        for observed_scope in (None, "other repository"):
            with self.subTest(observed_scope=observed_scope):
                self.assertEqual(choose(packet=packet, observed_session_id="session-a",
                    observed_scope=observed_scope)["action"], "RECONCILE")
        self.assertEqual(choose(packet=packet, observed_session_id="session-a",
                    observed_scope=packet["scope"])["action"], "USE_EXISTING_WORK")
        packet.update(phase="WORK_PENDING", escalations=1)
        proof = receipt(sessionId="session-a", scope=packet["scope"])
        self.assertEqual(choose(packet=packet, observed_session_id="session-a",
                    observed_scope="other repository", receipt=proof)["action"], "RECONCILE")
        self.assertEqual(choose(packet=packet, observed_session_id="session-a",
                    observed_scope=packet["scope"], receipt=proof)["action"], "RETURN_AUTOPILOT")

    def test_multiline_scope_is_invalid_even_when_both_sources_agree(self):
        for separator in ("\x85", "\u2028", "\u2029"):
            scope = "repo-a" + separator + "repo-b"
            with self.subTest(separator=separator), self.assertRaises(ValueError):
                choose(packet=request(scope=scope, sessionId="a"),
                       observed_scope=scope, observed_session_id="a")

    def test_scoped_packet_requires_observed_matching_session(self):
        packet = request(sessionId="session-a")
        for session in (None, "session-b"):
            self.assertEqual(choose(packet=packet, observed_session_id=session)["action"],
                             "RECONCILE")
        self.assertEqual(choose(packet=packet, observed_session_id="session-a")["action"],
                         "USE_EXISTING_WORK")

    def test_receipt_from_parallel_session_cannot_return(self):
        packet = request(phase="WORK_PENDING", escalations=1, sessionId="session-a")
        for other in (receipt(sessionId="session-b"), receipt()):
            self.assertEqual(choose(packet=packet, observed_session_id="session-a",
                                    receipt=other)["action"], "VERIFY_WORK")
        self.assertEqual(choose(packet=packet, observed_session_id="session-a",
                                receipt=receipt(sessionId="session-a",scope=packet["scope"]))["action"],
                         "RETURN_AUTOPILOT")

    def test_unscoped_legacy_packet_cannot_receive_scoped_receipt(self):
        packet = request(phase="WORK_PENDING", escalations=1)
        self.assertEqual(choose(packet=packet, receipt=receipt(sessionId="session-b"))["action"],
                         "VERIFY_WORK")

    def test_scoped_session_cannot_resume_unscoped_legacy_packet(self):
        self.assertEqual(choose(observed_session_id="session-a")["action"], "RECONCILE")

    def test_invalid_session_identity_is_rejected(self):
        for bad in ("", " ", "line\n", 17):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                choose(packet=request(sessionId=bad), observed_session_id=bad)


class HandoffEvidenceTests(unittest.TestCase):
    def test_scoped_receipt_cannot_change_authorized_scope(self):
        packet=request(phase="WORK_PENDING",escalations=1,sessionId="s")
        for value in ("other",None):
            with self.subTest(scope=value):
                self.assertEqual(choose(packet=packet,observed_session_id="s",
                    receipt=receipt(sessionId="s",scope=value))["action"],"VERIFY_WORK")

    def test_scoped_receipt_must_bind_original_scope(self):
        packet=request(phase="WORK_PENDING",escalations=1,sessionId="s")
        self.assertEqual(choose(packet=packet,observed_session_id="s",
                     receipt=receipt(sessionId="s",scope=packet["scope"]))["action"],"RETURN_AUTOPILOT")

    def test_duplicate_evidence_does_not_verify_receipt(self):
        packet=request(phase="WORK_PENDING",escalations=1)
        self.assertEqual(choose(packet=packet,receipt=receipt(evidence=["proof","proof"]))["action"],"VERIFY_WORK")

    def test_control_character_in_handoff_identity_rejected(self):
        with self.assertRaises(ValueError):
            choose(packet=request(operationKey="bad\x7fkey"))

    def test_legacy_sessionless_packet_without_observed_scope_remains_compatible(self):
        self.assertEqual(choose(observed_scope=None)["action"], "USE_EXISTING_WORK")
