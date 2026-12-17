"""Referrals: what one skill found that another skill handles, and how the venture file keeps them."""

import unittest

from helpers import state
from pincer_engine._core import referrals

ROWS = [{"code": "late", "about": "name"}, {"code": "closed"}]


def found(code, **params):
    return {"code": code, "severity": "ask", "params": params}


class FromFindingsTest(unittest.TestCase):
    def test_only_the_findings_the_table_names_are_referred(self):
        items = referrals.from_findings(ROWS, [found("other", name="Acme"), found("late", name="Acme", days=3),
                                               found("closed", name="Bolt")])
        self.assertEqual(items, [{"code": "late", "about": "Acme"}, {"code": "closed"}])
        self.assertEqual(referrals.from_findings(ROWS, []), [])
        self.assertEqual(referrals.from_findings([], [found("late", name="Acme")]), [])

    def test_each_referral_once_and_in_the_order_found(self):
        items = referrals.from_findings(ROWS, [found("closed"), found("late", name="Bolt"), found("late", name="Acme"),
                                               found("late", name="Bolt"), found("closed")])
        self.assertEqual(items, [{"code": "closed"}, {"code": "late", "about": "Bolt"}, {"code": "late", "about": "Acme"}])

    def test_what_it_is_about_may_be_a_text_in_both_languages(self):
        label = {"he": "אירועים", "en": "Events"}
        self.assertEqual(referrals.from_findings(ROWS, [found("late", name=label)]), [{"code": "late", "about": label}])

    def test_a_finding_that_lacks_what_the_table_asks_for_is_an_error(self):
        with self.assertRaises(KeyError):
            referrals.from_findings(ROWS, [found("late", days=3)])


class RecordTest(unittest.TestCase):
    def test_a_skill_replaces_its_own_referrals_and_leaves_the_others(self):
        data = {"schema": "x"}
        self.assertIs(referrals.record(data, "one", [{"code": "a"}], "2026-12-01"), data)
        self.assertEqual(data, {"schema": "x", "referrals": {"one": {"at": "2026-12-01", "items": [{"code": "a"}], "since": []}}})
        referrals.record(data, "two", [{"code": "b"}], "2026-12-02")
        referrals.record(data, "one", [{"code": "c"}, {"code": "d"}], "2026-12-03")
        self.assertEqual(data, {"schema": "x", "referrals": {
            "one": {"at": "2026-12-03", "items": [{"code": "c"}, {"code": "d"}], "since": []},
            "two": {"at": "2026-12-02", "items": [{"code": "b"}], "since": ["one"]}}})

    def test_nothing_to_refer_leaves_nothing_behind(self):
        data = {}
        referrals.record(data, "one", [{"code": "a"}], "2026-12-01")
        referrals.record(data, "two", [{"code": "b"}], "2026-12-01")
        referrals.record(data, "one", [], "2026-12-02")
        self.assertEqual(data, {"referrals": {"two": {"at": "2026-12-01", "items": [{"code": "b"}], "since": ["one"]}}})
        referrals.record(data, "two", [], "2026-12-02")
        self.assertEqual(data, {})
        referrals.record(data, "three", [], "2026-12-02")
        self.assertEqual(data, {})

    def test_every_skill_that_writes_afterwards_is_noted_once_and_in_order(self):
        data = {}
        referrals.record(data, "one", [{"code": "a"}], "2026-12-01")
        for skill in ("three", "two", "three", "two"):
            referrals.record(data, skill, [], "2026-12-02")
        self.assertEqual(data["referrals"]["one"], {"at": "2026-12-01", "items": [{"code": "a"}], "since": ["three", "two"]})
        referrals.record(data, "two", [{"code": "b"}], "2026-12-03")
        self.assertEqual(data["referrals"], {"one": {"at": "2026-12-01", "items": [{"code": "a"}], "since": ["three", "two"]},
                                             "two": {"at": "2026-12-03", "items": [{"code": "b"}], "since": []}})

    def test_a_skill_that_writes_again_starts_from_a_clean_page(self):
        data = {}
        referrals.record(data, "one", [{"code": "a"}], "2026-12-01")
        referrals.record(data, "two", [], "2026-12-02")
        referrals.record(data, "one", [{"code": "a"}], "2026-12-03")
        self.assertEqual(data["referrals"], {"one": {"at": "2026-12-03", "items": [{"code": "a"}], "since": []}})

    def test_referrals_written_without_the_list_of_visits_get_one(self):
        data = {"referrals": {"one": {"at": "2026-12-01", "items": [{"code": "a"}]}}}
        referrals.record(data, "two", [], "2026-12-02")
        self.assertEqual(data["referrals"], {"one": {"at": "2026-12-01", "items": [{"code": "a"}], "since": ["two"]}})


