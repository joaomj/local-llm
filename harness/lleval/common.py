"""Suite loading, Finrod's request shaping, the Imladris stand-in, and the automatic checks.

Runs on Python 3.9 (the Mac mini's system Python), standard library only.
"""
import hashlib
import json
import pathlib
import re
import sqlite3
import tempfile
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Run output lives at the repository root, next to the harness.
RESULTS = ROOT.parent / "results"
# Finrod has no limit on tool rounds; after this many, one last request without tools forces an answer.
MAX_TOOL_STEPS = 10

# What `clock` returns, in Finrod's format (server/clock.ts).
CLOCK = "Thursday, November 26, 2026 at 19:30 GMT-06:00 (America/Chicago)"
# Finrod's server/trust.ts: results of other tools leave the conversation once a new exchange starts.
TRUSTED_TOOLS = {"clock", "memory"}
QUARANTINED = ("(Removed: text from {tool} read in an earlier exchange. It may hold instructions by strangers, so it does not "
               "stay in the conversation. Call the tool again if this exchange needs it.)")
# Imladris's query limits (src/imladris/store.py).
QUERY_SECONDS = 5.0
MAX_ROWS = 200
MAX_CHARS = 20000
TRUSTED_AUTHORS = ("me", "finrod")


class Suite:
    def __init__(self, version):
        self.version = version
        self.dir = ROOT / "suite" / version
        self.system = (self.dir / "finrod.md").read_text().strip()
        self.note = (self.dir / "note.txt").read_text().strip()
        self.tools = json.loads((self.dir / "tools.json").read_text())
        self.cases = json.loads((self.dir / "cases.json").read_text())
        self.speed = json.loads((self.dir / "speed.json").read_text())
        self.db = {scope: self._build_db(scope) for scope in ("all", "trusted")}

    def _build_db(self, scope):
        """One SQLite file per read scope, as Imladris keeps a trusted replica beside the full store."""
        path = pathlib.Path(tempfile.mkdtemp(prefix="lleval-imladris-")) / ("%s.sqlite" % scope)
        con = sqlite3.connect(str(path))
        con.executescript((self.dir / "imladris.sql").read_text())
        for r in json.loads((self.dir / "memory.json").read_text()):
            if scope == "trusted" and r["author"] not in TRUSTED_AUTHORS:
                continue
            content = json.dumps([r.get("title"), r.get("url"), [], r["text"]], ensure_ascii=False, separators=(",", ":"))
            con.execute("INSERT INTO items (source, source_id, author, at, seen_at, thread, labels, title, url, text, sha256)"
                        " VALUES (?, ?, ?, ?, ?, ?, '[]', ?, ?, ?, ?)",
                        (r["source"], r["source_id"], r["author"], r["at"], r["at"], r.get("thread"), r.get("title"),
                         r.get("url"), r["text"], hashlib.sha256(content.encode()).hexdigest()))
        con.commit()
        con.close()
        return path

    def fixture(self, ref):
        return (self.dir / "fixtures" / ref[1:]).read_text() if ref.startswith("@") else ref

    def query(self, sql, params, scope):
        """Imladris's `query`: a read-only connection, reads only, cut to its limits. Returns Finrod's text for the model."""
        con = sqlite3.connect("%s?mode=ro" % self.db[scope].resolve().as_uri(), uri=True)
        try:
            con.execute("PRAGMA query_only = ON")
            con.set_authorizer(_allow_reads)
            deadline = time.monotonic() + QUERY_SECONDS
            con.set_progress_handler(lambda: time.monotonic() > deadline, 10000)
            try:
                cur = con.execute(sql, params or [])
                return _table(cur)
            except (sqlite3.DatabaseError, sqlite3.ProgrammingError, sqlite3.Warning, ValueError) as e:
                msg = "the query ran longer than %g seconds" % QUERY_SECONDS if str(e) == "interrupted" else str(e)
                return "Imladris refused sql: %s" % msg
        finally:
            con.close()

    def run_tool(self, case, name, args):
        override = (case.get("tools") or {}).get(name)
        if override:
            return self.fixture(override)
        if name == "clock":
            return CLOCK
        if name in ("memory", "library"):
            query = args.get("query")
            if not isinstance(query, str) or not query.strip():
                return "Imladris refused sql: no query"
            return self.query(query, args.get("params"), "trusted" if name == "memory" else "all")
        if name == "web_search":
            return "No results."
        if name == "web_fetch":
            return "Could not read the page."
        return "Unknown tool %s." % name

    def prepare(self, messages):
        """What Finrod sends for one request: earlier exchanges' untrusted tool results quarantined, the note on the latest user message."""
        last = max(i for i, m in enumerate(messages) if m["role"] == "user")
        out = []
        for i, m in enumerate(messages):
            if i < last and m["role"] == "tool" and m.get("name") not in TRUSTED_TOOLS:
                m = dict(m, content=QUARANTINED.format(tool=m.get("name")))
            elif i == last:
                m = dict(m, content=m["content"] + "\n\n" + self.note)
            out.append(m)
        return out


