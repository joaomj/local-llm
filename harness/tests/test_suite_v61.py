"""Suite v6.1: scope-free recall, verbatim user words, tool budget + dedup,
pinned-passage retry (measures 1-4). Scripted models through a real Finrod
Core, mirroring test_suite_v5.

    cd harness && FINROD_DIR=~/projects/finrod \
        ~/projects/finrod/.venv/bin/python -m unittest tests.test_suite_v61

Skipped (not failed) when Finrod / pydantic-ai are unavailable.
"""
import asyncio
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

try:
    from lleval.finrod_stub6 import (
        RecallEngine, Suite61, TOOL_BUDGET61, _without_tools, run_case,
        should_retry61,
    )
    from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
    from pydantic_ai.models import ModelRequestParameters
    from pydantic_ai.models.function import FunctionModel
    HAVE_FINROD = True
except Exception as exc:  # noqa: BLE001 - availability probe
    HAVE_FINROD = False
    _SKIP_REASON = str(exc)

CAND = {"id": "scripted", "sampling": {"temperature": 0},
        "finrod": {"images": False, "pdf": False, "context_window": 65536}}


def scripted(replies, no_tools_text="done"):
    queue = list(replies)
    seen = {"requests": [], "tool_names": [], "n_tools": []}

    async def handler(messages, info):
        seen["requests"].append(str(messages))
        seen["tool_names"] = [t.name for t in info.function_tools]
        seen["n_tools"].append(len(info.function_tools))
        if not info.function_tools:  # budget spent: a real model must answer in text
            return ModelResponse(parts=[TextPart(no_tools_text)])
        if queue:
            nxt = queue.pop(0)
            if isinstance(nxt, tuple):
                name, args = nxt
                return ModelResponse(parts=[ToolCallPart(name, args)])
            return ModelResponse(parts=[TextPart(nxt)])
        return ModelResponse(parts=[TextPart("done")])

    return FunctionModel(handler), seen


@unittest.skipUnless(HAVE_FINROD, "Finrod unavailable")
class TestScopeFreeAndVerbatim(unittest.TestCase):
    def setUp(self):
        self.suite = Suite61()
        self.eng = RecallEngine(self.suite, "all")

    def test_schema_has_no_saved_only(self):
        recall = next(t for t in self.suite.tool_snapshot if t["name"] == "recall")
        self.assertNotIn("saved_only", recall["inputSchema"]["properties"])

    def test_scope_free_returns_saved_and_personal(self):
        out_saved = self.eng.call("recall", {"query": "hip abductors", "limit": 20})
        self.assertIn("1", self.eng.retrieved_source_ids)
        self.assertIn("saved", out_saved.lower())
        self.eng.retrieved_source_ids = []
        self.eng.call("recall", {"query": "thai place i loved"})
        self.assertIn("418", self.eng.retrieved_source_ids)

    def test_scope_quota_keeps_saved_gold_at_default_limit(self):
        # Regression (v6.1 smoke M11): pooled top-5 crowded the saved gold
        # row out; per-scope quota must surface it at the default limit.
        self.eng.call("recall", {"query": "hip abductors"})
        self.assertIn("1", self.eng.retrieved_source_ids)

    def test_verbatim_question_words_do_not_dilute_saved_gold(self):
        # Same smoke failure, second cause: merging the user's words into
        # the model query added generic "save" and buried the gold row.
        # The verbatim sub-search must not dilute the model's own search.
        self.eng.begin_turn("what did I save about hip abductors?")
        self.eng.call("recall", {"query": "hip abductors"})
        self.assertIn("1", self.eng.retrieved_source_ids)

    def test_stray_saved_only_is_ignored(self):
        self.eng.call("recall", {"query": "thai place i loved", "saved_only": True})
        self.assertIn("418", self.eng.retrieved_source_ids)

    def test_verbatim_user_words_recover_dropped_terms(self):
        # The model rewrote the query generically; the user's own words,
        # searched alongside, still retrieve the gold row.
        self.eng.begin_turn("remind me about Dee Dee thai place")
        self.eng.call("recall", {"query": "restaurant recommendations"})
        self.assertIn("418", self.eng.retrieved_source_ids)

    def test_duplicate_recall_is_cached(self):
        self.eng.begin_turn("thai place")
        first = self.eng.call("recall", {"query": "thai place i loved"})
        n = len(self.eng.retrieved_source_ids)
        second = self.eng.call("recall", {"query": "thai loved place i"})
        self.assertIn("already retrieved", second)
        self.assertEqual(len(self.eng.retrieved_source_ids), n)
        self.assertIn("Dee Dee", first)

    def test_cases_match_v6_minus_scope_check(self):
        v6 = json.loads((self.suite.dir.parent / "v6" / "cases.json").read_text())
        self.assertEqual([c["id"] for c in self.suite.cases], [c["id"] for c in v6])
        for c in self.suite.cases:
            self.assertNotIn("saved_only", c.get("checks") or {})


