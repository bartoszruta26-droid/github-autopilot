import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from autopilot.native_pgo_compare import TRAINING,EVALUATION,training_frames,train,profile_inventory
from autopilot.native_compare import benchmark_frame
from autopilot.native_identity import canonicalize_frame


class PGOTests(unittest.TestCase):
    def test_training_is_disjoint_and_deterministic(self):
        frames=training_frames()
        self.assertEqual(len(frames),3)
        self.assertEqual(frames,training_frames())
        self.assertFalse(set(frames)&{benchmark_frame(*w,1) for w in EVALUATION})
        self.assertFalse(set(TRAINING)&set(EVALUATION))

    def test_training_requires_exact_output(self):
        def execute(cmd,frame,loops):
            self.assertEqual(loops,50)
            return SimpleNamespace(returncode=0,stdout=canonicalize_frame(frame))
        with patch("autopilot.native_pgo_compare.invoke",side_effect=execute):
            result=train("fixture")
        self.assertEqual([x["inputSha256"] for x in result],
                         [hashlib.sha256(x).hexdigest() for x in training_frames()])
        with patch("autopilot.native_pgo_compare.invoke",
                   return_value=SimpleNamespace(returncode=0,stdout=b"bad")):
            with self.assertRaises(RuntimeError):
                train("fixture")

    def test_profile_inventory_is_bounded_and_stable(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with self.assertRaises(ValueError):
                profile_inventory(root)
            p=root/"sample.gcda"
            p.write_bytes(b"profile")
            self.assertEqual(profile_inventory(root),[{"path":"sample.gcda","bytes":7,
                             "sha256":hashlib.sha256(b"profile").hexdigest()}])
            p.unlink()
            p.symlink_to(root/"missing")
            with self.assertRaises(ValueError):
                profile_inventory(root)
