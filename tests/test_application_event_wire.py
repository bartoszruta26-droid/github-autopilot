"""AP-038 strict JSON frame boundary; fixtures are not provider observations."""
import json
import unittest
from autopilot import application_events as events
import test_application_event_stream as stream_tests

class EventWireTests(unittest.TestCase):
    def setUp(self):
        fixture=stream_tests.EventStreamTests()
        fixture.setUp()
        self.command=fixture.command
        self.state=fixture.start()
        self.event=fixture.event()
    def raw(self,event=None):
        return json.dumps(self.event if event is None else event).encode("utf-8")
    def accept(self,raw):
        return events.observe_frame(self.state,self.command,raw,authorized=True,
                  authenticated=True,observed_at=stream_tests.NEXT)
    def test_valid_frame_uses_exact_existing_correlation(self):
        self.assertEqual(self.accept(self.raw())["state"]["sequence"],1)
    def test_duplicate_keys_at_root_and_nested_rejected(self):
        raw=self.raw()
        for bad in (b'{"sequence":1,'+raw[1:],
                    b'{"a":{"x":1,"x":2}}'):
            with self.assertRaises(ValueError):events.decode_event_frame(bad)
    def test_invalid_utf8_nonfinite_nonobject_rejected(self):
        for raw in (b'\xff',b'{"x":NaN}',b'{"x":Infinity}',b'{"x":1e999}',
                    b'[]',b'null',b'1',b'\xef\xbb\xbf{}'):
            with self.assertRaises(ValueError):events.decode_event_frame(raw)
    def test_byte_size_and_nesting_bounded(self):
        for raw in (b" "*8193,b"["*2000+b"]"*2000,b"{}",bytearray(b"{}")):
            with self.assertRaises(ValueError):events.decode_event_frame(raw)
    def test_field_types_and_unexpected_fields_rejected(self):
        for patch in ({"kind":[]},{"kind":{}},{"sequence":1.0},{"observedAt":[]},
                      {"streamId":"x"*257},{"payload":{"secret":"no"}},
                      {"commandId":True},{"evidenceId":"\n"}):
            with self.assertRaises(ValueError):self.accept(self.raw(dict(self.event,**patch)))
    def test_wire_identity_mismatch_falls_back(self):
        r=self.accept(self.raw(dict(self.event,streamId="wrong")))
        self.assertEqual(r["action"],"POLL_RECONCILE")
        self.assertFalse(r["remoteEffectVerified"])