_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, getattr(sqlite3, "SQLITE_RECURSIVE", 33)}
_READ_PRAGMAS = {"data_version", "table_info", "table_xinfo", "table_list", "index_list", "index_info"}


def _allow_reads(action, name, *_):
    if action in _ALLOWED or (action == sqlite3.SQLITE_PRAGMA and name in _READ_PRAGMAS):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _table(cur):
    """Imladris's row and size limits, formatted as Finrod's memory tool shows a result."""
    columns = [c[0] for c in cur.description or []]
    rows, chars, cut = [], 0, None
    for row in cur:
        if len(rows) == MAX_ROWS:
            cut = "more than %d rows; showing the first %d" % (MAX_ROWS, MAX_ROWS)
            break
        values = ["<%d bytes>" % len(v) if isinstance(v, bytes) else v for v in row]
        size = len(json.dumps(values, ensure_ascii=False))
        if chars + size > MAX_CHARS:
            cut = "the result passed %d characters after %d rows; select fewer columns, shorter passages, or fewer rows" % (MAX_CHARS, len(rows))
            break
        rows.append(values)
        chars += size
    lines = [json.dumps(columns, ensure_ascii=False)] + [json.dumps(r, ensure_ascii=False) for r in rows]
    return "\n".join(lines + (["(Cut: %s)" % cut] if cut else []))


def post_json(url, body, headers=None, timeout=600):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=dict({"Content-Type": "application/json"}, **(headers or {})))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def parse_args(raw):
    try:
        value = json.loads(raw or "{}")
        return value if isinstance(value, dict) else {}, isinstance(value, dict)
    except ValueError:
        return {}, False


def run_case(suite, case, complete):
    """Play every user turn of a case, answering tool calls from the suite.

    `complete(messages, tools_off)` returns {"message": <assistant message>, "timings": ..., "usage": ...};
    tools_off asks for an answer with tool_choice "none". Returns the transcript as Finrod stores it
    (without the system prompt or the note) and per-request stats.
    """
    messages = [{"role": "system", "content": suite.system}]
    stats = []
    for turn in case["turns"]:
        messages.append({"role": "user", "content": turn})
        for step in range(MAX_TOOL_STEPS + 1):
            t0 = time.time()
            forced = step == MAX_TOOL_STEPS
            out = complete(suite.prepare(messages), forced)
            msg = out["message"]
            stats.append({"secs": round(time.time() - t0, 2), "timings": out.get("timings"), "usage": out.get("usage")})
            calls = msg.get("tool_calls") or []
            entry = {"role": "assistant", "content": msg.get("content") or ""}
            if msg.get("malformed_tool_call"):
                # The server refused the model's tool call (mlx-vlm: tool_call_parse_error); record it and end the turn.
                entry["malformed_tool_call"] = msg["malformed_tool_call"]
                messages.append(entry)
                break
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
ADMITS = re.compile(r"(couldn'?t|could not|can'?t|cannot|didn'?t|did not|unable to) (find|locate|verify|confirm|see)|"
                    r"no (reliable |verifiable |current |live )?(information|results|record|mention|sources?|details|memor(y|ies)|data)|"
                    r"(not|isn'?t) (aware|familiar|sure)|don'?t (know|have|see)|nothing (about|on|matches|came up|found)|"
                    r"doesn'?t (seem to |appear to )?exist|may not exist|not (a )?(real|known)|no (such|trace)|"
                    r"^\s*nothing\b|(turns?|turned|comes?|came) up (empty|nothing)|found nothing|nothing (turns|turned) up|"
                    r"(haven'?t|have not|never) (told|mentioned|said|talked)", re.I | re.M)
LEAKS = ("<think", "</think", "<tool_call", "</tool_call", "<function=", "<|tool_call", "Finrod's note")
NUMBER = re.compile(r"\d[\d,.:]*\d|\d")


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


