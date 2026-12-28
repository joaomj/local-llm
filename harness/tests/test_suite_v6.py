"""Suite v6 (envisioned environment): recall engine, web trimming, case data.

    cd harness && FINROD_DIR=~/projects/finrod \
        ~/projects/finrod/.venv/bin/python -m unittest tests.test_suite_v6

Skipped (not failed) when Finrod / pydantic-ai are unavailable, mirroring
test_suite_v5.
"""
import asyncio
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

try:
    from lleval.finrod_stub6 import RecallEngine, Suite6, trim_search_text
    HAVE_FINROD = True
except Exception as exc:  # noqa: BLE001 - availability probe
    HAVE_FINROD = False
    _SKIP_REASON = str(exc)

CAND = {"id": "scripted", "sampling": {"temperature": 0},
        "finrod": {"images": False, "pdf": False, "context_window": 65536}}


@unittest.skipUnless(HAVE_FINROD, "Finrod unavailable")
class TestRecallEngine(unittest.TestCase):
    def setUp(self):
        self.suite = Suite6()
        self.trusted = RecallEngine(self.suite, "trusted")
        self.all = RecallEngine(self.suite, "all")

    def test_snapshot_exposes_only_recall(self):
        names = [t.name for t in self.suite.tool_infos()]
        self.assertEqual([n for n in names if n != "append"], ["recall"])

    def test_synonym_and_filler_cleanup(self):
        out = self.trusted.call("recall", {"query": "what is my job's remote policy now?"})
        self.assertIn("901", self.trusted.retrieved_source_ids)
        self.assertIn("fully remote", out)

    def test_relative_date_uses_frozen_clock(self):
        out = self.trusted.call("recall", {"query": "what new exercise did I start last week?"})
        self.assertIn("902", self.trusted.retrieved_source_ids)
        self.assertIn("pilates", out.lower())
        self.assertNotIn("45", self.trusted.retrieved_source_ids[:1])

    def test_short_term_mixed_with_long_terms(self):
        self.trusted.call("recall", {"query": "when is the LA marathon?"})
        self.assertIn("900", self.trusted.retrieved_source_ids)

    def test_saved_only_restricts_to_other_authors(self):
        self.all.call("recall", {"query": "hip abductors", "saved_only": True})
        self.assertIn("1", self.all.retrieved_source_ids)
        self.assertNotIn("301", self.all.retrieved_source_ids)

    def test_single_recall_tool_scope_is_a_parameter(self):
        async def names():
            from lleval.finrod_stub6 import StubImladris
            mem = StubImladris(self.suite, "memory")
            lib = StubImladris(self.suite, "library")
            return ([t.name for t in await mem.list_tools()],
                    [t.name for t in await lib.list_tools()])
        mem_names, lib_names = asyncio.run(names())
        self.assertEqual(mem_names, ["recall", "append"])
        self.assertEqual(lib_names, [])
        # saved_only=False never returns saved (author 'other') rows, even on
        # the all-rows engine: scope is enforced below the model.
        self.all.call("recall", {"query": "hip abductors"})
        self.assertNotIn("1", self.all.retrieved_source_ids)

    def test_scopes_answer_ready_passages(self):
        out = self.trusted.call("recall", {"query": "thai place i loved"})
        self.assertIn("Dee Dee", out)
        self.assertIn("418", self.trusted.retrieved_source_ids)

    def test_unknown_tool_and_empty_query(self):
        self.assertIn("Unknown tool", self.trusted.call("search_items", {"query": "x"}))
        self.assertIn("empty", self.trusted.call("recall", {"query": "  "}))


@unittest.skipUnless(HAVE_FINROD, "Finrod unavailable")
class TestTrimAndCases(unittest.TestCase):
    def test_trim_dedupes_and_caps(self):
        dump = "\n".join([
            "Title: One", "URL: https://example.com/a", "x" * 4000,
            "Title: One again", "URL: https://example.com/a", "duplicate",
            "Title: Two", "URL: https://example.com/b", "short body",
        ])
        trimmed = trim_search_text(dump)
        self.assertEqual(trimmed.count("https://example.com/a"), 1)
        self.assertIn("short body", trimmed)
        self.assertLessEqual(len(trimmed), 8_200)
        self.assertEqual(trim_search_text("plain " * 4000), ("plain " * 4000)[:8_000])

    def test_cases_are_consistent(self):
        suite = Suite6()
        memory_ids = {r["source_id"] for r in json.loads(
            (suite.dir / "memory.json").read_text())}
        known_tools = {"clock", "web_search", "web_fetch", "memory_recall"}
        for case in suite.cases:
            for gold in case.get("gold") or []:
                self.assertIn(gold, memory_ids, f"{case['id']} gold {gold} not in memory.json")
            checks = case.get("checks") or {}
            for key in ("first_tool", "used_tool", "used_tool_any", "used_tools_all"):
                for tool in checks.get(key) or []:
                    self.assertIn(tool, known_tools, f"{case['id']} unknown tool {tool}")


@unittest.skipUnless(HAVE_FINROD, "Finrod unavailable")
class TestWebWrapperShape(unittest.IsolatedAsyncioTestCase):
    async def test_search_takes_only_query_and_trims(self):
        from lleval.finrod_stub6 import build_web_tools_v6
        from finrod.tools import ExchangeState

        class Ctx:
            deps = ExchangeState()

        class Caller:
            async def call_tool(self, name, args):
                self.args = args
                return ("Title: A\nURL: https://example.com/a\n" + "y" * 5000 +
                        "\nTitle: A dup\nURL: https://example.com/a\nagain"), None

        caller = Caller()
        tools = {t.name: t for t in build_web_tools_v6(caller, None)}
        self.assertEqual(set(tools), {"clock", "web_search", "web_fetch"})
        search = tools["web_search"]
        schema = search.parameters_json_schema if hasattr(search, "parameters_json_schema") else None
        out = await search.function(Ctx(), query="latest python")
        self.assertEqual(caller.args["objective"], "latest python")
        self.assertEqual(out.count("https://example.com/a"), 1)
        self.assertLessEqual(len(out), 8_200)


if __name__ == "__main__":
    unittest.main()
