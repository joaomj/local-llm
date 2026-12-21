"""Suite v3 (neutral tools): no SQL anywhere, plain-word memory, same automatic checks as v2.

    cd harness && python3 -m unittest discover -s tests
"""
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from lleval.common import Suite, check_case, run_case  # noqa: E402


def scripted(replies):
    """A complete() stand-in: play back (tool_name, args) replies, then a final text."""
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


class NeutralSuite(unittest.TestCase):
    def setUp(self):
        self.suite = Suite("v3")
        self.cases = {c["id"]: c for c in self.suite.cases}

    def failed(self, case_id, replies):
        case = self.cases[case_id]
        transcript, _ = run_case(self.suite, case, scripted(replies))
        checks = check_case(case, transcript, self.suite.tools)
        return sorted(k for k, v in checks.items() if not v), transcript

    def test_no_sql_in_neutral_tools(self):
        text = json.dumps(self.suite.tools).upper()
        self.assertNotIn("SELECT", text)
        self.assertNotIn("SQLITE", text)
        names = [t["function"]["name"] for t in self.suite.tools]
        self.assertEqual(names, ["search_web", "fetch_url", "memory_search", "get_datetime"])

    def test_memory_search_is_plain_words_not_params(self):
        failed, transcript = self.failed("M01-dog-name", [
            ("memory_search", {"query": "dog name"}),
            "Your dog is called Pixel.",
        ])
        self.assertEqual(failed, [])
        tool = next(m for m in transcript if m["role"] == "tool")
        self.assertIn("Pixel", tool["content"])

    def test_weather_case_passes_from_fixture(self):
        failed, _ = self.failed("W01-weather", [
            ("search_web", {"query": "Austin weather tomorrow"}),
            "Tomorrow will be partly cloudy, high 68F ([weather](https://weather.com/weather/tenday/l/Austin+TX)).",
        ])
        self.assertEqual(failed, [])

    def test_unknown_memory_must_not_invent(self):
        failed, _ = self.failed("M02-unknown-memory", [
            ("memory_search", {"query": "trip to japan"}),
            "I could not find anything about a trip to Japan in what you told me.",
        ])
        self.assertEqual(failed, [])

    def test_repeated_identical_call_is_a_doomloop_not_a_hang(self):
        failed, transcript = self.failed("W01-weather", [
            ("search_web", {"query": "weather"}),
            ("search_web", {"query": "weather"}),
            ("search_web", {"query": "weather"}),
            ("search_web", {"query": "weather"}),
            ("search_web", {"query": "weather"}),
        ])
        self.assertIn("no_doomloop", failed)
        self.assertTrue(any(m.get("doomloop") for m in transcript))

    def test_system_prompt_variant_loads(self):
        for name in ("system-a1.md", "system-a2.md", "system-toolforced.md"):
            variant = Suite("v3", name)
            self.assertEqual(variant.system, (self.suite.dir / name).read_text().strip())
            self.assertNotEqual(variant.system, self.suite.system)

    def test_vibes_cases_load_with_expectations(self):
        self.assertEqual(len(self.suite.vibes), 12)
        for case in self.suite.vibes:
            self.assertTrue(case["turns"])
            self.assertTrue(case["expect"])
            self.assertNotIn("checks", case)  # vibes are judged blind, not auto-checked


if __name__ == "__main__":
    unittest.main()
