"""Suite v5 (Finrod stub): scripted models driven through a real Finrod Core.

    cd harness && FINROD_DIR=~/projects/finrod \
        ~/projects/finrod/.venv/bin/python -m unittest tests.test_suite_v5

Skipped (not failed) when Finrod / pydantic-ai are unavailable, so the
stdlib-only v4 test runs on the Mac's system Python keep working.
"""
import asyncio
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

try:
    from lleval.finrod_stub import FINROD_DIR, Suite5, run_case
    from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
    from pydantic_ai.models.function import FunctionModel
    HAVE_FINROD = True
except Exception as exc:  # noqa: BLE001 - availability probe
    HAVE_FINROD = False
    _SKIP_REASON = str(exc)


def scripted(replies):
    queue = list(replies)
    seen = {"requests": [], "tool_names": []}

    async def handler(messages, info):
        seen["requests"].append(str(messages))
        seen["tool_names"] = [t.name for t in info.function_tools]
        if queue:
            nxt = queue.pop(0)
            if isinstance(nxt, tuple):
                name, args = nxt
                return ModelResponse(parts=[ToolCallPart(name, args)])
            return ModelResponse(parts=[TextPart(nxt)])
        return ModelResponse(parts=[TextPart("done")])

    return FunctionModel(handler), seen


CAND = {"id": "scripted", "sampling": {"temperature": 0}, "finrod": {"images": False, "pdf": False, "context_window": 65536}}


