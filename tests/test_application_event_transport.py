"""Actual TLS WebSocket on localhost with synthetic APAPP metadata only."""
import asyncio
import hashlib
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import unittest
try:
    from websockets.asyncio.client import connect
    from websockets.asyncio.server import serve
except ImportError:
    connect=serve=None
from autopilot.application_ledger import ApplicationLedger
import test_application_event_integration as integration

WIRE="apapp-event.v1"

@unittest.skipUnless(connect is not None and shutil.which("openssl"),"optional WSS test tools unavailable")
class LoopbackTransportTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.certdir=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.certdir.cleanup)
        root=Path(cls.certdir.name)
        cert,key=root/"cert.pem",root/"key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                        "-subj","/CN=localhost","-addext","subjectAltName=IP:127.0.0.1",
                        "-keyout",str(key),"-out",str(cert)],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
        cls.server_tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cls.server_tls.minimum_version=ssl.TLSVersion.TLSv1_2
        cls.server_tls.load_cert_chain(cert,key)
        cls.client_tls=ssl.create_default_context(cafile=str(cert))
        cls.pin=hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
    def setUp(self):
        fixture=integration.EventIntegrationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.store=fixture.store
        self.command=fixture.command
        self.frame=fixture.frame
        self.auth=fixture.auth
        self.store.reserve(self.command,**self.auth)
        self.store.start_event_cursor(self.command,stream_id="stream-1",
                    protocol="APAPP-EVENT/1",**self.auth)
    def server(self,handler,subprotocols=(WIRE,)):
        return serve(handler,"127.0.0.1",0,ssl=self.server_tls,
                     subprotocols=list(subprotocols),compression=None,
                     max_size=8192,max_queue=4,close_timeout=1)
    def client(self,server,**kw):
        port=server.sockets[0].getsockname()[1]
        args=dict(ssl=self.client_tls,subprotocols=[WIRE],proxy=None,
                  compression=None,max_size=8192,max_queue=4,
                  open_timeout=2,close_timeout=1)
        args.update(kw)
        return connect("wss://127.0.0.1:"+str(port),**args)
    async def consume(self,ws,**kw):
        from autopilot.application_event_transport import consume_event_connection
        args=dict(expected_revision=0,clock=lambda:self.auth["observed_at"],
                  authorization=lambda:(True,True),peer_certificate_sha256=self.pin,
                  max_frames=4,budget_seconds=2)
        args.update(kw)
        return await consume_event_connection(self.store,self.command,ws,**args)
    async def test_real_tls_terminal_event_retains_reservation(self):
        async def handler(ws):
            await ws.send(self.frame(1,"RUNNING"))
            await ws.send(self.frame(2,"SUCCESS"))
        async with self.server(handler) as server,self.client(server) as ws:
            r=await self.consume(ws)
        self.assertEqual(r["action"],"POLL_VERIFY")
        self.assertEqual(r["frames"],2)
        self.assertEqual(r["state"]["sequence"],2)
        self.assertFalse(r["remoteEffectVerified"])
        self.assertEqual(self.store.status(self.command,**self.auth)["localState"],"RESERVED")
    async def test_real_disconnect_and_exact_resume_on_new_connection(self):
        async def first(ws):
            await ws.send(self.frame(1,"RUNNING"))
        async with self.server(first) as server,self.client(server) as ws:
            r=await self.consume(ws)
        self.assertEqual(r["action"],"POLL_RECONCILE")
        self.assertTrue(r["resumeEligible"])
        cursor=r["state"]
        ack={k:cursor[k] for k in ("streamId","commandId","handoffSha256","sequence",
                                   "lastEventSha256","protocol")}
        ack.update(disconnectRevision=r["revision"],observedAt=self.auth["observed_at"],
                   evidenceId="loopback-resume")
        async def second(ws):
            await ws.send(json.dumps(ack).encode())
            await ws.send(self.frame(2,"SUCCESS"))
        async with self.server(second) as server,self.client(server) as ws:
            from autopilot.application_event_transport import receive_resume_ack
            resumed=await receive_resume_ack(self.store,self.command,ws,
                    expected_revision=r["revision"],previous_connection_closed=True,
                    clock=lambda:self.auth["observed_at"],authorization=lambda:(True,True),
                    peer_certificate_sha256=self.pin,budget_seconds=2)
            self.assertEqual(resumed["action"],"RESUME_OBSERVATION")
            next_result=await self.consume(ws,expected_revision=resumed["revision"])
        self.assertEqual(next_result["action"],"POLL_VERIFY")
        self.assertEqual(next_result["state"]["sequence"],2)
    async def test_timeout_is_not_confirmed_disconnect(self):
        async def handler(ws):
            await ws.wait_closed()
        async with self.server(handler) as server,self.client(server) as ws:
            r=await self.consume(ws,budget_seconds=0.1)
        self.assertEqual(r["action"],"POLL_RECONCILE")
        self.assertFalse(r["resumeEligible"])
        self.assertEqual(r["state"]["sequence"],0)
    async def test_unbounded_or_oversized_receive_limits_are_blocked(self):
        async def handler(ws):
            await ws.wait_closed()
        async with self.server(handler) as server:
            for options in ({"max_size": None}, {"max_size": 8193},
                            {"max_queue": None}, {"max_queue": 17}):
                with self.subTest(options=options):
                    async with self.client(server, **options) as ws:
                        result = await self.consume(ws)
                    self.assertEqual(result["action"], "BLOCKED")
                    self.assertEqual(self.store.event_cursor(self.command, **self.auth)["revision"], 0)

    async def test_wrong_certificate_pin_is_blocked(self):
        async def handler(ws):
            await ws.send(self.frame())
        async with self.server(handler) as server,self.client(server) as ws:
            r=await self.consume(ws,peer_certificate_sha256="0"*64)
        self.assertEqual(r["action"],"BLOCKED")
        self.assertEqual(self.store.event_cursor(self.command,**self.auth)["revision"],0)
    async def test_untrusted_certificate_is_rejected_by_tls(self):
        async def handler(ws):
            await ws.wait_closed()
        async with self.server(handler) as server:
            with self.assertRaises(ssl.SSLCertVerificationError):
                async with self.client(server,ssl=ssl.create_default_context()):
                    self.fail("untrusted certificate accepted")
    async def test_oversized_wire_message_polls_without_resume(self):
        async def handler(ws):
            await ws.send(b"x"*8193)
        async with self.server(handler) as server,self.client(server) as ws:
            r=await self.consume(ws)
        self.assertEqual(r["action"],"POLL_RECONCILE")
        self.assertFalse(r["resumeEligible"])
        self.assertEqual(r["state"]["sequence"],0)
    async def test_authorization_rechecked_after_receive(self):
        calls=iter([(True,True),(False,True)])
        async def handler(ws):
            await ws.send(self.frame())
        async with self.server(handler) as server,self.client(server) as ws:
            r=await self.consume(ws,authorization=lambda:next(calls,(False,True)))
        self.assertEqual(r["action"],"BLOCKED")
        self.assertEqual(self.store.event_cursor(self.command,**self.auth)["revision"],0)
