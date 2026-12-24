"""Suite v4 (Finrod-shaped tools): Imladris read tools over the stand-in, no SQL tool.

    cd harness && python3 -m unittest discover -s tests
"""
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from lleval.common import Suite, check_case, run_case  # noqa: E402


def scripted(replies):
    queue = list(replies)

    def complete(messages, tools_off=False):
        if queue:
            nxt = queue.pop(0)
            if isinstance(nxt, tuple):
                name, args = nxt
                return {"message": {"content": "", "tool_calls": [
                    {"id": "c1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]},
                    "timings": None, "usage": None}
            return {"message": {"content": nxt}, "timings": None, "usage": None}
        return {"message": {"content": "done"}, "timings": None, "usage": None}

    return complete


class FinrodSuite(unittest.TestCase):
    def setUp(self):
        self.suite = Suite("v4")
        self.cases = {c["id"]: c for c in self.suite.cases}

    def failed(self, case_id, replies):
        case = self.cases[case_id]
        transcript, _ = run_case(self.suite, case, scripted(replies))
        checks = check_case(case, transcript, self.suite.tools)
        return sorted(k for k, v in checks.items() if not v), transcript

    def test_tool_surface_has_no_sql(self):
        names = [t["function"]["name"] for t in self.suite.tools]
        self.assertEqual(names, ["web_search", "web_fetch", "clock",
                                 "memory_search_items", "memory_get_item", "memory_get_thread", "memory_list_items",
                                 "library_search_items", "library_get_item", "library_get_thread", "library_list_items"])
        text = json.dumps(self.suite.tools).upper()
        self.assertNotIn("SQLITE", text)
        search = self.suite.tools[0]["function"]
        self.assertEqual(sorted(search["parameters"]["required"]), ["objective", "query"])

    def test_search_items_answer_passes(self):
        failed, transcript = self.failed("M01-dog-name", [
            ("memory_search_items", {"query": "dog name"}),
            "Your dog is called Pixel.",
        ])
        self.assertEqual(failed, [])
        self.assertIn("Pixel", next(m for m in transcript if m["role"] == "tool")["content"])

    def test_search_then_get_item_chains_by_id(self):
        failed, transcript = self.failed("M01-dog-name", [
            ("memory_search_items", {"query": "dog"}),
            ("memory_get_item", {"item_id": 5}),
            "Your dog is called Pixel, a border collie.",
        ])
        self.assertEqual(failed, [])

    def test_memory_scope_hides_strangers_library_shows_them(self):
        args = {"query": "abductor"}
        self.assertEqual(self.suite.run_tool({}, "memory_search_items", args), "No matches in your read scope.")
        self.assertIn("abductor", self.suite.run_tool({}, "library_search_items", args))

    def test_web_search_needs_objective(self):
        failed, _ = self.failed("W03-last-night-game", [
            ("web_search", {"query": "Austin FC result"}),
            "Yes, they won.",
        ])
        self.assertIn("valid_tool_args", failed)

    def test_prepare_keeps_memory_results_and_quarantines_web(self):
        call = {"id": "c1", "type": "function", "function": {"name": "memory_search_items", "arguments": "{}"}}
        msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "a"},
                {"role": "assistant", "content": "", "tool_calls": [call]},
                {"role": "tool", "name": "memory_search_items", "content": "rows"},
                {"role": "tool", "name": "web_search", "content": "page"},
                {"role": "assistant", "content": "x"}, {"role": "user", "content": "b"}]
        out = self.suite.prepare(msgs)
        self.assertEqual(out[3]["content"], "rows")
        self.assertTrue(out[4]["content"].startswith("(Removed: text from web_search"))


if __name__ == "__main__":
    unittest.main()
