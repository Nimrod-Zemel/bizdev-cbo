"""sales-call: the lead sheet, the preparation sheet, the post-mortem and the signs."""

import unittest

from helpers import SkillWorkspace, codes


class CallCase(SkillWorkspace):
    SKILL, PACKAGE = "sales-call", "call_engine"

    def note(self, lead, part, text, basis="hypothesis", source=None):
        pairs = ["part=" + part, "basis=" + basis] + (["source=" + source] if source else [])
        return self.ok("note", "--lead", lead, "--write", "--add", *pairs, "--stdin", stdin=text)

    def debrief(self, lead, *pairs, summary=None, expect=None):
        argv = ["debrief", "--lead", lead, "--write", "date=2026-11-30", "with=CTO"] + list(pairs)
        if summary is not None:
            argv.append("--stdin")
        code, payload = self.run_json(*argv, stdin=summary)
        if expect is not None:
            self.assertEqual(code, expect, payload)
        return payload


FULL = ("need=20 hours a week of manual keying", "authority=The CTO leads, the CFO signs", "budget=One analyst, two hours a week",
        "timeline=An audit in March", "confidence=4", "gave=time,resources", "next=Send the security questionnaire",
        "due=2026-12-07", "minutes=45")


class SheetTest(CallCase):
    def test_a_large_organization_needs_all_seven_parts(self):
        lead = self.add_lead()
        code, out, _ = self.run_text("sheet", "--lead", lead, "--lang", "en")
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("# Lead sheet: Acme\n\nA large organization, so the full sheet: all seven parts.\n\n## The people\n"))
        self.assertEqual(out.count("Not filled in yet."), 7)
        self.assertEqual(out.count("\n## "), 7)

    def test_a_small_customer_needs_the_short_sheet(self):
        lead = self.add_lead("Bolt", "sme")
        code, out, _ = self.run_text("sheet", "--lead", lead, "--lang", "en")
        self.assertEqual(code, 1)
        self.assertIn("A small customer, so a short sheet", out)
        self.assertEqual([line[3:] for line in out.split("\n") if line.startswith("## ")],
                         ["The people", "The situation today", "The pain and value hypothesis", "Open questions"])
        found = self.ask("sheet", "--lead", lead, "--out", self.folder + "/sheet.md")["findings"]
        self.assertEqual(codes(found), ["sheet_part_empty"] * 4)

    def test_a_part_a_small_customer_does_not_need_is_shown_once_it_is_filled(self):
        lead = self.add_lead("Bolt", "sme")
        self.note(lead, "company", "A family business of 40 people.", "fact", "their site")
        out = self.run_text("sheet", "--lead", lead, "--lang", "en")[1]
        self.assertIn("## The company\n\nWhat it does, how large it is and what happened in it lately\n\n"
                      "- A family business of 40 people. (Fact, source: their site)\n", out)
        self.assertEqual(out.count("Not filled in yet."), 4)

    def test_a_filled_sheet_asks_nothing(self):
        lead = self.add_lead("Bolt", "sme")
        for part in ("people", "today", "pain_value", "open"):
            self.note(lead, part, "something about " + part)
        code, out, _ = self.run_text("sheet", "--lead", lead)
        self.assertEqual(code, 0)
        self.assertNotIn("עוד לא מולא.", out)
        self.assertIn("- something about people (השערה)\n", out)
        self.assertTrue(out.startswith("# דף ליד: Bolt\n\nלקוח קטן, ולכן דף קצר"))

    def test_a_fact_needs_a_source(self):
        lead = self.add_lead("Bolt", "sme")
        for part in ("people", "pain_value", "open"):
            self.note(lead, part, "x")
        self.note(lead, "today", "They use spreadsheets.", "fact")
        payload = self.ask("sheet", "--lead", lead, "--out", self.folder + "/sheet.md", "--lang", "en")
        self.assertEqual(codes(payload["findings"]), ["fact_without_source"])
        self.assertEqual(payload["findings"][0]["text"],
                         'Recorded as a fact without a source: "They use spreadsheets.". What is the source, or is it a hypothesis?')
        self.ok("note", "--lead", lead, "--write", "--id", "S4", "source=the founder saw it on site")
        self.assertEqual(self.run_text("sheet", "--lead", lead)[0], 0)

    def test_a_missing_part_names_what_goes_in_it(self):
        lead = self.add_lead("Bolt", "sme")
        found = self.ask("sheet", "--lead", lead, "--out", self.folder + "/s.md")["findings"]
        self.assertEqual(found[0]["text"], 'בדף הליד עוד אין כלום בחלק "האנשים": מי בחדר, מה התפקיד שלו ומה חשוב לו.')
        self.assertEqual(found[0]["params"]["part"], "האנשים")

    def test_notes_are_checked_as_they_are_filed(self):
        lead = self.add_lead()
        for argv in (["part=mood", "basis=fact", "text=x"], ["part=today", "basis=rumour", "text=x"],
                     ["part=today", "basis=fact"], ["basis=fact", "text=x"]):
            self.refused("note", "--lead", lead, "--add", *argv)
        self.refused("note", "--lead", "L9", "--add", "part=today", "basis=fact", "text=x")
        self.assertEqual(self.ok("note", "--lead", lead)["records"], [])

    def test_a_lead_beyond_scope_is_noted_and_nothing_stops(self):
        lead = self.add_lead("Ministry", "enterprise")
        self.ok("lead", "--write", "--id", lead, "beyond=government")
        found = self.ask("sheet", "--lead", lead, "--out", self.folder + "/s.md", "--lang", "en")["findings"]
        self.assertEqual(found[0]["code"], "beyond_scope")
        self.assertIn("A government body", found[0]["text"])


