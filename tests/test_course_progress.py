import unittest
from autopilot.course_progress import review_chapter, COUNTS, GATES
SHA="a"*40
def fixture():
    return dict(chapterId="private-course/1",commit=SHA,observedHead=SHA,
                measurements=dict.fromkeys(COUNTS,10),
                gates={k:dict(status="PASS",commit=SHA,ref="private:"+k) for k in GATES})
class ChapterTests(unittest.TestCase):
    def review(self,r,**kw):
        return review_chapter(r,dict.fromkeys(COUNTS,10),**dict(dict(authorized=True),**kw))
    def test_all_gates_and_thresholds(self):
        self.assertEqual(self.review(fixture())["state"],"READY")
    def test_import_not_run(self):
        r=fixture();r["gates"]["moodleImport"]=None
        self.assertEqual(self.review(r)["state"],"IMPORT_UNCONFIRMED")
    def test_volume_is_not_quality(self):
        r=fixture();r["measurements"]["characters"]=100000;r["gates"]["content"]=None
        self.assertEqual(self.review(r)["state"],"REVIEW_REQUIRED")
    def test_unknown_count_not_zero(self):
        r=fixture();r["measurements"]["tables"]=None
        self.assertEqual(self.review(r)["measurements"]["tables"]["status"],"UNKNOWN")
    def test_low_count(self):
        r=fixture();r["measurements"]["questions"]=9
        self.assertFalse(self.review(r)["numericalStandardMet"])
    def test_failed_import(self):
        r=fixture();r["gates"]["moodleImport"]["status"]="FAIL"
        self.assertEqual(self.review(r)["state"],"REVIEW_REQUIRED")
    def test_stale_gate(self):
        r=fixture();r["gates"]["gift"]["commit"]="b"*40
        with self.assertRaises(ValueError):self.review(r)
    def test_stale_head(self):
        r=fixture();r["observedHead"]="b"*40
        with self.assertRaises(ValueError):self.review(r)
    def test_boolean_measurement(self):
        r=fixture();r["measurements"]["media"]=True
        with self.assertRaises(ValueError):self.review(r)
    def test_no_raw_private_fields(self):
        self.assertNotIn("private",str(self.review(fixture())))
    def test_unauthorized(self):
        with self.assertRaises(PermissionError):self.review(fixture(),authorized=False)
    def test_missing_standard(self):
        with self.assertRaises(ValueError):review_chapter(fixture(),{},authorized=True)
