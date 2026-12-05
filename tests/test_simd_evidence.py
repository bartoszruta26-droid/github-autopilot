import unittest
from autopilot.simd_evidence import parse_samples,LENGTHS,CASE_COUNT


def fixture():
    variants=("scalar","sse2_asm","adaptive_experiment")
    lines=["avx2_available,0","avx512bw_available,0"]
    lines.extend(f"verified,{v},{CASE_COUNT}" for v in variants)
    lines.append("length,variant,sample,ns_per_call")
    lines.extend(f"{n},{v},{i},{i+1}" for n in LENGTHS for v in variants for i in range(11))
    return lines


class SimdEvidenceTests(unittest.TestCase):
    def test_exact_complete_samples(self):
        r=parse_samples("\n".join(fixture()))
        self.assertEqual(len(r["report"]),30)
        for group in r["report"]:
            self.assertEqual(group["rawNs"],list(range(1,12)))
            self.assertEqual(group["medianNs"],6)
            self.assertEqual(group["p95Ns"],11)

    def test_duplicate_equivalence_and_timing_rejected(self):
        lines=fixture()
        for index,replacement in ((3,lines[2]),(7,lines[6]),(7,"16,scalar,1,nan"),
                                  (7,"16,scalar,1,1e999"),(7,"16,scalar,1,1,extra"),
                                  (7,"16,scalar,1,0"),(7,"16,scalar,01,1")):
            modified=lines.copy()
            modified[index]=replacement
            with self.subTest(index=index,replacement=replacement),self.assertRaises(ValueError):
                parse_samples("\n".join(modified))
        for modified in (lines[:-1],lines+["junk"]):
            with self.assertRaises(ValueError):
                parse_samples("\n".join(modified))