class PrepTest(CallCase):
    def test_the_enterprise_sheet(self):
        lead = self.add_lead()
        self.ok("setup", "--lead", lead, "--write", "date=2026-12-03", "mode=zoom", "language=English",
                "theirs=CTO, Head of Claims", "ours=CEO", "goal=Check for a fit")
        code, out, _ = self.run_text("prep", "--lead", lead, "--lang", "en")
        self.assertEqual(code, 1, "the lead sheet is still empty")
        self.assertTrue(out.startswith("# Call preparation: Acme\n\nCustomer type: Large customer, enterprise.\n\n## The meeting\n\n"
                                       "- When: 2026-12-03\n- Meeting mode: Zoom\n- Language: English\n"
                                       "- In the room on the customer's side: CTO, Head of Claims\n- Joining from our side: CEO\n"
                                       "- Goal of the call: Check for a fit\n\n## What is known about the lead\n\n### The people\n"))
        self.assertIn("## The structure of the call\n\n| Part | Time | What happens in it |\n| --- | --- | --- |\n"
                      "| Opening and context | 2 to 5 minutes | Thanks, a round of introductions", out)
        self.assertIn("| Discovery | About 15 minutes |", out)
        self.assertIn("Discovery and the pitch very often swap", out)
        self.assertIn("## The BANT frame for: Large customer, enterprise\n\n- Budget (B): Is there an approved procurement budget?\n", out)
        self.assertIn("## The question bank\n\n### Budget\n\n- How do new technology solutions usually get approved", out)
        self.assertIn("### Need\n\n- You described an interesting challenge.", out)
        self.assertIn("## Expected objections by department\n\n| Department | The objection | The response |\n| --- | --- | --- |\n"
                      "| The legal department | Information security risks", out)
        self.assertIn("Do not wait for the objections", out)
        self.assertIn("## Who joins, and when\n\n| Who | When to call them in |\n| --- | --- |\n| The CEO | When the other side", out)
        self.assertTrue(out.endswith("## Reminders\n\n- The conversation should flow: BANT is not a grocery list.\n"
                                     "- The customer talks most of the time, and you take notes.\n"
                                     "- Show only what solves the pain that came up in the call, and do not run through the whole deck.\n"
                                     "- Set an anchor for what comes next before the call ends.\n"
                                     "- The goal is a fast no or a qualified yes, not only closing a deal.\n"))

    def test_the_sme_sheet_has_its_own_questions_and_no_departments(self):
        lead = self.add_lead("Bolt", "sme")
        out = self.run_text("prep", "--lead", lead, "--lang", "en")[1]
        self.assertIn("- Budget (B): Is the pain big enough for you to allocate resources", out)
        self.assertIn("- Authority (A): Do I understand correctly that in your organization the decision is made by the CEO?", out)
        self.assertNotIn("Expected objections by department", out)
        self.assertNotIn("## The meeting", out, "nothing was recorded about the meeting yet")
        self.assertNotIn("### The company", out)
        hebrew = self.run_text("prep", "--lead", lead)[1]
        self.assertIn("## מסגרת BANT מול לקוח קטן, SMB\n\n- תקציב (B): האם הכאב מספיק גדול", hebrew)
        self.assertIn("- לוח זמנים (T): למה דווקא עכשיו?", hebrew)

    def test_what_is_missing_before_a_call(self):
        lead = self.add_lead("Bolt", "sme")
        target = self.folder + "/prep.md"
        found = self.ask("prep", "--lead", lead, "--out", target)["findings"]
        self.assertEqual(codes(found), ["sheet_part_empty"] * 4 + ["setup_no_people", "setup_no_mode", "setup_no_language"])
        self.ok("setup", "--lead", lead, "--write", "mode=f2f", "language=Hebrew", "theirs=the owner")
        for part in ("people", "today", "pain_value", "open"):
            self.note(lead, part, "x")
        payload = self.ok("prep", "--lead", lead, "--out", target)
        self.assertEqual((payload["out"], payload["findings"]), (target, []))
        with open(target, encoding="utf-8") as handle:
            self.assertIn("- אופן הפגישה: פנים אל פנים\n", handle.read())

    def test_setup_is_checked(self):
        lead = self.add_lead()
        self.refused("setup", "--lead", lead, "mode=phone")
        self.refused("setup", "--lead", lead, "date=tomorrow")
        self.assertEqual(self.ok("setup", "--lead", lead, "--write", "theirs=CTO, CFO")["record"]["theirs"], ["CTO", "CFO"])

    def test_the_last_call_says_whom_to_bring(self):
        lead = self.add_lead()
        self.debrief(lead, *FULL, "objections=rnd_it,legal", "senior=yes")
        found = self.ask("prep", "--lead", lead, "--out", self.folder + "/p.md", "--lang", "en")["findings"]
        self.assertEqual(codes(found, "note"), ["bring_cto", "bring_cto_security", "bring_ceo"])
        self.ok("move", "--write", "--lead", lead, "--stage", "pov")
        found = self.ask("prep", "--lead", lead, "--out", self.folder + "/p.md", "--lang", "en")["findings"]
        self.assertEqual(codes(found, "note")[-1], "bring_closing")
        self.assertIn("at closing the CEO joins", found[-1]["text"])


