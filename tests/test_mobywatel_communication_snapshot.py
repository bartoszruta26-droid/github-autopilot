import json
import unittest
from dataclasses import FrozenInstanceError

from autopilot.mobywatel_communication_snapshot import (
    COMPONENTS, ERRORS, STATUS, parse_snapshot,
)


class CommunicationSnapshotTest(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "schemaVersion": 1, "kind": "mobywatel.communication.snapshot",
            "source": "ANDROID_LOCAL_UNVERIFIED", "level": "DEBUG",
            "components": [{"component": c, "eventCount": 0, "errorCount": 0,
                            "lastError": None} for c in COMPONENTS],
        }

    def parse(self):
        return parse_snapshot(json.dumps(self.payload).encode("utf-8"))

    def test_valid_empty_snapshot_is_unverified(self):
        snapshot = self.parse()
        self.assertEqual(snapshot.status, STATUS)
        self.assertEqual(snapshot.retained_event_count, 0)
        self.assertEqual(tuple(g.component for g in snapshot.components), COMPONENTS)
        with self.assertRaises(FrozenInstanceError):
            snapshot.level = "OFF"

    def test_off_can_contain_previous_events(self):
        self.payload["level"] = "OFF"
        self.payload["components"][0].update(eventCount=2, errorCount=1, lastError=None)
        snapshot = self.parse()
        self.assertEqual(snapshot.retained_event_count, 2)
        self.assertIsNone(snapshot.components[0].last_error)

    def test_all_typed_categories(self):
        for error in ERRORS:
            with self.subTest(error=error):
                self.payload["components"][0].update(eventCount=1, errorCount=1, lastError=error)
                self.assertEqual(self.parse().components[0].last_error, error)

    def test_rejects_non_integer_counts(self):
        for count in (True, 1.0, -1, "1", 1001, None):
            with self.subTest(count=count):
                self.payload["components"][0]["eventCount"] = count
                with self.assertRaises(ValueError):
                    self.parse()

    def test_rejects_inconsistent_counts(self):
        self.payload["components"][0].update(eventCount=0, errorCount=1)
        with self.assertRaises(ValueError):
            self.parse()

    def test_rejects_total_above_limit(self):
        self.payload["components"][0]["eventCount"] = 1000
        self.payload["components"][1]["eventCount"] = 1
        with self.assertRaises(ValueError):
            self.parse()

    def test_accepts_exact_total_limit(self):
        self.payload["components"][0]["eventCount"] = 1000
        self.assertEqual(self.parse().retained_event_count, 1000)

    def test_rejects_category_without_error(self):
        self.payload["components"][0]["lastError"] = "TLS"
        with self.assertRaises(ValueError):
            self.parse()

    def test_rejects_reordered_and_extra_components(self):
        self.payload["components"].reverse()
        with self.assertRaises(ValueError):
            self.parse()
        self.payload["components"].reverse()
        self.payload["components"].append(self.payload["components"][0])
        with self.assertRaises(ValueError):
            self.parse()

    def test_rejects_unknown_fields_at_both_levels(self):
        self.payload["extra"] = "synthetic"
        with self.assertRaises(ValueError):
            self.parse()
        del self.payload["extra"]
        self.payload["components"][0]["extra"] = "synthetic"
        with self.assertRaises(ValueError):
            self.parse()

    def test_rejects_unknown_or_malformed_version(self):
        for version in (2, True, 1.0, "1"):
            self.payload["schemaVersion"] = version
            with self.assertRaises(ValueError):
                self.parse()

    def test_rejects_invalid_wire_format(self):
        raw = json.dumps(self.payload).encode()
        duplicate = raw[:-1] + b', "level":"OFF"}'
        for candidate in (duplicate, raw+b"{}", b"\xff", b" " * 4097, b"[]", b"NaN"):
            with self.subTest(candidate_type=type(candidate)):
                with self.assertRaises(ValueError):
                    parse_snapshot(candidate)
