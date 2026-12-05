"""AP-037: typed read-only Gateway handoffs, no live tool calls."""
from pathlib import Path
import tempfile
import unittest
from autopilot.application_registry import prepare_command
from autopilot.application_ledger import ApplicationLedger
from autopilot import gateway_read_adapter as adapter
from test_application_registry import observation, grant, NOW

SERVER="team-a/server-1"
LATER="2026-12-04T20:01:02Z"

def command(kind="health",server=SERVER,operation="read",**kw):
    contract={"id":"gateway-"+kind+"-v1","fields":{"server":"string"}}
    capability="gateway."+kind+".read"
    scope="gateway.server."+kind
    row=observation(capabilities=[dict(id=capability,scope=scope,operation=operation,
                          contract=contract["id"],evidenceId="capability-1")])
    g=grant(capability=capability,scope=scope,operation=operation)
    params=dict(session="s1",observed_at=NOW,authenticated=True,
                operation_key="gateway-operation-1",payload={"server":server},contract=contract)
    params.update(kw)
    return prepare_command([row],g,**params)

class GatewayReadTests(unittest.TestCase):
    def plan(self,c=None,**kw):
        args=dict(selected_server=SERVER,observed_at=LATER,authorized=True,authenticated=True,wait_seconds=5)
        args.update(kw)
        return adapter.plan_read(c or command(),**args)
    def test_exact_health_and_discovery_mapping(self):
        for kind,name,extra in (("health","system_health",{"detail":"basic"}),
                                ("discovery","server_capabilities",{"refresh":True})):
            r=self.plan(command(kind))
            self.assertEqual(r["status"],"HANDOFF_READY")
            self.assertEqual(r["tool"],name)
            self.assertEqual(r["args"],{"server":SERVER,"wait_seconds":5,**extra})
            self.assertFalse(r["executed"])
    def test_scope_and_selection_fail_closed(self):
        for c,kw in ((command(server="other"),{}),(command(),{"selected_server":"other"}),
                     (command("unknown"),{}),(command(operation="write"),{}),
                     (command(contract={"id":"gateway-health-v1","fields":{"server":"integer"}},payload={"server":1}),{})):
            with self.subTest(c=c):
                self.assertEqual(self.plan(c,**kw)["status"],"BLOCKED")
    def test_invalid_server_selectors_and_budget(self):
        for selected in ("https://example.test","team/../other","a/b/c","*","server x",""):
            with self.assertRaises(ValueError):self.plan(selected_server=selected)
        for wait in (-1,31,True,"5"):
            with self.assertRaises(ValueError):self.plan(wait_seconds=wait)
    def test_current_authorization_and_clock_required(self):
        for kw in (dict(authorized=False),dict(authenticated=False),dict(observed_at=None),
                   dict(observed_at="2026-12-04T20:04:00Z"),dict(observed_at="2026-12-04T19:59:00Z")):
            self.assertEqual(self.plan(**kw)["status"],"BLOCKED")
    def test_reservation_before_handoff_and_no_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"ledger.sqlite"
            c=command()
            args=dict(selected_server=SERVER,observed_at=LATER,authorized=True,authenticated=True,wait_seconds=5)
            first=adapter.reserve_read(ApplicationLedger(path),c,**args)
            self.assertEqual(first["status"],"HANDOFF_READY")
            self.assertEqual(first["reservation"],"RESERVED")
            again=adapter.reserve_read(ApplicationLedger(path),c,**args)
            self.assertEqual(again["status"],"RECONCILE")
            self.assertNotIn("args",again)
    def test_invalid_plan_does_not_consume_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=ApplicationLedger(Path(tmp)/"ledger.sqlite")
            c=command()
            args=dict(observed_at=LATER,authorized=True,authenticated=True,wait_seconds=5)
            self.assertEqual(adapter.reserve_read(db,c,selected_server="other",**args)["status"],"BLOCKED")
            self.assertEqual(adapter.reserve_read(db,c,selected_server=SERVER,**args)["reservation"],"RESERVED")
    def test_insufficient_deadline_blocks_wait_budget(self):
        self.assertEqual(self.plan(observed_at="2026-12-04T20:03:59Z",wait_seconds=5)["status"],"BLOCKED")
