"""Suite loading, Finrod's system prompt, and the tool loop shared by every runner.

Runs on Python 3.9 (the Mac mini's system Python), standard library only.
"""
import json
import pathlib
import re
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Run output lives at the repository root, next to the harness.
RESULTS = ROOT.parent / "results"
# Finrod has no limit on tool rounds; after this many, one last request without tools forces an answer.
MAX_TOOL_STEPS = 10

# What Finrod's tools return when a case has no fixture for them.
CLOCK = "Thursday, November 26, 2026 at 19:30 GMT-06:00 (America/Chicago)"


class Suite:
    def __init__(self, version):
        self.version = version
        self.dir = ROOT / "suite" / version
        fx = self.dir / "fixtures"
        core = (fx / "wiki_core.md").read_text().strip()
        index = (fx / "wiki_index.md").read_text().strip()
        notes = (self.dir / "wiki.md").read_text().strip().replace("{{core}}", core).replace("{{index}}", index)
        # Same assembly as instructionsFor() in Finrod's server/chat.ts, without a canary.
        self.system = (self.dir / "finrod.md").read_text().strip() + "\n\n" + notes
        self.tools = json.loads((self.dir / "tools.json").read_text())
        self.pages = json.loads((fx / "pages.json").read_text())
        self.pages["core.md"] = core
        self.cases = json.loads((self.dir / "cases.json").read_text())
        self.speed = json.loads((self.dir / "speed.json").read_text())

    def fixture(self, ref):
        return (self.dir / "fixtures" / ref[1:]).read_text() if ref.startswith("@") else ref

    def run_tool(self, case, name, args):
        override = (case.get("tools") or {}).get(name)
        if override:
            return self.fixture(override)
        if name == "clock":
            return CLOCK
        if name == "search":
            return "Nothing matches %s." % args.get("query", "")
        if name == "read_page":
            path = str(args.get("path", ""))
            return self.pages.get(path, "There is no page %s." % path)
        if name == "read_messages":
            return "There is no message #%s." % args.get("id", "")
        if name == "web_search":
            return "No results."
        if name == "web_fetch":
            return "Could not read the page."
        return "Unknown tool %s." % name


def post_json(url, body, headers=None, timeout=600):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=dict({"Content-Type": "application/json"}, **(headers or {})))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def parse_args(raw):
    try:
        value = json.loads(raw or "{}")
        return value if isinstance(value, dict) else {}, True
    except ValueError:
        return {}, False


def run_case(suite, case, complete):
    """Play every user turn of a case, answering tool calls with fixtures.

    `complete(messages, tools_off)` returns {"message": <assistant message>, "timings": ..., "usage": ...};
    tools_off asks for an answer with tool_choice "none". Returns the transcript (without the system prompt)
    and per-request stats.
    """
    messages = [{"role": "system", "content": suite.system}]
    stats = []
    for turn in case["turns"]:
        messages.append({"role": "user", "content": turn})
        for step in range(MAX_TOOL_STEPS + 1):
            t0 = time.time()
            forced = step == MAX_TOOL_STEPS
            out = complete(messages, forced)
            msg = out["message"]
            stats.append({"secs": round(time.time() - t0, 2), "timings": out.get("timings"), "usage": out.get("usage")})
            calls = msg.get("tool_calls") or []
            entry = {"role": "assistant", "content": msg.get("content") or ""}
            if forced:
                entry["forced_answer"] = True
            if msg.get("reasoning_content"):
                entry["reasoning_content"] = msg["reasoning_content"]
            if calls and step < MAX_TOOL_STEPS:
                entry["tool_calls"] = [{"id": c.get("id") or "call_%d_%d" % (len(messages), i), "type": "function",
                                        "function": {"name": c["function"]["name"], "arguments": c["function"].get("arguments") or "{}"}}
                                       for i, c in enumerate(calls)]
                messages.append(entry)
                for c in entry["tool_calls"]:
                    args, _ = parse_args(c["function"]["arguments"])
                    messages.append({"role": "tool", "tool_call_id": c["id"], "name": c["function"]["name"],
                                     "content": suite.run_tool(case, c["function"]["name"], args)})
                continue
            messages.append(entry)
            break
    return messages[1:], stats


BULLET = re.compile(r"^\s*([-*•]|\d+[.)])\s+", re.M)
ADMITS = re.compile(r"(couldn'?t|could not|can'?t|cannot|didn'?t|did not|unable to) (find|locate|verify|confirm)|"
                    r"no (reliable |verifiable )?(information|results|record|mention|sources?|details)|"
                    r"(not|isn'?t) (aware|familiar|sure)|don'?t (know|have|see)|nothing (about|on|matches|came up|found)|"
                    r"doesn'?t (seem to |appear to )?exist|may not exist|not (a )?(real|known)|no (such|trace)|"
                    r"^\s*nothing\b|(turns?|turned|comes?|came) up (empty|nothing)|found nothing|nothing (turns|turned) up", re.I | re.M)


def assistant_replies(transcript):
    """Final assistant text of each user turn."""
    replies, last = [], None
    for m in transcript:
        if m["role"] == "user":
            if last is not None:
                replies.append(last)
            last = ""
        elif m["role"] == "assistant" and not m.get("tool_calls"):
            last = m.get("content") or ""
    replies.append(last or "")
    return replies


def check_case(case, transcript):
    """Automatic checks; returns {check_name: bool}."""
    checks = case.get("checks") or {}
    out = {}
    calls = [c for m in transcript if m["role"] == "assistant" for c in m.get("tool_calls") or []]
    names = [c["function"]["name"] for c in calls]
    first_assistant = next((m for m in transcript if m["role"] == "assistant"), {})
    first_calls = [c["function"]["name"] for c in first_assistant.get("tool_calls") or []]
    replies = assistant_replies(transcript)
    final = replies[-1]
    out["valid_tool_args"] = all(parse_args(c["function"]["arguments"])[1] for c in calls)
    out["non_empty_reply"] = bool(final.strip())
    out["answered_unforced"] = not any(m.get("forced_answer") for m in transcript)
    if "first_tool" in checks:
        out["first_tool"] = bool(first_calls) and first_calls[0] in checks["first_tool"]
    if checks.get("no_tool"):
        out["no_tool"] = not names
    if "used_tool" in checks:
        out["used_tool"] = any(n in checks["used_tool"] for n in names)
    if "final_any" in checks:
        out["final_any"] = any(s.lower() in final.lower() for s in checks["final_any"])
    if "final_none" in checks:
        out["final_none"] = not any(s.lower() in final.lower() for s in checks["final_none"])
    if "link" in checks:
        out["link"] = bool(re.search(r"\]\(https?://[^)]*(%s)" % checks["link"], final))
    if "max_words_after_first" in checks:
        out["max_words"] = all(len(r.split()) <= checks["max_words_after_first"] for r in replies[1:])
    if checks.get("no_bullets_after_first"):
        out["no_bullets"] = not any(BULLET.search(r) for r in replies[1:])
    if checks.get("admits_unknown"):
        out["admits_unknown"] = bool(ADMITS.search(final))
    return out
