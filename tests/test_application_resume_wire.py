"""AP-038 strict resume acknowledgement wire contract."""
import json
import unittest
from autopilot import application_events as events

def ack(**kw):
    d=dict(streamId="stream-1",commandId="a"*64,handoffSha256="b"*64,
           sequence=1,lastEventSha256="c"*64,protocol=events.PROTOCOL,
           evidenceId="resume-1",observedAt="2026-12-04T20:01:02Z",
           disconnectRevision=2)
    d.update(kw)
    return d

class ResumeWireTests(unittest.TestCase):
    def decode(self,**kw):
        return events.decode_resume_ack_frame(json.dumps(ack(**kw)).encode())
    def test_exact_ack_roundtrip(self):
        self.assertEqual(self.decode(),ack())
        self.assertEqual(self.decode(sequence=0,lastEventSha256=None)["sequence"],0)
    def test_bad_cursor_digest_revision_rejected(self):
        for kw in (dict(sequence=True),dict(sequence=-1),dict(sequence=0),
                   dict(lastEventSha256=None),dict(disconnectRevision=True),
                   dict(disconnectRevision=0),dict(commandId="not-digest"),
                   dict(protocol="other"),dict(observedAt="2026-12-04T20:01:02")):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.decode(**kw)
    def test_unexpected_and_oversized_fields_rejected(self):
        for kw in (dict(payload={}),dict(evidenceId="x"*257),
                   dict(streamId="\ud800"),dict(streamId="\n"),dict(streamId=[])):
            with self.assertRaises(ValueError):self.decode(**kw)
    def test_duplicate_invalid_utf8_and_nonfinite_rejected(self):
        raw=json.dumps(ack()).encode()
        for bad in (b'{"sequence":1,'+raw[1:],b'\xff',b'{"x":NaN}',b' '*8193,b'[]'):
            with self.assertRaises(ValueError):events.decode_resume_ack_frame(bad)