class QuestionsTest(CallCase):
    def test_the_frame_and_the_bank_by_customer_type(self):
        payload = self.ok("questions", "--type", "sme", "--lang", "en")
        self.assertEqual(payload["type"], "sme")
        self.assertEqual([(row["id"], row["letter"], row["name"]) for row in payload["frame"]],
                         [("budget", "B", "Budget"), ("authority", "A", "Authority"), ("need", "N", "Need"), ("timeline", "T", "Timeline")])
        self.assertTrue(payload["frame"][2]["ask"].startswith("Is there a need for the product"))
        self.assertEqual([len(row["bank"]) for row in payload["frame"]], [3, 3, 3, 2])
        self.assertEqual(payload["frame"][0]["bank"][1], {
            "id": "B2", "ask": "Assuming there is a fit, do you have a team member who could give two hours a week to running the pilot?"})
        large = self.ok("questions", "--type", "enterprise")
        self.assertEqual(large["frame"][0]["ask"], "האם יש תקציב רכש מאושר?")
        self.assertEqual(large["frame"][3]["name"], "לוח זמנים")

    def test_the_type_comes_from_the_lead(self):
        lead = self.add_lead("Bolt", "sme")
        self.assertEqual(self.ok("questions", "--lead", lead)["type"], "sme")
        self.assertIn("--type sme or enterprise", self.refused("questions"))
        self.refused("questions", "--type", "huge")
        self.refused("questions", "--lead", "L9")


