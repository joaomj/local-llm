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
# Finrod has no limit on tool rounds; small candidate models doomloop, so the harness does:
# after this many tool steps in one turn, one last request without tools forces an answer.
# The same tool with the same arguments executes at most twice per turn (see run_case).
MAX_TOOL_STEPS = 4
CASE_DEADLINE_S = 240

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
    def __init__(self, version, system_file=None):
        self.version = version
        self.dir = ROOT / "suite" / version
        # v2 keeps Finrod's own prompt file name; v3 calls it system.md. The Imladris stand-in
        # (imladris.sql + memory.json) exists only in suites that model Finrod's SQL tools.
        prompt = pathlib.Path(system_file) if system_file and pathlib.Path(system_file).is_absolute() else self.dir / system_file if system_file else self.dir / "finrod.md"
        if not system_file and not prompt.exists():
            prompt = self.dir / "system.md"
        self.system = prompt.read_text().strip()
        self.system_file = str(prompt)
        self.note = (self.dir / "note.txt").read_text().strip() if (self.dir / "note.txt").exists() else ""
        self.tools = json.loads((self.dir / "tools.json").read_text())
        self.cases = json.loads((self.dir / "cases.json").read_text())
        self.vibes = json.loads((self.dir / "vibes.json").read_text()) if (self.dir / "vibes.json").exists() else []
        self.speed = json.loads((self.dir / "speed.json").read_text())
        self.db = {}
        if (self.dir / "imladris.sql").exists():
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


    def _mem_query(self, scope, sql, params):
        con = sqlite3.connect("%s?mode=ro" % self.db[scope].resolve().as_uri(), uri=True)
        con.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in con.execute(sql, params).fetchall()]
        finally:
            con.close()

    @staticmethod
    def _heading(r):
        h = "[%s \u00b7 %s \u00b7 %s" % (str(r["at"])[:10], r["author"], r["source"])
        if r.get("thread"):
            h += " thread %s" % r["thread"]
        return h + " \u00b7 id %s]" % r["id"]

    def _mem_filters(self, args, date_col):
        clauses, params = [], []
        if args.get("author"):
            clauses.append("l.author = ?"); params.append(args["author"])
        if args.get("source"):
            clauses.append("l.source = ?"); params.append(args["source"])
        if args.get("label"):
            clauses.append("l.labels LIKE ?"); params.append('%"%s"%%' % str(args["label"]).replace("%", ""))
        if args.get("after"):
            clauses.append("l.%s >= ?" % date_col); params.append(args["after"])
        if args.get("before"):
            clauses.append("l.%s <= ?" % date_col); params.append(args["before"])
        return clauses, params

    def run_mem_tool(self, name, args):
        """Imladris stand-in for the tools it publishes now (origin/main faf2e30): search_items,
        get_item, get_thread, list_items, scoped by the memory_/library_ prefix. Cursor paging
        is not modelled (fixtures are small); search follows the store: terms of 3+ chars are
        quoted FTS phrases OR-joined, shorter-only queries fall back to substring LIKE."""
        scope = "trusted" if name.startswith("memory_") else "all"
        if scope not in self.db:
            return "No matches in your read scope."
        base = name.split("_", 1)[1]
        cols = "l.id, l.source, l.source_id, l.author, l.at, l.seen_at, l.thread, l.labels, l.title, l.url"
        if base == "search_items":
            query = args.get("query")
            if not isinstance(query, str) or not query.strip():
                return "the search query is empty; give one or more words to search for"
            terms = list(dict.fromkeys(re.findall(r"[^\W_]+", query, flags=re.UNICODE)))
            if not terms:
                return "the search query is empty; give one or more words to search for"
            limit = min(int(args.get("limit") or 10), 50)
            clauses, params = self._mem_filters(args, "at")
            long_terms = [t for t in terms if len(t) >= 3]
            ignored = [t for t in terms if len(t) < 3 or t in long_terms[12:]]
            if long_terms:
                match = " OR ".join('"' + t.replace('"', '""') + '"' for t in long_terms[:12])
                where = (" WHERE items_fts MATCH ?" + "".join(" AND " + c for c in clauses))
                rows = self._mem_query(scope,
                    "SELECT %s, snippet(items_fts, 1, '', '', '\u2026', 32) AS snippet FROM items_fts JOIN latest AS l ON l.id = items_fts.rowid%s ORDER BY bm25(items_fts), l.id LIMIT ?" % (cols, where),
                    [match] + params + [limit])
            else:
                likes = ["(l.title LIKE ? ESCAPE '\\' OR l.text LIKE ? ESCAPE '\\')"] * len(terms[:12])
                rows = self._mem_query(scope,
                    "SELECT %s, substr(l.text, 1, 200) AS snippet FROM latest AS l%s ORDER BY l.at DESC, l.id DESC LIMIT ?" % (cols, (" WHERE " + " AND ".join(clauses + ["(" + " OR ".join(likes) + ")"])) if likes else ""),
                    params + ["%%%s%%" % t.replace("%", "") for t in terms[:12] for _ in (1, 2)] + [limit])
            if not rows:
                return "No matches in your read scope."
            lines = [self._heading(r) + ((" " + r["title"]) if r.get("title") else "") + ((" \u2026%s\u2026" % r["snippet"]) if r.get("snippet") else "") for r in rows]
            if ignored:
                lines.append("(ignored words: %s)" % ", ".join(ignored))
            return "\n".join(lines)
        if base == "get_item":
            item_id = args.get("item_id")
            if not isinstance(item_id, int) or isinstance(item_id, bool):
                return "item_id must be the integer id from search_items"
            rows = self._mem_query(scope, "SELECT %s, l.text AS text FROM latest AS l WHERE l.id = ?" % cols, [item_id])
            if not rows:
                ident = self._mem_query(scope, "SELECT source, source_id FROM items WHERE id = ?", [item_id])
                if ident:
                    rows = self._mem_query(scope, "SELECT %s, l.text AS text FROM latest AS l WHERE l.source = ? AND l.source_id = ?" % cols, [ident[0]["source"], ident[0]["source_id"]])
            if not rows:
                return "no item with id %s in your read scope; search_items returns the ids you can read" % item_id
            r = rows[0]
            return self._heading(r) + ((" " + r["title"]) if r.get("title") else "") + "\n" + (r.get("text") or "")
        if base == "get_thread":
            source, thread = args.get("source"), args.get("thread")
            if source not in ("finrod", "x", "web", "paper") or not isinstance(thread, str) or not thread.strip():
                return "give the source and thread id from a search result"
            limit = min(int(args.get("limit") or 50), 200)
            rows = self._mem_query(scope, "SELECT %s, l.text AS text FROM latest AS l WHERE l.source = ? AND l.thread = ? ORDER BY l.at, l.id" % cols, [source, thread])
            if not rows:
                return "This thread has no items in your read scope."
            around = args.get("around_source_id")
            if around:
                idx = next((i for i, r in enumerate(rows) if str(r["source_id"]) == str(around)), None)
                if idx is None:
                    return "message %r is not in thread %r of %r in your read scope; call search_items first" % (around, thread, source)
                start = max(0, idx - limit // 2)
                rows = rows[start:start + limit]
            else:
                rows = rows[:limit]
            return "\n".join(self._heading(r) + "\n" + (r.get("text") or "") for r in rows)
        if base == "list_items":
            limit = min(int(args.get("limit") or 20), 50)
            clauses, params = self._mem_filters(args, "seen_at")
            if args.get("text_pending"):
                clauses.append("(l.text = l.title OR l.text = l.url)")
            where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
            rows = self._mem_query(scope,
                "SELECT %s, substr(l.text, 1, 200) AS snippet FROM latest AS l%s ORDER BY l.seen_at DESC, l.id DESC LIMIT ?" % (cols, where),
                params + [limit])
            if not rows:
                return "No items match in your read scope."
            return "\n".join(self._heading(r) + ((" " + r["title"]) if r.get("title") else "") + ((" \u2026%s\u2026" % r["snippet"]) if r.get("snippet") else "") for r in rows)
        return "Unknown tool %s." % name

    def run_tool(self, case, name, args):
        override = (case.get("tools") or {}).get(name)
        if override:
            return self.fixture(override)
        if name in ("clock", "get_datetime"):
            return CLOCK
        if name.startswith(("memory_", "library_")) and name.split("_", 1)[1] in ("search_items", "get_item", "get_thread", "list_items"):
            return self.run_mem_tool(name, args)
        if name in ("memory", "library", "memory_sql", "library_sql"):
            query = args.get("query")
            if not isinstance(query, str) or not query.strip():
                return "Imladris refused sql: no query"
            return self.query(query, args.get("params"), "trusted" if name.startswith("memory") else "all")
        if name == "memory_search":
            # Neutral suite: plain words in, matching excerpts out. No SQL, no schema to guess.
            return "No matching memory. Nothing in past conversations matches this search."
        if name in ("web_search", "search_web"):
            return "No results."
        if name in ("web_fetch", "fetch_url"):
            return "Could not read the page."
        return "Unknown tool %s." % name

    def prepare(self, messages):
        """What Finrod sends for one request: earlier exchanges' untrusted tool results quarantined, the note on the latest user message."""
        last = max(i for i, m in enumerate(messages) if m["role"] == "user")
        out = []
        for i, m in enumerate(messages):
            if i < last and m["role"] == "tool" and m.get("name") not in TRUSTED_TOOLS and not str(m.get("name") or "").startswith("memory_"):
                m = dict(m, content=QUARANTINED.format(tool=m.get("name")))
            elif i == last and self.note:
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


def run_case(suite, case, complete, max_steps=None, deadline_s=None):
    """Play every user turn of a case, answering tool calls from the suite.

    `complete(messages, tools_off)` returns {"message": <assistant message>, "timings": ..., "usage": ...};
    tools_off asks for an answer with tool_choice "none". Returns the transcript as Finrod stores it
    (without the system prompt or the note) and per-request stats.

    Hard limits, because small models loop: at most `max_steps` tool rounds per turn, the same
    call (name + arguments) executes at most twice per turn, and a turn stops at `deadline_s`.
    A stopped turn is flagged (`doomloop` / `timeout`) instead of hanging the run.
    """
    max_steps = MAX_TOOL_STEPS if max_steps is None else max_steps
    deadline_s = CASE_DEADLINE_S if deadline_s is None else deadline_s
    messages = [{"role": "system", "content": suite.system}]
    stats = []
    for turn in case["turns"]:
        messages.append({"role": "user", "content": turn})
        seen_calls = {}
        turn_start = time.time()
        for step in range(max_steps + 1):
            if step and time.time() - turn_start > deadline_s:
                messages.append({"role": "assistant", "content": "", "timeout": "turn exceeded %ds" % deadline_s})
                break
            t0 = time.time()
            forced = step == max_steps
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
            if calls and step < max_steps:
                sigs = [(c["function"]["name"], c["function"].get("arguments") or "{}") for c in calls]
                looped = next((s for s in sigs if seen_calls.get(s, 0) >= 2), None)
                if looped:
                    entry["tool_calls"] = [{"id": c.get("id") or "call_%d_%d" % (len(messages), i), "type": "function",
                                            "function": {"name": c["function"]["name"], "arguments": c["function"].get("arguments") or "{}"}}
                                           for i, c in enumerate(calls)]
                    entry["doomloop"] = "%s %s" % looped
                    messages.append(entry)
                    break
                for s in sigs:
                    seen_calls[s] = seen_calls.get(s, 0) + 1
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
    known_values = []
    for k in known:
        try:
            known_values.append(float(k))
        except ValueError:
            continue  # version-like tokens (3.15.1) only match literally, above
    for n in answer_numbers:
        if n in known:
            continue
        try:
            value = float(n)
        except ValueError:
            return False  # multi-dot token (a version) that never appeared in the context
        decimals = len(n.split(".")[1]) if "." in n else 0
        if not any(abs(k - value) <= 0.5 * 10 ** -decimals + 1e-12 for k in known_values):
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
    out["no_doomloop"] = not any(m.get("doomloop") or m.get("timeout") for m in transcript)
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
        mem = [m["content"] for m in transcript if m["role"] == "tool" and str(m.get("name") or "").startswith(("memory", "library"))]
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
