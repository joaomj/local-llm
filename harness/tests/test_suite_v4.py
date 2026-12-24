"""Suite v4 (Finrod-shaped tools): memory_sql/library_sql over the Imladris stand-in.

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

    def test_tool_surface(self):
        names = [t["function"]["name"] for t in self.suite.tools]
        self.assertEqual(names, ["web_search", "web_fetch", "clock", "memory_sql", "library_sql"])
        search = self.suite.tools[0]["function"]
        self.assertEqual(sorted(search["parameters"]["required"]), ["objective", "query"])

    def test_memory_sql_finds_row_and_answers(self):
        failed, transcript = self.failed("M01-dog-name", [
            ("memory_sql", {"query": "SELECT text FROM latest WHERE text LIKE '%dog%'"}),
            "Your dog is called Pixel.",
        ])
        self.assertEqual(failed, [])
        self.assertIn("Pixel", next(m for m in transcript if m["role"] == "tool")["content"])

    def test_memory_sql_scope_hides_strangers(self):
        out = self.suite.run_tool({}, "memory_sql", {"query": "SELECT DISTINCT author FROM latest"})
        self.assertNotIn("other", out)
        out = self.suite.run_tool({}, "library_sql", {"query": "SELECT DISTINCT author FROM latest"})
        self.assertIn("other", out)

    def test_non_sql_is_refused(self):
        out = self.suite.run_tool({}, "memory_sql", {"query": "dog name"})
        self.assertTrue(out.startswith("Imladris refused sql:"), out)

    def test_web_search_needs_objective(self):
        failed, _ = self.failed("W03-last-night-game", [
            ("web_search", {"query": "Austin FC result"}),
            "Yes, they won.",
        ])
        self.assertIn("valid_tool_args", failed)

    def test_prepare_keeps_memory_sql_and_quarantines_web(self):
        call = {"id": "c1", "type": "function", "function": {"name": "memory_sql", "arguments": "{}"}}
        msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "a"},
                {"role": "assistant", "content": "", "tool_calls": [call]},
                {"role": "tool", "name": "memory_sql", "content": "rows"},
                {"role": "tool", "name": "web_search", "content": "page"},
                {"role": "assistant", "content": "x"}, {"role": "user", "content": "b"}]
        out = self.suite.prepare(msgs)
        self.assertEqual(out[3]["content"], "rows")
        self.assertTrue(out[4]["content"].startswith("(Removed: text from web_search"))


if __name__ == "__main__":
    unittest.main()