class DebriefTest(CallCase):
    def test_a_full_post_mortem_files_everything_in_its_place(self):
        lead = self.add_lead()
        payload = self.debrief(lead, *FULL, summary="  They key claims in by hand.  ", expect=0)
        self.assertEqual((payload["conversation"], payload["logged"], payload["confidence"]), ("C1", "A1", 4))
        self.assertEqual(payload["covered"], ["need", "authority", "budget", "timeline"])
        self.assertEqual(payload["gave"], ["זמן", "משאבים"])
        self.assertEqual(codes(payload["findings"]), ["estimate_and_deeds"])
        self.assertEqual(payload["findings"][0]["text"],
                         "ציון הביטחון שנתת הוא 4 מתוך 5, וזו הערכה שלך. מה שהלקוח מסר בפועל: זמן, משאבים.")
        saved = self.saved()
        filed = saved["calls"]["debriefs"][0]
        self.assertEqual((filed["id"], filed["lead"], filed["conversation"], filed["summary"]),
                         ("D1", lead, "C1", "They key claims in by hand."))
        self.assertEqual(saved["conversations"][0], {"id": "C1", "lead": lead, "date": "2026-11-30", "with": "CTO",
                                                     "said": "They key claims in by hand.", "signs": ["time", "resources"],
                                                     "minutes": 45, "channel": "event", "source": "cold", "created": self.TODAY})
        self.assertEqual(saved["actions"][0], {"id": "A1", "date": "2026-11-30", "kind": "call", "lead": lead, "minutes": 45,
                                               "note": "C1", "stage": "listed", "phase": "pre", "created": self.TODAY})
        made = saved["leads"][0]
        self.assertEqual((made["stage"], made["history"][-1]), ("talked", {"stage": "talked", "date": "2026-11-30"}))
        self.assertEqual(made["next_step"], {"text": "Send the security questionnaire", "due": "2026-12-07"})
        self.assertEqual(payload["lead"]["signs"], ["resources", "time"])

    def test_every_letter_that_was_not_covered_is_asked_about(self):
        lead = self.add_lead()
        payload = self.debrief(lead, "need=manual keying", "gave=time", "next=call", "due=2026-12-07", expect=1)
        self.assertEqual(codes(payload["findings"]), ["authority_not_covered", "budget_not_covered", "timeline_not_covered"])
        self.assertEqual(payload["covered"], ["need"])
        self.assertIsNone(payload["logged"])
        self.assertIsNone(payload["confidence"])
        empty = self.debrief(lead, "gave=time", "next=call", "due=2026-12-07", expect=1)
        self.assertEqual(codes(empty["findings"])[0], "need_not_covered")
        self.assertEqual(empty["covered"], [])

    def test_a_call_without_a_next_step_and_a_date(self):
        lead = self.add_lead()
        for extra in ((), ("next=call them",), ("due=2026-12-07",)):
            payload = self.debrief(lead, *FULL[:6], *extra, expect=1)
            self.assertEqual(codes(payload["findings"], "ask"), ["no_next_step"], extra)
            self.assertIn("מול Acme", payload["findings"][0]["text"])
        self.assertNotIn("next_step", self.saved()["leads"][0])

    def test_a_call_in_which_the_customer_gave_nothing(self):
        lead = self.add_lead()
        payload = self.debrief(lead, *FULL[:5], *FULL[6:], expect=1)
        self.assertEqual(codes(payload["findings"]), ["nothing_given"])
        self.assertEqual(payload["gave"], [])
        self.assertNotIn("signs", self.saved()["conversations"][0])

    def test_the_estimate_is_shown_beside_the_deeds_only_when_there_are_both(self):
        lead = self.add_lead()
        payload = self.debrief(lead, *FULL[:4], *FULL[5:], expect=0)
        self.assertEqual(payload["findings"], [])
        english = self.run_json("debrief", "--lead", lead, "--lang", "en", "date=2026-11-30", "with=CTO", *FULL)[1]
        self.assertEqual(english["findings"][0]["text"], "The confidence score you gave is 4 out of 5, and that is your estimate. "
                                                         "What the customer actually gave: Time, Resources.")

    def test_signs_come_back_as_questions(self):
        lead = self.add_lead()
        payload = self.debrief(lead, *FULL, "signals=vitamin,no_decider", expect=1)
        found = [entry for entry in payload["findings"] if entry["code"] == "signal_seen"]
        self.assertEqual(len(found), 2)
        self.assertEqual(found[0]["severity"], "ask")
        self.assertEqual(found[0]["text"], 'הסימן הופיע ב-1 מהשיחות: הכאב הוא "ויטמין" ולא "משכך כאבים". '
                                           "שאלה לבדיקה: מה קורה אצל הלקוח אם הוא לא פותר את זה בחצי השנה הקרובה?")
        self.assertIn("מי עוד צריך להגיד כן", found[1]["text"])
        self.assertEqual(self.saved()["leads"][0]["stage"], "talked", "a sign never moves or stops a lead")
        self.assertNotIn("stopped", self.saved()["leads"][0])

    def test_a_lead_that_already_talked_stays_where_it_is(self):
        lead = self.add_lead()
        self.ok("move", "--write", "--lead", lead, "--stage", "qualified")
        self.debrief(lead, *FULL, expect=0)
        made = self.saved()["leads"][0]
        self.assertEqual((made["stage"], len(made["history"])), ("qualified", 2))
        self.assertEqual(self.saved()["actions"][0]["phase"], "sale")
        again = self.add_lead("Core", "sme")
        self.ok("move", "--write", "--lead", again, "--stage", "talked")
        self.debrief(again, *FULL, expect=0)
        self.assertEqual(len(self.saved()["leads"][1]["history"]), 2, "talked is not entered twice")

    def test_nothing_is_saved_without_write_and_refusals_change_nothing(self):
        lead = self.add_lead()
        code, payload = self.run_json("debrief", "--lead", lead, "date=2026-11-30", "with=CTO", *FULL)
        self.assertEqual((code, payload["written"]), (0, None))
        self.assertNotIn("calls", self.saved())
        for argv in (["with=CTO"], ["date=2026-11-30"], ["date=2026-11-30", "with=CTO", "confidence=6"],
                     ["date=2026-11-30", "with=CTO", "gave=promises"], ["date=2026-11-30", "with=CTO", "signals=mood"],
                     ["date=2026-11-30", "with=CTO", "objections=sales"], ["date=2026-11-30", "with=CTO", "senior=maybe"],
                     ["date=2026-11-30", "with=CTO", "due=soon"]):
            self.refused("debrief", "--lead", lead, "--write", *argv)
        self.refused("debrief", "--lead", "L9", "--write", "date=2026-11-30", "with=CTO")
        self.assertNotIn("conversations", self.saved())

    def test_who_to_bring_after_this_call(self):
        lead = self.add_lead()
        self.assertEqual(codes(self.debrief(lead, *FULL, "objections=rnd_it")["findings"], "note"),
                         ["estimate_and_deeds", "bring_cto"])
        self.assertEqual(codes(self.debrief(lead, *FULL, "objections=legal,users")["findings"], "note"),
                         ["estimate_and_deeds", "bring_cto_security"])
        self.assertEqual(codes(self.debrief(lead, *FULL, "senior=yes")["findings"], "note"), ["estimate_and_deeds", "bring_ceo"])
        self.assertEqual(codes(self.debrief(lead, *FULL, "senior=no", "objections=hr")["findings"], "note"), ["estimate_and_deeds"])


