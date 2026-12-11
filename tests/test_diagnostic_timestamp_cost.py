"""Diagnostic headers and details should share a normalized observation."""
import unittest
from unittest.mock import patch
from autopilot import verbose


class DiagnosticTimestampCostTests(unittest.TestCase):
    def test_one_normalization_and_identical_header_observation(self):
        for observed, expected in (
                (None, "TIME_UNKNOWN"),
                ("2026-10-25T00:30:00Z", "2026-10-25T02:30:00+02:00"),
                ("2026-10-25T01:30:00Z", "2026-10-25T02:30:00+01:00")):
            for ascii_only in (False, True):
                with self.subTest(observed=observed, ascii_only=ascii_only):
                    event = verbose.debug_event(sequence=1, stage="CI",
                        status="SUCCESS", code="OBSERVED", attempted=True,
                        attempt=1, observed_at=observed)
                    with patch.object(verbose, "timestamp",
                                      wraps=verbose.timestamp) as normalize:
                        header, body = verbose.diagnostic_message(
                            event, ascii_only=ascii_only).splitlines()
                    self.assertIn("[" + expected + "]", header)
                    if observed is not None:
                        self.assertIn("localTime=" + expected, body)
                    self.assertEqual(normalize.call_count, 1)
