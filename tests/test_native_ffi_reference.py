"""Regression tests for bounded FFI acceptance parity."""
import unittest
from unittest.mock import Mock
from autopilot.native_ffi import reference_checked, MAX_INPUT


class ReferenceCheckTests(unittest.TestCase):
    def test_native_accepting_invalid_frame_is_mismatch(self):
        native = Mock()
        native.canonicalize.return_value = b"APNC1\n"
        with self.assertRaisesRegex(RuntimeError, "accepted invalid"):
            reference_checked(native, b"BAD")

    def test_matching_rejections_preserve_reference_error(self):
        native = Mock()
        native.canonicalize.side_effect = ValueError("native rejection")
        with self.assertRaisesRegex(ValueError, "Invalid APNC1 frame"):
            reference_checked(native, b"BAD", reuse=False)
        native.canonicalize.assert_called_once_with(b"BAD", reuse=False)

    def test_native_rejecting_valid_frame_is_mismatch(self):
        native = Mock()
        native.canonicalize.side_effect = ValueError("native rejection")
        with self.assertRaisesRegex(RuntimeError, "rejected valid"):
            reference_checked(native, b"APNC1\n")

    def test_matching_valid_results(self):
        native = Mock()
        native.canonicalize.return_value = b"APNC1\n"
        self.assertEqual(reference_checked(native, b"APNC1\n"), b"APNC1\n")

    def test_oversized_and_nonbytes_never_cross_boundary(self):
        native = Mock()
        for frame in (b"x" * (MAX_INPUT + 1), bytearray(b"BAD")):
            with self.assertRaises(ValueError):
                reference_checked(native, frame)
        native.canonicalize.assert_not_called()

    def test_invalid_mode_never_crosses_boundary(self):
        native = Mock()
        with self.assertRaises(TypeError):
            reference_checked(native, b"APNC1\n", reuse=1)
        native.canonicalize.assert_not_called()

    def test_native_internal_failure_is_not_matching_rejection(self):
        native = Mock()
        native.canonicalize.side_effect = RuntimeError("ABI failed")
        with self.assertRaisesRegex(RuntimeError, "ABI failed"):
            reference_checked(native, b"BAD")