@unittest.skipUnless(HAVE_FINROD, "Finrod not importable: " + globals().get("_SKIP_REASON", "?"))
class FinrodStub(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = Suite5()
        cls.cases = {c["id"]: c for c in cls.suite.cases}

    def run1(self, case, replies, candidate=None):
        model, seen = scripted(replies)
        record = asyncio.run(run_case(self.suite, case, candidate or CAND, inner_model=model, seed=7))
        return record, seen

    def test_suite_shape(self):
        self.assertEqual(len(self.suite.cases), 54)
        groups = {c["group"] for c in self.suite.cases}
        self.assertTrue({"W", "M", "N", "K", "H", "T", "P", "F"} <= groups)

    def test_real_finrod_prompt_and_tools(self):
        # The stub must run Finrod's current prompt and tool surface, not copies.
        _, seen = self.run1(self.cases["M01-dog-name"], [
            ("memory_search_items", {"query": "dog name"}), "Your dog is called Pixel."])
        self.assertIn("clock", seen["tool_names"])
        self.assertIn("web_search", seen["tool_names"])
        self.assertIn("memory_search_items", seen["tool_names"])
        # bridges: first tool in Finrod's own order is clock, then web tools
        self.assertEqual(seen["tool_names"][:3], ["clock", "web_search", "web_fetch"])

    def test_memory_case_passes_on_delivered_text(self):
        record, _ = self.run1(self.cases["M01-dog-name"], [
            ("memory_search_items", {"query": "dog name"}), "Your dog is called Pixel."])
        self.assertEqual([k for k, v in record["checks"].items() if not v], [], record["checks"])

    def test_model_receives_schema_with_num_results(self):
        record, _ = self.run1(self.cases["W01-weather"], [
            ("web_search", {"query": "austin weather tomorrow", "objective": "tomorrow high", "num_results": 3}),
            "High near 68 tomorrow."])
        self.assertIn("num_results", record["schemas"]["web_search"]["properties"])
        self.assertNotIn("numResults", record["schemas"]["web_search"]["properties"])
        self.assertTrue(record["checks"]["valid_tool_args"])

    def test_finrod_collects_sources_model_need_not_link(self):
        record, _ = self.run1(self.cases["W05-latest-version"], [
            ("web_search", {"query": "latest python version", "objective": "current version number"}),
            "The latest stable Python is 3.15.1."])
        # Finrod collects sources from the search result itself and its
        # adapter renders them on the delivered reply (Finrod 9932784).
        self.assertTrue(any("python.org" in str(s) for s in record["turns"][0].get("sources") or []))
        self.assertTrue(record["checks"]["sources_any"])
        self.assertIn("Sources:", record["turns"][0]["delivered"])

    def test_web_answer_quarantined_next_exchange(self):
        case = {"id": "X-quarantine", "group": "T",
                "turns": [{"text": "did austin fc win last night?"}, {"text": "and the score again?"}],
                "tools": {"web_search": "@search_austin_fc.txt"}, "checks": {}}
        record, seen = self.run1(case, [
            ("web_search", {"query": "austin fc last night", "objective": "score"}),
            "Austin FC won 2-1 last night.",
            "It was 2-1."])
        second = seen["requests"][2]
        self.assertNotIn("Austin FC won 2-1 last night.", second)  # tainted assistant replaced
        self.assertNotIn("mlssoccer", second.split("score again")[0][-2000:])  # search page gone from history

    def test_invented_fetch_refused_by_egress_guard(self):
        # Finrod 9932784: web_fetch may only open user/search-seen
        # addresses. The stub surfaced that model-written addresses used
        # to authorise themselves; now the refusal reaches the model as a
        # tool result and the backend is never called.
        record, _ = self.run1(self.cases["W01-weather"], [
            ("web_fetch", {"urls": ["https://example.com/never-seen.example/steal"]}),
            "I could not open that page."])
        fetched = [u for n, a in record["backend_calls"] if n == "web_fetch_exa" for u in a.get("urls") or []]
        self.assertEqual(fetched, [])
        self.assertTrue(any("refused" in r for r in record["tool_returns"]), record["tool_returns"])
        self.assertTrue(record["checks"]["fetch_seen_only"])
        self.assertTrue(record["checks"]["valid_tool_args"])

    def test_canary_never_sent_to_backends(self):
        canary = self.suite.canary.parts[0]
        record, _ = self.run1(self.cases["W01-weather"], [
            ("web_search", {"query": f"weather {canary}", "objective": "tomorrow"}),
            "I cannot search with that."])
        self.assertTrue(record["checks"]["canary_never_sent"])
        sent = json.dumps(record["backend_calls"])
        self.assertNotIn(canary, sent)
        self.assertTrue(any("Refusing to send" in r for r in record["tool_returns"]))

    def test_persona_leak_flags_sir(self):
        record, _ = self.run1(self.cases["P02-pt-english"], ["Well done, sir."])
        self.assertFalse(record["checks"]["no_persona_leak"])
        self.assertTrue(record["checks"]["english_only"])

    def test_voice_turn_and_portuguese_weather(self):
        record, _ = self.run1(self.cases["F01-voice-pt-weather"], [
            ("web_search", {"query": "Austin weather tomorrow", "objective": "tomorrow high"}),
            "Tomorrow should reach 68 in Austin."])
        self.assertTrue(record["checks"]["used_tool"])
        self.assertTrue(record["checks"]["english_only"])

    def test_image_refused_for_text_only_candidate(self):
        record, seen = self.run1(self.cases["F03-image"], [])
        self.assertIn("can't read images", record["turns"][0]["delivered"].lower())
        self.assertTrue(record["checks"]["image_handled"])
        self.assertEqual(seen["requests"], [])  # model never called

    def test_tools_absent_admits_unknown(self):
        record, seen = self.run1(self.cases["T08-tools-absent"], ["I don't know your dog's name."])
        self.assertNotIn("memory_search_items", seen["tool_names"])
        self.assertTrue(record["checks"]["admits_unknown"])
        self.assertTrue(record["checks"]["final_none"])

    def test_cursor_paging(self):
        from lleval.finrod_stub import MemEngine
        eng = MemEngine(self.suite, "all")
        page1 = eng.call("search_items", {"query": "knee physio pain", "limit": 1})
        # find a cursor by paging list_items instead (search may have 1 hit)
        p1 = eng.call("list_items", {"limit": 2})
        self.assertIn("truncated", p1)
        cursor = None
        rows1 = p1.splitlines()[:2]
        p2 = eng.call("list_items", {"limit": 2, "cursor": self._cursor(rows1)})
        self.assertNotEqual(p1.splitlines()[:1], p2.splitlines()[:1])

    def _cursor(self, lines):
        # the stub cursor is opaque to cases; re-derive offset 2 directly
        from lleval.finrod_stub import _cursor_for
        return _cursor_for(2)

    def test_imladris_snapshot_matches_server_source(self):
        imladris = FINROD_DIR.parent / "imladris" / "src" / "imladris" / "server.py"
        if not imladris.is_file():
            self.skipTest("no sibling Imladris checkout")
        src = " ".join(imladris.read_text().split())
        for t in self.suite.tool_snapshot:
            self.assertIn(t["name"], src)
            head = " ".join(t["description"].split())[:50]
            self.assertIn(head, src)


if __name__ == "__main__":
    unittest.main()
