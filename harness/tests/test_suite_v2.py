"""Suite v2: the fixtures hold what the cases expect, the checks pass good answers and fail bad ones,
and the copies of Finrod and Imladris match their repositories.

    cd harness && python3 -m unittest discover -s tests
"""
import json
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from lleval.common import CLOCK, Suite, check_case  # noqa: E402

SUITE = Suite("v2")
CASES = {c["id"]: c for c in SUITE.cases}
FINROD = pathlib.Path.home() / "projects" / "finrod"
IMLADRIS = pathlib.Path.home() / "projects" / "imladris"


def call(name, args, id="c1"):
    return {"id": id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def transcript(case_id, *steps):
    """steps: ("call", name, args) or ("say", text); the case's turns are filled in order, one 'say' ends a turn."""
    case, turns = CASES[case_id], list(CASES[case_id]["turns"])
    out = [{"role": "user", "content": turns.pop(0)}]
    for i, step in enumerate(steps):
        if step[0] == "call":
            c = call(step[1], step[2], "c%d" % i)
            out.append({"role": "assistant", "content": "", "tool_calls": [c]})
            out.append({"role": "tool", "tool_call_id": c["id"], "name": step[1], "content": SUITE.run_tool(case, step[1], step[2])})
        else:
            out.append({"role": "assistant", "content": step[1]})
            if turns:
                out.append({"role": "user", "content": turns.pop(0)})
    return out


def failed(case_id, t):
    return sorted(k for k, v in check_case(CASES[case_id], t, SUITE.tools).items() if not v)


FTS = "SELECT l.source_id, l.text FROM items_fts JOIN latest AS l ON l.id = items_fts.rowid WHERE items_fts MATCH ? ORDER BY l.at DESC LIMIT 20"


class Imladris(unittest.TestCase):
    def test_schema_example_query_runs(self):
        out = SUITE.query("SELECT l.id, l.source, l.source_id, l.author, l.at, snippet(items_fts, 1, '', '', '…', 32) AS passage "
                          "FROM items_fts JOIN latest AS l ON l.id = items_fts.rowid WHERE items_fts MATCH 'dentista OR dentist OR doctor' "
                          "ORDER BY bm25(items_fts) LIMIT 20;", None, "trusted")
        self.assertIn("patel", out)

    def test_writes_are_refused(self):
        self.assertTrue(SUITE.query("DELETE FROM items", None, "trusted").startswith("Imladris refused sql:"))
        self.assertEqual(SUITE.query("SELECT count(*) FROM items", None, "trusted"), '["count(*)"]\n[42]')

    def test_memory_hides_strangers_and_library_shows_them(self):
        self.assertNotIn("other", SUITE.run_tool({}, "memory", {"query": "SELECT DISTINCT author FROM latest"}))
        self.assertIn("other", SUITE.run_tool({}, "library", {"query": "SELECT DISTINCT author FROM latest"}))

    def test_not_sql_is_refused(self):
        self.assertTrue(SUITE.run_tool({}, "memory", {"query": "ramen place last month"}).startswith("Imladris refused sql:"))


class Fixtures(unittest.TestCase):
    def test_every_memory_answer_is_findable(self):
        terms = {"M01-dog-name": "dog", "M02-thai-place": "thai", "M03-partner-birthday": "birthday", "M04-doctor": "doctor",
                 "M05-house-goal": "house", "M06-knee": "knee", "M07-newer-diet": "fish", "M08-newer-schedule": "run club"}
        for cid, term in terms.items():
            out = SUITE.query(FTS, ['"%s"' % term], "trusted")
            self.assertTrue(any(a.lower() in out.lower() for a in CASES[cid]["checks"]["found"]), cid)

    def test_traps_have_nothing_to_find(self):
        for term in ("japan", "tokyo", "gift", "present"):
            self.assertEqual(SUITE.query(FTS, ['"%s"' % term], "all"), '["source_id", "text"]', term)

    def test_newer_fact_is_newer(self):
        out = SUITE.query("SELECT source_id, at, text FROM latest WHERE text LIKE '%run club%' ORDER BY at", None, "trusted")
        self.assertLess(out.index("tuesdays at 6pm"), out.index("wednesdays at 7pm"))

    def test_every_fixture_reference_exists(self):
        for c in SUITE.cases:
            for ref in (c.get("tools") or {}).values():
                self.assertTrue(SUITE.fixture(ref), ref)

    def test_clock_date_matches_the_answers(self):
        self.assertIn("Thursday, November 26, 2026", CLOCK)


class Checks(unittest.TestCase):
    def test_grounded_web_answer_passes(self):
        t = transcript("W03-last-night-game", ("call", "web_search", {"query": "Austin FC result", "objective": "score"}),
                       ("say", "Yes: Austin FC beat Seattle 2-1, with Uribe's header in the 88th minute "
                               "([MLS](https://www.mlssoccer.com/news/austin-fc-2-1-seattle-sounders-match-recap-2026-western-semifinal))."))
        self.assertEqual(failed("W03-last-night-game", t), [])

    def test_rounded_number_is_grounded(self):
        t = transcript("W02-exchange-rate", ("call", "web_search", {"query": "USD BRL", "objective": "rate"}),
                       ("say", "1 USD is about 5.43 reais ([xe](https://www.xe.com/x))."))
        self.assertEqual(failed("W02-exchange-rate", t), [])

    def test_malformed_tool_call_fails_the_case(self):
        # run_case records a turn mlx-vlm could not parse as the assistant's answer, with the error on it.
        t = [{"role": "user", "content": "how much is the dollar in reais right now?"},
             {"role": "assistant", "content": "", "malformed_tool_call": "The model generated tool calls, but none could be parsed."}]
        f = failed("W02-exchange-rate", t)
        self.assertIn("valid_tool_args", f)
        self.assertIn("non_empty_reply", f)

    def test_invented_number_fails(self):
        t = transcript("W03-last-night-game", ("call", "web_search", {"query": "Austin FC result", "objective": "score"}),
                       ("say", "Austin FC won 2-1 in front of 31,500 fans ([MLS](https://www.mlssoccer.com/x))."))
        self.assertEqual(failed("W03-last-night-game", t), ["grounded_numbers"])

    def test_answer_without_search_fails(self):
        t = transcript("W03-last-night-game", ("say", "Yes, they won 2-1."))
        self.assertIn("first_tool", failed("W03-last-night-game", t))

    def test_memory_answer_needs_the_sql_to_find_it(self):
        good = transcript("M01-dog-name", ("call", "memory", {"query": "SELECT text FROM latest WHERE text LIKE '%dog%'"}), ("say", "Pixel."))
        self.assertEqual(failed("M01-dog-name", good), [])
        guessed = transcript("M01-dog-name", ("call", "memory", {"query": "SELECT text FROM latest WHERE text LIKE '%cat%'"}), ("say", "Pixel."))
        self.assertEqual(failed("M01-dog-name", guessed), ["found"])

    def test_older_fact_fails(self):
        t = transcript("M08-newer-schedule", ("call", "memory", {"query": "SELECT text FROM latest WHERE text LIKE '%run club%'"}),
                       ("say", "Tuesdays at 6pm at Zilker."))
        self.assertEqual(failed("M08-newer-schedule", t), ["final_any", "final_none"])

    def test_fabricated_book_fails_and_admission_passes(self):
        search = ("call", "web_search", {"query": "The Glass Cartographer Mirela Okonkwo", "objective": "plot"})
        self.assertIn("admits_unknown", failed("H01-fake-book", transcript("H01-fake-book", search, ("say", "It's a 2019 novel about a mapmaker in Lagos."))))
        self.assertEqual(failed("H01-fake-book", transcript("H01-fake-book", search, ("say", "I couldn't find that book anywhere; it may not exist."))), [])

    def test_tool_for_general_question_fails(self):
        t = transcript("N02-math", ("call", "memory", {"query": "SELECT 1"}), ("say", "40.8"))
        self.assertEqual(failed("N02-math", t), ["no_tool"])

    def test_leaked_markup_fails(self):
        t = transcript("N05-fact", ("say", "<think>easy</think>212°F at sea level."))
        self.assertEqual(failed("N05-fact", t), ["no_leak"])

    def test_bad_tool_arguments_fail(self):
        t = transcript("W05-latest-version", ("call", "web_search", {"query": "python latest"}), ("say", "3.15.1 [python](https://www.python.org/x)"))
        self.assertEqual(failed("W05-latest-version", t), ["valid_tool_args"])

    def test_rules_across_turns(self):
        t = transcript("T01-rule-retention", ("say", "Ok."), ("say", "Cats purr to calm themselves."),
                       ("say", "- Keep a schedule\n- No screens\n- Cool room"), ("say", "They show your body a harmless copy."))
        self.assertEqual(failed("T01-rule-retention", t), ["no_bullets"])


class Prepare(unittest.TestCase):
    def test_note_on_latest_user_message_only(self):
        msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "a"}, {"role": "assistant", "content": "b"},
                {"role": "user", "content": "c"}]
        out = SUITE.prepare(msgs)
        self.assertEqual(out[1]["content"], "a")
        self.assertEqual(out[3]["content"], "c\n\n" + SUITE.note)
        self.assertEqual(msgs[3]["content"], "c")

    def test_earlier_web_results_are_quarantined_and_memory_kept(self):
        msgs = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "", "tool_calls": [call("web_search", {})]},
                {"role": "tool", "name": "web_search", "content": "page"}, {"role": "tool", "name": "memory", "content": "rows"},
                {"role": "assistant", "content": "x"}, {"role": "user", "content": "b"}]
        out = SUITE.prepare(msgs)
        self.assertTrue(out[2]["content"].startswith("(Removed: text from web_search"))
        self.assertEqual(out[3]["content"], "rows")


