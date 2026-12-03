"""Provider discovery must not infer executable browser capabilities from a name."""
import unittest
from autopilot.browser_work import select_browseractr_provider, browser_work_decision
from test_browseractr_work import packet, options, pending, receipt


def candidate(name="Browser", **kw):
    return {"name":name,"available":True,"authorized":True,"sessionMatches":True,
            "control":True,"export":True,"fileAccessible":True,
            "evidence":"observed connected browser and export capability",**kw}


class BrowserProviderTests(unittest.TestCase):
    def test_browseractr_preferred_over_alternative(self):
        self.assertEqual(select_browseractr_provider([candidate("BrowserAct"),candidate()])["provider"],"Browser")

    def test_browseract_if_browseractr_read_only(self):
        self.assertEqual(select_browseractr_provider([candidate(control=False),candidate("BrowserAct")])["provider"],"BrowserAct")

    def test_missing_or_unproven_never_select(self):
        for flag in ("available","authorized","sessionMatches","control","export","fileAccessible"):
            with self.subTest(flag=flag):
                self.assertIsNone(select_browseractr_provider([candidate(**{flag:False})])["provider"])

    def test_empty_discovery(self):
        self.assertIsNone(select_browseractr_provider([])["provider"])

    def test_duplicate_provider_rejected(self):
        with self.assertRaises(ValueError):
            select_browseractr_provider([candidate(),candidate()])

    def test_invalid_evidence_or_flags(self):
        for changes in ({"evidence":""},{"control":1}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                select_browseractr_provider([candidate(**changes)])

    def test_browseractr_work_routes_observed_browseract(self):
        result=browser_work_decision(packet(),**options(browser_control=False,
            browser_candidates=[candidate("BrowserAct")]))
        self.assertEqual(result["action"],"USE_EXISTING_WORK")
        self.assertEqual(result["browserProvider"],"BrowserAct")

    def test_read_only_candidates_override_legacy_flags(self):
        result=browser_work_decision(packet(),**options(browser_candidates=[candidate(control=False)]))
        self.assertEqual(result["action"],"HANDOFF_READY")
        self.assertIsNone(result["browserProvider"])

    def test_no_new_click_in_chat_or_pending(self):
        self.assertEqual(browser_work_decision(packet(),**options(host="CHAT",
            browser_candidates=[candidate("BrowserAct")]))["action"],"HANDOFF_READY")
        self.assertEqual(browser_work_decision(pending(),**options(browser_candidates=[],
            receipt=receipt()))["action"],"EXPORT_AUDIO")