class HeldTest(unittest.TestCase):
    def test_every_referral_with_its_skill_its_date_and_who_wrote_since(self):
        data = {"referrals": {"two": {"at": "2026-12-02", "items": [{"code": "b"}, {"code": "c"}], "since": ["one"]},
                              "one": {"at": "2026-12-01", "items": [{"code": "a", "about": "Acme"}]}}}
        self.assertEqual(referrals.held(data), [("one", "2026-12-01", [], {"code": "a", "about": "Acme"}),
                                                ("two", "2026-12-02", ["one"], {"code": "b"}),
                                                ("two", "2026-12-02", ["one"], {"code": "c"})])
        self.assertEqual(referrals.held({}), [])
        self.assertEqual(referrals.held({"referrals": {}}), [])


class FlawTest(unittest.TestCase):
    SOUND = {"pricing-pincer": {"at": "2026-12-01", "items": [{"code": "negative_corridor"}], "since": ["icp-friction", "sales-call"]},
             "icp-friction": {"at": "2026-12-02", "items": [{"code": "sign_to_pov", "about": "Acme"}, {"code": "x", "detail": "y"}], "since": []}}

    def test_sound_referrals_have_no_flaw(self):
        for node in (None, {}, self.SOUND, {"one": {"at": "2026-12-01", "items": []}}, {"one": {"at": "2026-12-01", "items": [], "since": []}}):
            self.assertIsNone(referrals.flaw(node), node)

    def test_each_way_referrals_cannot_be_read(self):
        cases = [
            (["a"], "'referrals' must be an object"),
            ("text", "'referrals' must be an object"),
            ({"one": ["a"]}, "the referrals of one must hold a date and a list"),
            ({"one": {"at": 20261201, "items": []}}, "the referrals of one must hold a date and a list"),
            ({"one": {"items": []}}, "the referrals of one must hold a date and a list"),
            ({"one": {"at": "2026-12-01", "items": {"code": "a"}}}, "the referrals of one must hold a date and a list"),
            ({"one": {"at": "2026-12-01"}}, "the referrals of one must hold a date and a list"),
            ({"one": {"at": "2026-12-01", "items": [], "since": "two"}}, "the referrals of one must list the skills that wrote since by name"),
            ({"one": {"at": "2026-12-01", "items": [], "since": ["two", 3]}}, "the referrals of one must list the skills that wrote since by name"),
            ({"one": {"at": "2026-12-01", "items": [{}], "since": None}}, "the referrals of one must list the skills that wrote since by name"),
            ({"one": {"at": "2026-12-01", "items": ["a"]}}, "a referral of one has no code"),
            ({"one": {"at": "2026-12-01", "items": [{"about": "Acme"}]}}, "a referral of one has no code"),
            ({"one": {"at": "2026-12-01", "items": [{"code": 7}]}}, "a referral of one has no code"),
            ({"one": {"at": "2026-12-01", "items": [{"code": "a"}, {"code": None}]}}, "a referral of one has no code"),
        ]
        for node, sentence in cases:
            self.assertEqual(referrals.flaw(node), sentence, node)

    def test_the_first_flaw_is_the_one_reported_skills_in_order(self):
        node = {"two": {"at": "2026-12-01", "items": ["a"]}, "one": ["b"]}
        self.assertEqual(referrals.flaw(node), "the referrals of one must hold a date and a list")


class VentureFileTest(unittest.TestCase):
    HEAD = '{"schema": "bizdev-cbo/venture@1", "venture": {}, "pricing": {}, "referrals": '

    def test_a_venture_file_with_referrals_that_cannot_be_read_is_refused(self):
        for broken, sentence in (('["a"]', "'referrals' must be an object"),
                                 ('{"one": {"at": "2026-12-01", "items": [{}]}}', "a referral of one has no code")):
            with self.assertRaises(state.StateError) as caught:
                state.loads(self.HEAD + broken + "}")
            self.assertEqual(str(caught.exception), sentence)

    def test_a_venture_file_with_sound_referrals_is_read_as_it_is(self):
        data = state.loads(self.HEAD + '{"one": {"at": "2026-12-01", "items": [{"code": "a", "about": "Acme"}]}}}')
        self.assertEqual(data["referrals"], {"one": {"at": "2026-12-01", "items": [{"code": "a", "about": "Acme"}]}})
        self.assertNotIn("referrals", state.loads('{"schema": "bizdev-cbo/venture@1"}'))


if __name__ == "__main__":
    unittest.main()
