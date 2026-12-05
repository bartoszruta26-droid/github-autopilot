"""AP-029 local discovery contract, not live device connectivity."""
import unittest
from copy import deepcopy
from autopilot import application_registry as registry

NOW="2026-12-04T20:01:00Z"
def observation(**kw):
    d=dict(applicationId="moodle-maker",instanceId="local-1",platform="linux",
           transportId="relay-1",protocolVersion="APAPP/1",revision=1,session="s1",
           observedAt="2026-12-04T20:00:00Z",expiresAt="2026-12-04T20:05:00Z",
           evidenceId="discovery-1",capabilities=[
               dict(id="health.read",scope="service.health",operation="read",contract="health-v1",evidenceId="health-1"),
               dict(id="course.build",scope="course.build",operation="write",contract="build-v1",evidenceId="build-1")])
    d.update(kw);return d
def grant(**kw):
    d=dict(applicationId="moodle-maker",instanceId="local-1",transportId="relay-1",session="s1",
           capability="health.read",scope="service.health",operation="read",
           revision=1,authorized=True,expiresAt="2026-12-04T20:04:00Z")
    d.update(kw);return d

class ApplicationRegistryTests(unittest.TestCase):
    def call(self,rows=None,g=None,**kw):
        self.assertTrue(callable(getattr(registry,"discover",None)),"AP-029 discovery missing")
        return registry.discover([observation()] if rows is None else rows,
             grant() if g is None else g,**dict(dict(session="s1",observed_at=NOW,authenticated=True),**kw))
    def test_exact_grant_and_current_observation(self):
        r=self.call()
        self.assertEqual(r["status"],"READY")
        self.assertEqual(r["contract"],"health-v1")
        self.assertEqual(r["evidenceId"],"health-1")
    def test_unknown_or_wrong_scope_denied(self):
        for g in (grant(scope="*"),grant(scope="course.build"),grant(capability="course.build"),
                  grant(instanceId="other"),grant(transportId="other"),grant(revision=2),
                  grant(authorized=False),grant(operation="write")):
            with self.subTest(g=g):self.assertNotEqual(self.call(g=g)["status"],"READY")
    def test_expired_clock_and_stale_session_fail_closed(self):
        for kwargs in (dict(observed_at=None),dict(observed_at="2026-12-04T19:59:59Z"),
                       dict(observed_at="2026-12-04T20:04:00Z"),dict(session="s2"),dict(authenticated=False)):
            self.assertNotEqual(self.call(**kwargs)["status"],"READY")
        self.assertNotEqual(self.call(rows=[observation(session="s0")])["status"],"READY")
    def test_duplicate_identity_and_capabilities_rejected(self):
        for rows in ([observation(),observation(revision=2)], [observation(capabilities=observation()["capabilities"]*2)]):
            with self.assertRaises(ValueError):self.call(rows=rows)
    def test_malformed_observation_and_grant_rejected(self):
        for row in (observation(protocolVersion="unknown"),observation(revision=True),observation(transportId="https://unsafe.example"),
                    observation(expiresAt=NOW,observedAt=NOW),observation(evidenceId=""),observation(secret="not allowed")):
            with self.assertRaises(ValueError):self.call(rows=[row])
        with self.assertRaises(ValueError):self.call(g=grant(authorized=1))
    def test_write_needs_exact_explicit_grant(self):
        self.assertEqual(self.call(g=grant(capability="course.build",scope="course.build",operation="write"))["status"],"READY")
    def test_inputs_not_mutated(self):
        rows=[observation()];g=grant();before=deepcopy((rows,g))
        self.call(rows,g);self.assertEqual((rows,g),before)