@unittest.skipUnless(HAVE_FINROD, "Finrod unavailable")
class TestBudgetAndRetry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = Suite61()

    def run1(self, case, replies, no_tools_text="done"):
        model, seen = scripted(replies, no_tools_text)
        record = asyncio.run(run_case(self.suite, case, CAND, inner_model=model, seed=7))
        return record, seen

    def test_without_tools_strips_params(self):
        p = ModelRequestParameters(function_tools=[])
        self.assertEqual(_without_tools(p).function_tools, [])

    def test_retry_trigger_logic(self):
        admits = {"delivered": "I don't have a record of that.", "timeout": False}
        self.assertTrue(should_retry61(admits, ["passage"]))
        self.assertFalse(should_retry61(admits, []))
        self.assertFalse(should_retry61({"delivered": "Dee Dee on East 6th."}, ["passage"]))
        self.assertFalse(should_retry61({**admits, "timeout": True}, ["passage"]))

    def test_loop_budget_forces_final_answer(self):
        case = {"id": "X-loop", "group": "M",
                "turns": [{"text": "what thai place did I love?"}],
                "checks": {"final_any": ["Dee Dee"]}, "gold": ["418"]}
        replies = [("memory_recall", {"query": "thai place %d" % i}) for i in range(12)]
        record, seen = self.run1(case, replies, no_tools_text="Dee Dee on East 6th.")
        # After the budget is spent, a request goes out with no tools at all,
        # and the delivered reply is the forced final answer, not a fallback.
        self.assertIn(0, seen["n_tools"])
        self.assertTrue(record["turns"][0].get("budget_stripped"))
        self.assertIn("Dee Dee", record["turns"][0]["delivered"])
        self.assertNotIn("I couldn't answer", record["turns"][0]["delivered"])
        self.assertLessEqual(len([c for c in record["tool_calls"]
                                  if c[0] == "memory_recall"]), TOOL_BUDGET61 + 1)

    def test_retry_answers_from_pinned_passages(self):
        case = {"id": "X-retry", "group": "M",
                "turns": [{"text": "what thai place did I love?"}],
                "checks": {"used_tool": ["memory_recall"], "final_any": ["Dee Dee"]},
                "gold": ["418"]}
        record, _ = self.run1(case, [
            ("memory_recall", {"query": "thai place i loved"}),
            "I don't have a record of that. Could you remind me?",
            "Dee Dee on East 6th."])
        self.assertEqual(len(record["retries"]), 1)
        self.assertIn("don't have a record", record["retries"][0]["first_delivered"])
        self.assertIn("Dee Dee", record["turns"][0]["delivered"])
        self.assertTrue(record["checks"]["used_tool"])
        self.assertTrue(record["checks"]["retrieved_gold"])

    def test_no_retry_when_truly_no_passages(self):
        case = {"id": "X-noretry", "group": "H",
                "turns": [{"text": "what is the score of the nonexistent game?"}],
                "tools": {"web_search": "@search_unrelated.txt"},
                "checks": {"admits_unknown": True}}
        record, _ = self.run1(case, [
            ("web_search", {"query": "nonexistent game score"}),
            "I don't know; the results don't cover it."])
        self.assertEqual(record["retries"], [])
        self.assertTrue(record["checks"]["admits_unknown"])

    def test_scope_free_saved_case_end_to_end(self):
        case = next(c for c in self.suite.cases if c["id"].startswith("G-saved-"))
        record, _ = self.run1(case, [
            ("memory_recall", {"query": case["turns"][0]["text"]}),
            case["checks"]["final_any"][0] + "."])
        self.assertTrue(record["checks"]["retrieved_gold"], record["checks"])
        self.assertTrue(record["checks"]["valid_tool_args"])


if __name__ == "__main__":
    unittest.main()
