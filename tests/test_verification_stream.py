import io
import unittest
from unittest.mock import patch

from autopilot.runner import emit_verification_start


class VerificationStreamTests(unittest.TestCase):
    def test_closed_local_stderr_does_not_interrupt_verification(self):
        stream = io.StringIO()
        stream.close()
        with patch("sys.stderr", stream):
            emit_verification_start("local_scope")

    def test_telemetry_does_not_hide_unrecognised_verification_phase(self):
        with self.assertRaises(KeyError):
            emit_verification_start("unknown")