class SignalsTest(CallCase):
    def test_the_list_of_signs_has_a_question_for_each(self):
        payload = self.ok("signals", "--lang", "en")
        self.assertEqual([row["id"] for row in payload["signals"]], ["vitamin", "no_number", "no_decider", "no_trigger", "no_resources"])
        self.assertEqual(payload["signals"][1], {"id": "no_number", "letter": "need", "text": "The customer cannot put a number on the pain",
                                                 "ask": "Which number did the customer give: hours, money or risk?"})

    def test_signs_are_counted_per_lead_and_never_scored(self):
        lead, other = self.add_lead(), self.add_lead("Bolt", "sme")
        self.run_json("debrief", "--lead", lead, "--write", "date=2026-11-10", "with=CTO", *FULL, "signals=vitamin")
        self.run_json("debrief", "--lead", lead, "--write", "date=2026-11-24", "with=CTO", *FULL, "signals=vitamin,no_resources")
        self.run_json("debrief", "--lead", lead, "--write", "date=2026-11-17", "with=CTO", *FULL, "signals=no_resources")
        self.run_json("debrief", "--lead", other, "--write", "date=2026-11-25", "with=owner", *FULL, "signals=no_trigger")
        payload = self.ask("signals", "--lead", lead, "--lang", "en")
        self.assertEqual((payload["lead"], payload["name"], payload["calls"], payload["stopped"]), (lead, "Acme", 3, None))
        self.assertEqual([(row["id"], row["calls"], row["last"]) for row in payload["seen"]],
                         [("vitamin", 2, "2026-11-24"), ("no_resources", 2, "2026-11-24")])
        self.assertEqual(payload["seen"][0]["ask"], "What happens at the customer if they do not solve this in the next six months?")
        self.assertEqual(codes(payload["findings"], "ask"), ["signal_seen", "signal_seen"])
        self.assertIn("A sign appeared in 2 of the calls: The pain is a", payload["findings"][0]["text"])
        self.assertNotIn("score", payload)
        self.assertEqual(self.ask("signals", "--lead", other)["seen"][0]["id"], "no_trigger")

    def test_a_lead_with_no_signs(self):
        lead = self.add_lead()
        self.debrief(lead, *FULL)
        payload = self.ok("signals", "--lead", lead)
        self.assertEqual((payload["calls"], payload["seen"], payload["findings"]), (1, [], []))
        self.assertEqual(self.ok("signals", "--lead", self.add_lead("Bolt", "sme"))["calls"], 0)

    def test_the_founder_decides_and_the_reason_is_kept(self):
        lead = self.add_lead()
        self.debrief(lead, *FULL, "signals=vitamin")
        self.ok("stop", "--write", "--lead", lead, "--kind", "deferred", "--reason", "timing", "--revisit", "2027-03-01")
        payload = self.ask("signals", "--lead", lead)
        self.assertEqual(payload["stopped"], {"kind": "deferred", "reason": "timing", "date": self.TODAY, "at_stage": "talked",
                                              "revisit": "2027-03-01"})


class UsageTest(CallCase):
    def test_a_command_about_one_lead_needs_the_lead(self):
        for command in ("sheet", "prep", "debrief", "note", "setup"):
            self.assertTrue(self.refused(command).startswith("usage: call"), command)


class ListsTest(CallCase):
    def test_the_lists_the_skill_shows(self):
        self.assertEqual([row["id"] for row in self.ok("structure")["items"]], ["open", "discovery", "pitch", "next"])
        self.assertEqual([row["id"] for row in self.ok("postmortem")["items"]], ["need", "authority", "budget", "timeline", "confidence"])
        self.assertEqual([row["id"] for row in self.ok("backup")["items"]], ["ceo", "cto", "advisors"])
        parties = self.ok("parties", "--lang", "en")["items"]
        self.assertEqual([row["id"] for row in parties], ["legal", "rnd_it", "users", "hr"])
        self.assertEqual(sorted(parties[0]), ["id", "objection", "response", "text"])


if __name__ == "__main__":
    unittest.main()