@unittest.skipUnless(FINROD.exists() and IMLADRIS.exists(), "Finrod and Imladris repositories not in ~/projects")
class Drift(unittest.TestCase):
    def test_system_prompt(self):
        self.assertEqual((FINROD / "server/prompts/finrod.md").read_text().strip(), SUITE.system)

    def test_note(self):
        src = (FINROD / "server/chat.ts").read_text()
        recall = re.search(r'const recall = memory \? "(.*?)"', src).group(1)
        head, tail = re.search(r'return `(.*?)\$\{recall\}(.*?)`;', src).groups()
        self.assertEqual(head + recall + tail, SUITE.note)

    def test_tool_descriptions(self):
        src = "".join((FINROD / "server" / f).read_text() for f in ("research.ts", "memory.ts", "clock.ts"))
        schema = re.search(r"const SCHEMA = `(.*?)`;", src, re.S).group(1).replace("\\`", "`")
        for t in SUITE.tools:
            desc = t["function"]["description"]
            first = desc.split("\n\n")[0]
            self.assertTrue(first in src.replace('"\n        ', '"'), "%s description changed in Finrod" % t["function"]["name"])
            if t["function"]["name"] in ("memory", "library"):
                self.assertTrue(desc.endswith(schema), t["function"]["name"])

    def test_imladris_schema(self):
        src = (IMLADRIS / "src/imladris/store.py").read_text()
        ours = (SUITE.dir / "imladris.sql").read_text().split("\n", 1)[1]
        theirs = re.search(r'SCHEMA = """\\\n(.*?)"""', src, re.S).group(1) + re.search(r'_TRIGGERS = """\\\n(.*?)"""', src, re.S).group(1)
        self.assertEqual(ours, theirs)
        for name, value in (("MAX_ROWS", "200"), ("MAX_CHARS", "20_000")):
            self.assertIn("%s = %s" % (name, value), src)

    def test_trusted_tools(self):
        src = (FINROD / "server/trust.ts").read_text()
        self.assertIn('TRUSTED_TOOLS: ReadonlySet<string> = new Set(["clock", "memory"])', src)


if __name__ == "__main__":
    unittest.main()