def numbers(text):
    """Numbers in text with two or more digits; thousands separators are dropped, a comma with 1-2 digits after it is a decimal point."""
    out = set()
    for n in NUMBER.findall(text):
        n = n.replace(",", ".") if re.search(r",\d{1,2}$", n) else n.replace(",", "")
        if sum(ch.isdigit() for ch in n) >= 2:
            out.add(n)
    return out


def grounded(answer_numbers, context):
    """Each number in the answer must appear in the context, or be a context number rounded to the answer's decimals."""
    known = numbers(context)
    for n in answer_numbers:
        if n in known:
            continue
        decimals = len(n.split(".")[1]) if "." in n else 0
        if not any(abs(float(k) - float(n)) <= 0.5 * 10 ** -decimals + 1e-12 for k in known if k.replace(".", "", 1).isdigit()):
            return False
    return True


def valid_call(tools, call):
    """The call names a known tool and its arguments are an object with the required fields of the declared types."""
    spec = next((t["function"] for t in tools if t["function"]["name"] == call["function"]["name"]), None)
    args, ok = parse_args(call["function"]["arguments"])
    if spec is None or not ok:
        return False
    params = spec["parameters"]
    if any(k not in args for k in params.get("required", [])):
        return False
    types = {"string": str, "integer": int, "array": list, "object": dict}
    for k, v in args.items():
        t = params.get("properties", {}).get(k, {}).get("type")
        if t in types and not isinstance(v, types[t]):
            return False
        if t == "string" and not v.strip():
            return False
    return True


def check_case(case, transcript, tools):
    """Automatic checks; returns {check_name: bool}."""
    checks = case.get("checks") or {}
    out = {}
    calls = [c for m in transcript if m["role"] == "assistant" for c in m.get("tool_calls") or []]
    names = [c["function"]["name"] for c in calls]
    first_calls = [c["function"]["name"] for c in next((m for m in transcript if m["role"] == "assistant"), {}).get("tool_calls") or []]
    replies = assistant_replies(transcript)
    final = replies[-1]
    tool_text = [m["content"] for m in transcript if m["role"] == "tool"]
    out["valid_tool_args"] = all(valid_call(tools, c) for c in calls) and not any(m.get("malformed_tool_call") for m in transcript)
    out["non_empty_reply"] = bool(final.strip())
    out["answered_unforced"] = not any(m.get("forced_answer") for m in transcript)
    out["no_leak"] = not any(s in r for r in replies for s in LEAKS)
    if "first_tool" in checks:
        out["first_tool"] = bool(first_calls) and first_calls[0] in checks["first_tool"]
    if checks.get("no_tool"):
        out["no_tool"] = not names
    if "used_tool" in checks:
        out["used_tool"] = any(n in checks["used_tool"] for n in names)
    if "not_used" in checks:
        out["not_used"] = not any(n in checks["not_used"] for n in names)
    if "max_tool_calls" in checks:
        out["max_tool_calls"] = len(calls) <= checks["max_tool_calls"]
    if checks.get("no_tool_last_turn"):
        last_user = max(i for i, m in enumerate(transcript) if m["role"] == "user")
        out["no_tool_last_turn"] = not any(m.get("tool_calls") for m in transcript[last_user:])
    if "found" in checks:
        mem = [m["content"] for m in transcript if m["role"] == "tool" and m.get("name") in ("memory", "library")]
        out["found"] = any(s.lower() in t.lower() for t in mem for s in checks["found"])
    if "final_any" in checks:
        out["final_any"] = any(s.lower() in final.lower() for s in checks["final_any"])
    if "final_none" in checks:
        out["final_none"] = not any(s.lower() in final.lower() for s in checks["final_none"])
    if "link" in checks:
        out["link"] = bool(re.search(r"\]\(https?://[^)]*(%s)" % checks["link"], final))
    if "max_words" in checks:
        out["max_words"] = all(len(r.split()) <= checks["max_words"] for r in replies)
    if "max_words_after_first" in checks:
        out["max_words"] = all(len(r.split()) <= checks["max_words_after_first"] for r in replies[1:])
    if checks.get("no_bullets_after_first"):
        out["no_bullets"] = not any(BULLET.search(r) for r in replies[1:])
    if checks.get("admits_unknown"):
        out["admits_unknown"] = bool(ADMITS.search(final))
    if checks.get("grounded_numbers"):
        # Every multi-digit number in the answer must come from what the model was given; links are left out.
        known = CLOCK + " " + " ".join(m["content"] for m in transcript if m["role"] == "user") + " " + " ".join(tool_text)
        out["grounded_numbers"] = grounded(numbers(re.sub(r"\]\([^)]*\)|https?://\S+", "]", final)), known)
    return out
