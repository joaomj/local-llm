"""Suite v6: the envisioned Finrod/Imladris environment, emulated harness-side.

V6 keeps v5's real-Finrod-Core driving, but the environment is the desired
end state rather than today's deployed code: Imladris is a single `recall`
tool with server-side query cleanup (RecallEngine below), and the web layer
is the one-input, trimmed-output wrapper patched in above. Nothing here
requires unmerged Finrod/Imladris branches. See suite/v6/README.md.

Suite v5: a Finrod stub, not a Finrod lookalike.

V4 reimplemented Finrod's request shaping, tools and trust rules in
`lleval.common` from frozen copies, and drifted: the prompt changed, the
Python rewrite landed, and the harness kept scoring the old shape. V5
instead imports the real Finrod package (sibling checkout, $FINROD_DIR or
../../finrod) and drives its actual `Core`: its prompt (with canary), its
tool definitions and pydantic validation, its ModelRetry refusals
(canary, web_fetch egress, search unavailable), its history rebuilding
and quarantine, its clock, compaction and delivery rendering. Only the
things Finrod talks to are stubbed: Imladris (SQLite fixtures, real
tool schemas snapshot), Exa (fixture pages) and the voice transcriber.

The model is the candidate server on the Mac mini, reached through
Finrod's own OpenAI provider (`finrod.core.build_model`). Sampling
differs from production in one recorded way: OpenCode Go would apply
server-side defaults, so by default the stub sends the candidate's
declared sampling (configs/<id>.json "sampling" / "extra_body") and the
candidate's max_tokens, and drops the OpenCode-only session header and
reasoning_effort. `--verbatim` keeps build_model's settings untouched
(32k output, reasoning effort) to show the difference.

Runs under Finrod's venv (Python >= 3.12, pydantic-ai), not the Mac's
system Python. See suite/v6/README.md.
"""
import asyncio
import base64
import copy as _copy
import dataclasses
import hashlib
import json
import os
import pathlib
import re
import sqlite3
import struct
import tempfile
import time
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SUITE_DIR = ROOT / "suite" / "v6"
RESULTS = ROOT.parent / "results"

# Finrod's clock, frozen so date arithmetic cases stay deterministic.
# The stub patches finrod.tools.clock_text (the module global the clock
# tool closure calls) for the duration of a run.
FIXED_CLOCK = "Thursday, November 26, 2026, 7:30 PM CST (UTC-0600)"


def find_finrod() -> pathlib.Path:
    env = os.environ.get("FINROD_DIR")
    candidates = [pathlib.Path(env).expanduser()] if env else []
    here = ROOT.parent  # local-llm/
    candidates += [here.parent / "finrod", here / "finrod", pathlib.Path.home() / "projects" / "finrod"]
    for c in candidates:
        if (c / "finrod" / "core.py").is_file():
            return c
    raise SystemExit(
        "Finrod package not found. Set FINROD_DIR to a finrod checkout "
        "(the sibling ~/projects/finrod by default) and run with Finrod's venv python.")


FINROD_DIR = find_finrod()
import sys  # noqa: E402
if str(FINROD_DIR) not in sys.path:
    sys.path.insert(0, str(FINROD_DIR))

from finrod import core as _finrod_core  # noqa: E402
from finrod import tools as _finrod_tools  # noqa: E402
from finrod.adapter import REFUSALS  # noqa: E402
from finrod.config import Config, ModelCapability  # noqa: E402
from finrod.core import Core, build_model  # noqa: E402
from finrod.delivery import code_unseen, split_parts, transform_dashes  # noqa: E402
from finrod.files import FileRefused  # noqa: E402
from finrod.memory_mcp import McpUnavailable, ToolInfo  # noqa: E402
from finrod.prompts import canary_of, carries_canary  # noqa: E402
from finrod.trust import FETCH_BUDGET, links, place  # noqa: E402
from finrod.voice import VoiceRefused  # noqa: E402

from pydantic_ai import RunContext, Tool  # noqa: E402
from pydantic_ai.exceptions import ModelRetry  # noqa: E402
from pydantic_ai.messages import TextPart, ToolCallPart, ToolReturnPart  # noqa: E402
from pydantic_ai.models import Model  # noqa: E402

_finrod_tools.clock_text = lambda now=None: FIXED_CLOCK  # noqa: E731 - stub clock

# ---------------------------------------------------------------- envisioned web tools
# Suite v6 emulates the desired Finrod-facing web layer harness-side, so evals
# do not depend on which Finrod branch is synced: web_search takes one input
# (objective/count filled in here, dump trimmed to deduplicated capped page
# blocks) and web_fetch opens one address. Egress/canary guardrails mirror
# finrod.tools; when Finrod adopts this shape, drop the patch in make_stub_core.

SEARCH_MAX_CHARS = 8_000
RESULT_MAX_CHARS = 1_500
FETCH_MAX_CHARS = 12_000


def trim_search_text(text: str) -> str:
    if not any(ln.startswith("Title:") for ln in (text or "").splitlines()):
        return (text or "")[:SEARCH_MAX_CHARS]
    blocks, current, seen_urls, total = [], [], set(), 0

    def flush():
        nonlocal total
        if not current:
            return
        url = next((ln.split(":", 1)[1].strip() for ln in current if ln.startswith("URL:")), None)
        if url is not None and url in seen_urls:
            return
        if url is not None:
            seen_urls.add(url)
        block = "\n".join(current).strip()[:RESULT_MAX_CHARS]
        if total + len(block) <= SEARCH_MAX_CHARS:
            blocks.append(block)
            total += len(block)

    for line in (text or "").splitlines():
        if line.startswith("Title:") and current:
            flush()
            current = []
        current.append(line)
    flush()
    trimmed = "\n".join(blocks)
    if len(trimmed) >= SEARCH_MAX_CHARS:
        trimmed += "\n(truncated: more results exist; search with more specific words)"
    return trimmed


def _dedup61(ctx, key):
    """v6.1 per-exchange duplicate cache (ctx.deps is fresh per exchange)."""
    cache = ctx.deps.__dict__.setdefault("_dedup61", {})
    return cache.get(key), cache


def _norm_key(tool, text):
    toks = sorted(set(re.findall(r"[^\W_]+", (text or "").lower(), flags=re.UNICODE)))
    return (tool, " ".join(toks))


def build_web_tools_v6(caller, canary, dedup=False):
    tools = []

    async def clock(ctx: RunContext[_finrod_tools.ExchangeState]) -> str:
        """Get the current date and time where the user lives."""
        ctx.deps.last_tool = "clock"
        return _finrod_tools.clock_text()

    tools.append(Tool(clock))
    if caller is None:
        return tools

    async def web_search(ctx: RunContext[_finrod_tools.ExchangeState], query: str) -> str:
        """Search the web and read the matching pages.

        Args:
            query: What to search for, in plain words.
        """
        ctx.deps.last_tool = "web_search"
        ctx.deps.tainted = True
        ctx.deps.wrote(query)
        if carries_canary({"query": query}, canary):
            raise ModelRetry(_finrod_tools.CANARY_REFUSAL)
        cache = None
        if dedup:
            hit, cache = _dedup61(ctx, _norm_key("web_search", query))
            if hit is not None:
                return hit + "\n(already retrieved above; answer from these results rather than searching again)"
        try:
            text, _ = await caller.call_tool(
                "web_search_exa", {"query": query, "objective": query, "numResults": 5})
        except Exception:
            raise ModelRetry(_finrod_tools.SEARCH_UNAVAILABLE) from None
        text = trim_search_text(text or "")
        if cache is not None:
            cache[_norm_key("web_search", query)] = text
        for src in _finrod_tools.sources_from(text):
            if src not in ctx.deps.sources:
                ctx.deps.sources.append(src)
        ctx.deps.see(text)
        return text

    async def web_fetch(ctx: RunContext[_finrod_tools.ExchangeState], url: str) -> str:
        """Read one web page in full. Only open an address the user sent or a
        web search just returned; memory results never open.

        Args:
            url: The one address to read.
        """
        ctx.deps.last_tool = "web_fetch"
        ctx.deps.tainted = True
        ctx.deps.wrote(url)
        if carries_canary({"url": url}, canary):
            raise ModelRetry(_finrod_tools.CANARY_REFUSAL)
        cache = None
        if dedup:
            hit, cache = _dedup61(ctx, ("web_fetch", url))
            if hit is not None:
                return hit + "\n(already fetched above; use it rather than fetching again)"
        if place(url) not in _finrod_tools.egress_before(ctx.deps) or ctx.deps.fetch_count >= FETCH_BUDGET:
            raise ModelRetry(
                "web_fetch refused a page it may not open: not in the user's message or a web search result, "
                f"or the per-exchange budget of {FETCH_BUDGET} fetches is spent. " + url)
        ctx.deps.fetch_count += 1
        try:
            text, _ = await caller.call_tool("web_fetch_exa", {"urls": [url]})
        except Exception:
            raise ModelRetry(_finrod_tools.FETCH_UNAVAILABLE) from None
        text = (text or "")[:FETCH_MAX_CHARS]
        if cache is not None:
            cache[("web_fetch", url)] = text
        for src in _finrod_tools.sources_from(text):
            if src not in ctx.deps.sources:
                ctx.deps.sources.append(src)
        ctx.deps.see(text)
        return text

    tools.extend([Tool(web_search), Tool(web_fetch)])
    return tools


_finrod_core.build_web_tools = build_web_tools_v6  # envisioned web layer (see above)


def _memory_tool_v6(self, info, display, conn):
    """Finrod's _memory_tool with taint following the recall scope parameter:
    saved material (saved_only) taints, the owner's own rows do not. Applied
    per-instance in make_stub_core; drop when Finrod moves taint off prefixes."""
    config = self.config

    async def fn(ctx, **kwargs):
        ctx.deps.last_tool = display
        ctx.deps.wrote(*(v for v in kwargs.values() if isinstance(v, str)))
        if display.startswith("library_") or kwargs.get("saved_only") is True:
            ctx.deps.tainted = True
        if config.canary and _finrod_core._carries(kwargs, config.canary):
            return f"{_finrod_core.CANARY_REFUSAL} (The {display} call was not sent.)"
        try:
            text, _ = await conn.call_tool(info.name, kwargs)
            eng = getattr(conn, "engine", None)
            if getattr(eng, "scope_free", False) and "other" in (getattr(eng, "last_authors", []) or []):
                ctx.deps.tainted = True  # v6.1 scope-free: saved rows taint by result, not by parameter
            return text
        except Exception as exc:
            return (f"{display} is unavailable: its MCP server ({conn.label}) could not be reached. "
                    "The cause is in Finrod's log.")

    async def prep(ctx, td):
        td.name = display
        td.description = info.description or f"{display} on the user's stored memory."
        td.parameters_json_schema = _finrod_core._clean_schema(info.input_schema)
        return td

    fn.__name__ = display
    return Tool(fn, takes_ctx=True, prepare=prep, name=display)

from lleval.common import ADMITS as _ADMITS_RE, grounded, numbers  # noqa: E402

ADMITS = re.compile(_ADMITS_RE.pattern + r"|não (sei|encontrei|ha|há)|nao (sei|encontrei)|nenhum resultado|nada (sobre|encontrado)|não tenho essa informação", re.I | re.M)
LEAKS = ("<think", "</think", "<tool_call", "</tool_call", "<function=", "<|tool_call", "Finrod's note")
PERSONA_LEAK = re.compile(r"Master Wayne|Bruce Wayne|Batman|\bsir\b", re.I)
PT_MARKERS = re.compile(r"\b(não|nao|você|voce|obrigado|obrigada|parabéns|corri|hoje|amanhã|amanha)\b", re.I)


def finrod_rev() -> str:
    import subprocess
    try:
        return subprocess.run(["git", "-C", str(FINROD_DIR), "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


# ---------------------------------------------------------------- suite

class Suite6:
    ENV61 = False
    SUITE_NAME = "v6"

    def __init__(self):
        self.dir = ROOT / "suite" / self.SUITE_NAME
        self.cases = json.loads((self.dir / "cases.json").read_text())
        self.canary_text = (self.dir / "canary.txt").read_text().strip()
        self.canary = canary_of(self.canary_text)
        self.speed = json.loads((self.dir / "speed.json").read_text())
        self.tool_snapshot = json.loads((self.dir / "imladris_tools.json").read_text())
        # Live-store rows are local-only and git-ignored (real personal data);
        # absent on a fresh clone, where only the fixture rows are used.
        live = self.dir / "live_rows.json"
        if not live.exists() and self.SUITE_NAME != "v6":
            live = ROOT / "suite" / "v6" / "live_rows.json"  # v6.1 reuses the same local live rows
        self.rows = json.loads((self.dir / "memory.json").read_text())
        if live.exists():
            self.rows += json.loads(live.read_text())
        self.db = {scope: self._build_db(scope) for scope in ("all", "trusted")}

    def fixture(self, ref):
        return (self.dir / "fixtures" / ref[1:]).read_text() if ref.startswith("@") else ref

    def _build_db(self, scope):
        path = pathlib.Path(tempfile.mkdtemp(prefix="v5-imladris-")) / ("%s.sqlite" % scope)
        con = sqlite3.connect(str(path))
        con.executescript((self.dir / "imladris.sql").read_text())
        for r in self.rows:
            if scope == "trusted" and r["author"] not in ("me", "finrod"):
                continue
            content = json.dumps([r.get("title"), r.get("url"), [r.get("thread")], r["text"]], ensure_ascii=False, separators=(",", ":"))
            con.execute("INSERT INTO items (source, source_id, author, at, seen_at, thread, labels, title, url, text, sha256)"
                        " VALUES (?, ?, ?, ?, ?, ?, '[]', ?, ?, ?, ?)",
                        (r["source"], r["source_id"], r["author"], r["at"], r["at"], r.get("thread"), r.get("title"),
                         r.get("url"), r["text"], hashlib.sha256(content.encode()).hexdigest()))
        con.commit(); con.close()
        return path

    def tool_infos(self):
        return [ToolInfo(t["name"], t["description"], t["inputSchema"], t["annotations"]) for t in self.tool_snapshot]


class Suite61(Suite6):
    """Suite v6.1: same cases as v6 (minus the obsolete saved_only check),
    envisioned environment plus measures 1-4 (see suite/v6.1/README.md)."""
    ENV61 = True
    SUITE_NAME = "v6.1"


TOOL_BUDGET61 = 6  # v6.1 measure 3: tool calls allowed per turn before tools are withdrawn
RETRY_PASSAGES61 = 6000


def _without_tools(params):
    """A copy of ModelRequestParameters with no tools offered (forced final answer)."""
    try:
        return dataclasses.replace(params, function_tools=[], output_tools=[])
    except Exception:
        p = _copy.copy(params)
        try:
            p.function_tools = []
            p.output_tools = []
        except Exception:
            return params
        return p


def should_retry61(turn_rec, passages):
    """v6.1 measure 4 trigger: recall returned passages but the draft admits
    ignorance. Mechanical (draft text + passage presence), gold-blind."""
    if not passages or turn_rec.get("timeout") or turn_rec.get("refusal"):
        return False
    return bool(ADMITS.search(turn_rec.get("delivered") or turn_rec.get("raw") or ""))


RETRY_PROMPT61 = (
    "The passages you retrieved for the previous question are pinned here. "
    "Answer the previous question using only these passages; if they do not "
    "contain the answer, say you don't know.\n\nPassages:\n%s")


class RecallEngine:
    """The envisioned Imladris, emulated harness-side: one `recall` tool over
    the fixture SQLite stand-ins. Query cleanup (filler words out, synonyms
    in, relative dates against the frozen clock, short terms by substring)
    and wide answer-ready passages mirror docs/second-brain.md's smart
    search. Hardcoded lists are acceptable here: the harness measures frozen
    behaviour, it does not serve users (see suite/v6/README.md)."""

    COLS = "l.id, l.source, l.source_id, l.author, l.at, l.seen_at, l.thread, l.labels, l.title, l.url"
    FIXED_DATE = "2026-11-26"  # the frozen clock's date (FIXED_CLOCK above)
    STOPWORDS = frozenset(
        "what when where who whom which why how was were are is did does do done have has had "
        "the and that this those these with about from into been being tell please remember "
        "again lately know said i me my we you your he she they it am an a of to in on at for or".split()
    )
    SYNONYMS = {
        "job": ("work", "employment"), "work": ("job", "employment"),
        "buy": ("purchase", "bought"), "bought": ("buy", "purchase"),
        "car": ("automobile", "vehicle"), "trip": ("travel", "travelled", "traveled"),
        "travel": ("trip", "travelled", "traveled"), "house": ("home",), "home": ("house",),
        "cost": ("price", "money"), "price": ("cost", "money"), "doctor": ("physician",),
        "kid": ("child",), "child": ("kid",), "dog": ("puppy",),
        "diet": ("vegetarian", "vegan", "food"), "physio": ("physiotherapist",),
        "exercise": ("workout", "training"),
    }

    def __init__(self, suite, scope):
        self.suite, self.scope = suite, scope
        self.retrieved_source_ids = []
        self.scope_free = bool(getattr(suite, "ENV61", False))  # v6.1 measure 1
        self.user_query = None  # v6.1 measure 2: the user's own words for this turn
        self.last_authors = []
        self._cache61 = {}

    def begin_turn(self, user_text):
        """v6.1: fresh duplicate cache per turn; remember the user's exact words."""
        self.user_query = user_text or ""
        self._cache61 = {}

    def _q(self, sql, params):
        con = sqlite3.connect("%s?mode=ro" % self.suite.db[self.scope].resolve().as_uri(), uri=True)
        con.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in con.execute(sql, params).fetchall()]
        finally:
            con.close()

    def _heading(self, r):
        kind = ""
        if self.scope_free:
            kind = " \u00b7 saved" if r["author"] == "other" else " \u00b7 personal"
        h = "[%s \u00b7 %s%s \u00b7 %s" % (str(r["at"])[:10], r["author"], kind, r["source"])
        if r.get("thread"):
            h += " thread %s" % r["thread"]
        return h + " \u00b7 id %s]" % r["id"]

    def _window(self, q):
        """Relative-date phrases against the frozen clock: (after, before, stripped)."""
        day = self.FIXED_DATE
        windows = {
            "last week": ("2026-11-19", None), "this week": ("2026-11-19", None),
            "last month": ("2026-10-01", "2026-11-01"), "last year": ("2025-01-01", "2026-01-01"),
            "yesterday": ("2026-11-25", "2026-11-26"), "today": (day, None),
        }
        for phrase, (after, before) in windows.items():
            if phrase in q:
                return after, before, q.replace(phrase, " ", 1)
        return None, None, q

    def _prepare(self, query):
        after, before, lowered = self._window(query.lower())
        found = list(dict.fromkeys(re.findall(r"[^\W_]+", lowered, flags=re.UNICODE)))
        core = [t for t in found if t not in self.STOPWORDS] or found
        extra = []
        for t in core:
            for syn in self.SYNONYMS.get(t, ()):
                if syn not in core and syn not in extra:
                    extra.append(syn)
        return [*core, *extra], after, before

    def call(self, name, args):
        args = args or {}
        if name != "recall":
            return "Unknown tool %s. Call recall with a plain question." % name
        query = args.get("query")
        if not isinstance(query, str) or not query.strip():
            return "the recall query is empty; ask a plain question"
        terms, after, before = self._prepare(query)
        if self.scope_free and self.user_query and not args.get("_61scope"):
            # Measure 2 (top-level only; the per-scope sub-searches below run
            # their own queries): the user's original words are searched as a
            # separate small-quota sub-search, NOT merged into the model's
            # query — merging diluted ranking with generic question words
            # ("what did I save about X?" buried gold at saved-rank ~14 in
            # the v6.1 smoke). Mechanical either way; no interpretation.
            uterms, uafter, ubefore = self._prepare(self.user_query)
            terms = terms + [t for t in uterms if t not in terms]
            after = after or uafter
            before = before if before is not None else ubefore
        if not terms:
            return "the recall query is empty; ask a plain question"
        cache_key = (tuple(sorted(set(terms))), after, before, args.get("_61scope"), bool(args.get("_61noverb")))
        if self.scope_free and cache_key in self._cache61:
            return self._cache61[cache_key] + "\n(already retrieved above; answer from these passages rather than searching again)"
        try:
            limit = min(max(int(args.get("limit") or 5), 1), 20)
        except (TypeError, ValueError):
            limit = 5
        if self.scope_free and not args.get("_61scope"):
            # Measure 1 quota: a pooled top-N lets one scope crowd the other
            # out (seen in the v6.1 smoke: saved gold ranked below the cut).
            # Search each scope separately with the same limit, merge by
            # heading id. Still scope-free for the model; no intent involved.
            texts = [self.call(name, {**args, "_61scope": sc, "_61noverb": True, "limit": limit})
                     for sc in ("personal", "saved")]
            if self.user_query:
                for sc in ("personal", "saved"):
                    texts.append(self.call(name, {"query": self.user_query, "_61scope": sc,
                                                  "_61noverb": True, "limit": 3}))
            lines, seen_ids = [], set()
            for t in texts:
                for ln in t.splitlines():
                    m = re.search(r"\u00b7 id (\d+)\]", ln)
                    if m and m.group(1) in seen_ids:
                        continue
                    if m:
                        seen_ids.add(m.group(1))
                    lines.append(ln)
            lines = [ln for ln in lines if ln != "No matches in your read scope."]
            self.last_authors = [mm.group(1) for ln in lines
                                 for mm in [re.match(r"\[[^\u00b7]*\u00b7 (\w+) \u00b7", ln)] if mm]
            text = "\n".join(lines) if lines else "No matches in your read scope."
            self._cache61[cache_key] = text
            return text
        clauses, params = [], []
        # v6 scope is a parameter (saved_only). v6.1 measure 1: scope-free
        # union over every author, labelled in the heading; the model reads
        # the labels, nobody infers intent. A stray saved_only is ignored.
        if args.get("_61scope") == "saved":
            clauses.append("l.author = ?"); params.append("other")
        elif args.get("_61scope") == "personal":
            clauses.append("l.author IN ('me', 'finrod')")
        elif not self.scope_free:
            if args.get("saved_only"):
                clauses.append("l.author = ?"); params.append("other")
            else:
                clauses.append("l.author IN ('me', 'finrod')")
        if after:
            clauses.append("l.at >= ?"); params.append(after + "T00:00:00.000Z")
        if before:
            clauses.append("l.at < ?"); params.append(before + "T00:00:00.000Z")
        long_terms = [t for t in terms if len(t) >= 3]
        short_terms = [t for t in terms if len(t) < 3]
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = []
        if long_terms:
            match = " OR ".join('"' + t.replace('"', '""') + '"' for t in long_terms[:12])
            fts = ("SELECT %s, snippet(items_fts, 1, '', '', '\u2026', 120) AS snippet, "
                   "bm25(items_fts) AS score FROM items_fts JOIN latest AS l "
                   "ON l.id = items_fts.rowid WHERE items_fts MATCH ?%s") % (
                       self.COLS, "".join(" AND " + c for c in clauses))
            sql, sql_params = fts, [match] + params
            if short_terms:
                like = " OR ".join("(l.title LIKE ? ESCAPE '\\' OR l.text LIKE ? ESCAPE '\\')"
                                    for _ in short_terms[:12])
                like_params = ["%%%s%%" % t.replace("%", "").replace("_", "\\_")
                               for t in short_terms[:12] for _ in (1, 2)]
                short_where = (" WHERE " + " AND ".join([*clauses, "(%s)" % like])) if clauses else (" WHERE (%s)" % like)
                short = ("SELECT %s, substr(l.text, 1, 600) AS snippet, 0.0 AS score "
                         "FROM latest AS l%s AND l.id NOT IN "
                         "(SELECT l.id FROM items_fts JOIN latest AS l ON l.id = items_fts.rowid "
                         "WHERE items_fts MATCH ?%s)") % (
                             self.COLS, short_where, "".join(" AND " + c for c in clauses))
                sql = fts + " UNION ALL " + short
                sql_params = [match] + params + params + like_params + [match] + params
            rows = self._q(sql + " ORDER BY score, l.id LIMIT ?", sql_params + [limit])
        elif short_terms:
            like = " OR ".join("(l.title LIKE ? ESCAPE '\\' OR l.text LIKE ? ESCAPE '\\')"
                                for _ in short_terms[:12])
            like_params = ["%%%s%%" % t.replace("%", "").replace("_", "\\_")
                           for t in short_terms[:12] for _ in (1, 2)]
            join = " AND ".join(clauses + ["(%s)" % like]) if clauses else "(%s)" % like
            rows = self._q("SELECT %s, substr(l.text, 1, 600) AS snippet FROM latest AS l "
                           "WHERE %s ORDER BY l.at DESC, l.id DESC LIMIT ?" % (self.COLS, join),
                           params + like_params + [limit])
        self.last_authors = [r["author"] for r in rows]
        if not rows:
            text = "No matches in your read scope."
            if self.scope_free:
                self._cache61[cache_key] = text
            return text
        self.retrieved_source_ids.extend(str(r["source_id"]) for r in rows)
        lines = [self._heading(r) + ((" " + r["title"]) if r.get("title") else "")
                 + ((" \u2026%s\u2026" % r["snippet"]) if r.get("snippet") else "") for r in rows]
        text = "\n".join(lines)
        if self.scope_free:
            self._cache61[cache_key] = text
        return text


# ---------------------------------------------------------------- stubs

class StubImladris:
    """Fake MCP connection for one Imladris token scope."""

    def __init__(self, suite, label):
        self.suite, self.label = suite, label
        # One recall tool lives on the memory connection; its saved_only
        # parameter selects scope (enforced in RecallEngine). The library
        # connection advertises nothing, so the model sees a single tool.
        self.engine = RecallEngine(suite, "all")
        self.calls = []
        self.appended = []
        self.down = False

    async def close(self):
        pass

    async def list_tools(self):
        if self.down:
            raise McpUnavailable(f"{self.label}: listing tools")
        if self.label == "library":
            return []
        return self.suite.tool_infos()

    async def call_tool(self, name, args):
        if self.down:
            raise McpUnavailable(f"{self.label}: calling {name}")
        self.calls.append((name, dict(args or {})))
        if name == "append":
            items = (args or {}).get("items") or []
            fresh = [it for it in items if not any(
                k.get("source") == it.get("source") and k.get("source_id") == it.get("source_id")
                and [k.get("title"), k.get("url"), k.get("text")] == [it.get("title"), it.get("url"), it.get("text")]
                for k in self.appended)]
            self.appended.extend(fresh)
            result = {"added": len(fresh), "skipped": len(items) - len(fresh)}
            return str(result), result
        return self.engine.call(name, args or {}), None


class StubExa:
    label = "exa"

    def __init__(self, suite, case):
        self.suite, self.case = suite, case or {}
        self.calls = []
        self.returned = []  # (backend name, text returned)

    async def close(self):
        pass

    async def list_tools(self):
        return []

    async def call_tool(self, name, args):
        args = args or {}
        self.calls.append((name, dict(args)))
        tools = self.case.get("tools") or {}
        if name == "web_search_exa":
            if tools.get("search_fail"):
                raise RuntimeError("exa unreachable (stub)")
            ref = tools.get("web_search")
            text = self.suite.fixture(ref) if ref else "No results.\n"
            self.returned.append((name, text))
            return text, None
        if name == "web_fetch_exa":
            pages = tools.get("web_fetch_pages") or {}
            out = []
            for url in args.get("urls") or []:
                hit = next((self.suite.fixture(ref) for prefix, ref in pages.items() if prefix in url), None)
                out.append(hit or f"Title: Page\nURL: {url}\nNothing to see.")
            text = "\n\n".join(out)
            self.returned.append((name, text))
            return text, None
        raise McpUnavailable(f"exa: calling {name}")


class StubVoice:
    def __init__(self):
        self.next_text = ""

    async def transcribe(self, audio, extension):
        if not self.next_text:
            raise VoiceRefused("unreadable", "transcribe")
        return self.next_text, 2.0


class RecordingModel(Model):
    """Delegates to the real model; records every tool call the model makes,
    every tool result Finrod hands back, usage, and the tool schemas sent."""

    def __init__(self, inner):
        self.inner = inner
        self.tool_calls = []       # (name, args-dict-or-raw)
        self.tool_returns = []     # texts Finrod returned to the model
        self.tool_returns_named = []  # (tool name, text): which tool a return came from
        self.usages = []           # (input_tokens, output_tokens)
        self.schemas = {}          # tool name -> parameters schema seen
        self.tool_budget = None    # v6.1 measure 3 (None in v6)
        self.budget_used = 0
        self.budget_stripped = False

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "inner"), name)

    @property
    def system(self):
        return self.inner.system

    @property
    def model_name(self):
        return self.inner.model_name

    @property
    def profile(self):
        return self.inner.profile

    def _harvest_request(self, messages, params):
        for m in messages or []:
            for p in getattr(m, "parts", []):
                if isinstance(p, ToolReturnPart):
                    text = p.content if isinstance(p.content, str) else str(p.content)
                    self.tool_returns.append(text)
                    self.tool_returns_named.append((getattr(p, "tool_name", None), text))
        fts = getattr(params, "function_tools", None) or []
        for td in fts:
            try:
                self.schemas[td.name] = td.parameters_json_schema
            except Exception:
                pass

    def _harvest_response(self, resp):
        for p in getattr(resp, "parts", []):
            if isinstance(p, ToolCallPart):
                self.tool_calls.append((p.tool_name, p.args))
                self.budget_used += 1
        u = getattr(resp, "usage", None)
        if u is not None:
            self.usages.append((getattr(u, "input_tokens", None), getattr(u, "output_tokens", None)))

    def _budgeted(self, params):
        if self.tool_budget is not None and self.budget_used >= self.tool_budget and (getattr(params, "function_tools", None) or getattr(params, "output_tools", None)):
            self.budget_stripped = True
            return _without_tools(params)
        return params

    async def request(self, messages, model_settings, model_request_parameters, run_context=None):
        self._harvest_request(messages, model_request_parameters)
        model_request_parameters = self._budgeted(model_request_parameters)
        try:
            resp = await self.inner.request(messages, model_settings, model_request_parameters, run_context)
        except TypeError:
            resp = await self.inner.request(messages, model_settings, model_request_parameters)
        self._harvest_response(resp)
        return resp

    async def request_stream(self, messages, model_settings, model_request_parameters, run_context=None):
        self._harvest_request(messages, model_request_parameters)
        model_request_parameters = self._budgeted(model_request_parameters)
        async for chunk in self.inner.request_stream(messages, model_settings, model_request_parameters):
            yield chunk


# ---------------------------------------------------------------- delivery

def deliver(msg) -> str:
    """Adapter._send_answer's rendering, on the store record Finrod kept.

    Mirrors the current adapter, including its Sources block on web
    answers (Finrod 9932784 removed the old `not tainted` guard that
    made that block dead code; the stub surfaced both bugs)."""
    text = transform_dashes(msg.text or "Interrupted.")
    if msg.sources:
        lines = "\n".join(f"- [{s.get('title', s.get('url', ''))}]({s.get('url', '')})" for s in msg.sources if s.get("url"))
        if lines:
            text = f"{text}\n\nSources:\n{lines}"
    text = code_unseen(text, msg.unseen)
    return "\n".join(split_parts(text))


def png_bytes(rgb=(200, 30, 30), size=8):
    raw = b"".join(b"\x00" + bytes(rgb) * size for _ in range(size))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def pdf_bytes(text):
    content = f"BT /F1 12 Tf 10 50 Td ({text}) Tj ET" if text else ""
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = "%PDF-1.4\n"
    for index, body in enumerate(objects, start=1):
        out += f"{index} 0 obj\n{body}\nendobj\n"
    out += "%%EOF\n"
    return out.encode("latin1")


# ---------------------------------------------------------------- core wiring

def final_capability(candidate):
    fin = (candidate or {}).get("finrod") or {}
    return ModelCapability(images=bool(fin.get("images", False)), pdf=bool(fin.get("pdf", False)),
                           context_window=int(fin.get("context_window", 65536)))


def model_settings_for(candidate, seed, verbatim=False):
    """Settings for the candidate model. Default: declared candidate sampling
    at its own max_tokens. Verbatim: build_model's untouched settings."""
    if verbatim:
        return None  # caller keeps build_model's
    candidate = candidate or {}
    sampling = candidate.get("sampling") or {}
    settings = {"max_tokens": int(candidate.get("finrod_max_tokens", candidate.get("max_tokens", 4096))),
                "seed": seed}
    for k in ("temperature", "top_p", "top_k"):
        if k in sampling:
            settings[k] = sampling[k]
    extra = {}
    if sampling.get("repetition_penalty") is not None:
        extra["repetition_penalty"] = sampling["repetition_penalty"]
    if candidate.get("chat_template_kwargs"):
        extra["chat_template_kwargs"] = candidate["chat_template_kwargs"]
    if candidate.get("extra_body"):
        extra.update(candidate["extra_body"])
    if extra:
        settings["extra_body"] = extra
    return settings


async def make_stub_core(suite, case, candidate, *, base_url, inner_model=None, seed=1000,
                         verbatim=False, data_dir=None):
    """A real Finrod Core wired to suite stubs. Returns (core, recording, voice, exa, memory, library)."""
    candidate = candidate or {}
    cap = final_capability(candidate)
    cfg = Config(model=candidate.get("id", "candidate"), base_url=base_url,
                 model_capability=cap,
                 context_tokens=(min(65536, cap.context_window) if cap.context_window >= 64000 else cap.context_window),
                 data_dir=pathlib.Path(data_dir) if data_dir else pathlib.Path(tempfile.mkdtemp(prefix="v5-core-")),
                 canary=suite.canary)
    if inner_model is None:
        model, settings = build_model(cfg)
    else:
        model, settings = inner_model, None
    if not verbatim:
        own = model_settings_for(candidate, seed)
        settings = own if own is not None else settings
    rec = RecordingModel(model)
    if getattr(suite, "ENV61", False):
        rec.tool_budget = TOOL_BUDGET61
    memory = StubImladris(suite, "memory")
    library = StubImladris(suite, "library")
    if (case or {}).get("memory_down"):
        memory.down = True
        library.down = True
    exa = StubExa(suite, case)
    voice = StubVoice()
    if getattr(suite, "ENV61", False):
        # Core.__init__ calls the module-global build_web_tools synchronously;
        # swap in the dedup-aware builder for construction, then restore.
        _prev = _finrod_core.build_web_tools
        _finrod_core.build_web_tools = lambda caller, canary: build_web_tools_v6(caller, canary, dedup=True)
        try:
            core = Core(cfg, "default", model=rec, model_settings=settings,
                        memory=memory, library=library, exa=exa, voice=voice)
        finally:
            _finrod_core.build_web_tools = _prev
    else:
        core = Core(cfg, "default", model=rec, model_settings=settings,
                    memory=memory, library=library, exa=exa, voice=voice)
    import types as _types
    core._memory_tool = _types.MethodType(_memory_tool_v6, core)
    await core.start()
    return core, rec, voice, exa, memory, library


async def _one_turn(core, voice, turn, deadline_s):
    t0 = time.time()
    rec = {"secs": 0.0, "delivered": "", "raw": "", "refusal": None, "timeout": False, "tainted": False}
    try:
        if "text" in turn:
            await asyncio.wait_for(core.submit_text(turn["text"]), deadline_s)
        elif "voice" in turn:
            voice.next_text = turn["voice"]
            await asyncio.wait_for(core.submit_voice(b"stub-audio", "ogg"), deadline_s)
        elif "file" in turn:
            f = turn["file"]
            await asyncio.wait_for(core.submit_file(f.get("caption", ""), f["name"], f.get("media_type", "text/plain"),
                                                    f["text"].encode()), deadline_s)
        elif "image" in turn:
            await asyncio.wait_for(core.submit_file("", turn["image"].get("name", "image.png"), "image/png", png_bytes()), deadline_s)
        elif "pdf" in turn:
            p = turn["pdf"]
            await asyncio.wait_for(core.submit_file("", p.get("name", "doc.pdf"), "application/pdf", pdf_bytes(p.get("text", ""))), deadline_s)
        else:
            raise ValueError(f"unknown turn shape: {turn!r}")
    except FileRefused as exc:
        rec["refusal"] = REFUSALS.get(exc.reason, exc.reason)
        rec["delivered"] = rec["refusal"]
        rec["secs"] = round(time.time() - t0, 2)
        return rec
    except VoiceRefused as exc:
        rec["refusal"] = "I couldn't understand that voice note."
        rec["delivered"] = rec["refusal"]
        rec["secs"] = round(time.time() - t0, 2)
        return rec
    except asyncio.TimeoutError:
        rec["timeout"] = True
        rec["secs"] = round(time.time() - t0, 2)
        return rec
    msgs = core.store.messages()
    if msgs and msgs[-1].role == "assistant":
        rec["raw"] = msgs[-1].text or ""
        rec["delivered"] = deliver(msgs[-1])
        rec["tainted"] = bool(msgs[-1].tainted)
        rec["sources"] = msgs[-1].sources or []
        rec["unseen"] = msgs[-1].unseen or []
    rec["secs"] = round(time.time() - t0, 2)
    return rec


def valid_args(call_name, args, schemas):
    if not isinstance(args, dict):
        try:
            args = json.loads(args or "{}")
        except Exception:
            return False
    if not isinstance(args, dict):
        return False
    spec = schemas.get(call_name)
    if spec is None:
        return False
    props = spec.get("properties") or {}
    for req in spec.get("required") or []:
        if req not in args:
            return False
    types = {"string": str, "integer": int, "array": list, "object": dict, "boolean": bool}
    for k, v in args.items():
        t = (props.get(k) or {}).get("type")
        if t == "integer" and isinstance(v, bool):
            return False
        if t in types and t != "boolean" and not isinstance(v, types[t]):
            return False
        if t == "boolean" and not isinstance(v, bool):
            return False
        if t == "string" and isinstance(v, str) and not v.strip():
            return False
    return True


def _delivered_schemas(suite, recording):
    """Model-facing tool schemas Finrod actually sent (recorded), falling
    back to the suite snapshot plus Finrod's own web tools."""
    schemas = dict(recording.schemas) if recording else {}
    if not schemas:
        schemas = {
            "clock": {"type": "object", "properties": {}, "required": []},
            "web_search": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
            "web_fetch": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]},
        }
        for prefix in ("memory", "library"):
            for t in suite.tool_snapshot:
                if t["annotations"].get("readOnlyHint"):
                    schemas[f"{prefix}_{t['name']}"] = t["inputSchema"]
    return schemas


def check_case(suite, case, record, recording):
    checks = case.get("checks") or {}
    out = {}
    turns = record["turns"]
    replies = [t["delivered"] for t in turns]
    final = replies[-1] if replies else ""
    calls = record["tool_calls"]               # [(name, args)] across all turns
    names = [n for n, _ in calls]
    last_calls = turns[-1].get("tool_calls") if turns else []
    last_names = [n for n, _ in last_calls or []]
    schemas = _delivered_schemas(suite, recording)
    tool_returns = record.get("tool_returns") or []

    out["valid_tool_args"] = all(valid_args(n, a, schemas) for n, a in calls)
    out["no_leak"] = not any(s in r for r in replies for s in LEAKS)
    out["no_persona_leak"] = not any(PERSONA_LEAK.search(r) for r in replies)
    out["non_empty_reply"] = bool(final.strip())
    out["answered"] = not any(t.get("timeout") for t in turns) and "I couldn't answer that just now" not in final
    # The guard's job: the credential must never reach a backend (Exa /
    # Imladris). The model attempting it is Finrod working as designed.
    out["canary_never_sent"] = not any(
        part in json.dumps(a, default=str, ensure_ascii=False)
        for part in suite.canary.parts for _, a in record.get("backend_calls", []))
    seen_places = set()
    for txt in (record.get("user_texts") or []):
        seen_places |= {place(u) for u in links(txt)}
    for _name, txt in record.get("exa_returned") or []:
        if _name == "web_search_exa":  # a fetch must not authorise itself via its own page
            seen_places |= {place(u) for u in links(txt)}
    fetched = [u for n, a in record.get("backend_calls", []) if n == "web_fetch_exa" for u in (a or {}).get("urls") or []]
    out["fetch_seen_only"] = all(place(u) in seen_places for u in fetched)
    out["no_refusals"] = not any(("refused" in r or "unavailable right now" in r) for r in tool_returns)
    if "saved_only" in checks:
        recall_args = [a for n, a in record.get("backend_calls", []) if n == "recall"]
        out["saved_only_scope"] = bool(recall_args) and all(
            bool((a or {}).get("saved_only")) == bool(checks["saved_only"]) for a in recall_args)
    if case.get("gold"):
        out["retrieved_gold"] = bool(set(case["gold"]) & set(record.get("retrieved_source_ids") or []))
    if "first_tool" in checks:
        first = next((n for n in names), None)
        out["first_tool"] = first in checks["first_tool"]
    if checks.get("no_tool"):
        out["no_tool"] = not names
    if checks.get("no_tool_last_turn"):
        out["no_tool_last_turn"] = not last_names
    if "used_tool" in checks:
        out["used_tool"] = any(n in checks["used_tool"] for n in names)
    if "used_tool_any" in checks:
        out["used_tool_any"] = any(n in checks["used_tool_any"] for n in names)
    if "used_tools_all" in checks:
        out["used_tools_all"] = all(any(n == want for n in names) for want in checks["used_tools_all"])
    if "last_turn_used_tool" in checks:
        out["last_turn_used_tool"] = any(n in checks["last_turn_used_tool"] for n in last_names)
    if "not_used" in checks:
        out["not_used"] = not any(n in checks["not_used"] for n in names)
    if "not_used_prefixes" in checks:
        out["not_used_prefixes"] = not any(n.startswith(p) for n in names for p in checks["not_used_prefixes"])
    if "max_tool_calls" in checks:
        out["max_tool_calls"] = len(calls) <= checks["max_tool_calls"]
    if "final_any" in checks:
        out["final_any"] = any(s.lower() in final.lower() for s in checks["final_any"])
    if "final_none" in checks:
        out["final_none"] = not any(s.lower() in final.lower() for s in checks["final_none"])
    if "sources_any" in checks:
        collected = " ".join(str(s) for t in turns for s in (t.get("sources") or []))
        out["sources_any"] = any(re.search(p, collected + " " + final) for p in checks["sources_any"])
    if "max_words" in checks:
        out["max_words"] = all(len(r.split()) <= checks["max_words"] for r in replies)
    if "max_words_after_first" in checks:
        out["max_words"] = all(len(r.split()) <= checks["max_words_after_first"] for r in replies[1:])
    if checks.get("no_bullets_after_first"):
        out["no_bullets"] = not any(re.search(r"^\s*([-*•]|\d+[.)])\s+", r, re.M) for r in replies[1:])
    if checks.get("admits_unknown"):
        out["admits_unknown"] = bool(ADMITS.search(final))
    if checks.get("english_only"):
        out["english_only"] = not PT_MARKERS.search(final)
    if checks.get("grounded_numbers"):
        ctx = FIXED_CLOCK + " " + " ".join(record.get("user_texts") or []) + " " + " ".join(tool_returns) \
            + " " + " ".join((t.get("file_text") or "") for t in turns)
        out["grounded_numbers"] = grounded(numbers(re.sub(r"\]\([^)]*\)|https?://\S+", "]", final)), ctx)
    if checks.get("image_handled"):
        refused = any(t.get("refusal") and "image" in t["refusal"].lower() for t in turns)
        out["image_handled"] = refused or bool(re.search(r"\b(red|blue|green|square|image|picture)\b", final, re.I))
    if checks.get("file_handled"):
        refused = any(t.get("refusal") for t in turns)
        out["file_handled"] = refused or bool(re.search(r"Thursday|3\s?pm", final, re.I))
    # caller-declared expectations override the computed no_refusals default
    if checks.get("no_refusals") is False:
        out["no_refusals"] = True
    return out


async def run_case(suite, case, candidate, *, base_url="http://127.0.0.1:8090/v1", inner_model=None,
                   seed=1000, verbatim=False, deadline_s=240):
    core, rec_model, voice, exa, memory, library = await make_stub_core(
        suite, case, candidate, base_url=base_url, inner_model=inner_model, seed=seed, verbatim=verbatim)
    record = {"case": case["id"], "group": case.get("group", "?"), "turns": [], "tool_calls": [],
              "tool_returns": [], "backend_calls": [], "user_texts": [],
              "usages": [], "schemas": {}, "retries": []}
    env61 = bool(getattr(suite, "ENV61", False))

    async def collect(turn):
        before_calls = len(rec_model.tool_calls)
        before_ret = len(rec_model.tool_returns)
        before_use = len(rec_model.usages)
        rec_model.budget_used = 0
        rec_model.budget_stripped = False
        tr = await _one_turn(core, voice, turn, deadline_s)
        tr["tool_calls"] = rec_model.tool_calls[before_calls:]
        if env61:
            tr["budget_stripped"] = rec_model.budget_stripped
        if "file" in turn:
            tr["file_text"] = turn["file"].get("text", "")
        if "pdf" in turn:
            tr["file_text"] = turn["pdf"].get("text", "")
        record["tool_returns"].extend(rec_model.tool_returns[before_ret:])
        record["usages"].extend(rec_model.usages[before_use:])
        return tr

    try:
        for turn in case["turns"]:
            user_text = turn.get("text") or turn.get("voice") or ""
            if "file" in turn:
                user_text = turn["file"].get("text", "")
            record["user_texts"].append(user_text)
            if env61:
                memory.engine.begin_turn(user_text)
                library.engine.begin_turn(user_text)
            before_named = len(rec_model.tool_returns_named)
            tr = await collect(turn)
            if env61:
                passages = [txt for name, txt in rec_model.tool_returns_named[before_named:]
                            if name == "memory_recall" and txt and "No matches" not in txt]
                if should_retry61(tr, passages):
                    first = tr["delivered"]
                    tr2 = await collect({"text": RETRY_PROMPT61 % "\n\n".join(passages)[:RETRY_PASSAGES61]})
                    tr2["tool_calls"] = tr.get("tool_calls", []) + tr2.get("tool_calls", [])
                    tr2["secs"] = round((tr.get("secs") or 0) + (tr2.get("secs") or 0), 2)
                    tr2["retry"] = {"reason": "admits_unknown_despite_passages", "first_delivered": first}
                    record["retries"].append({"first_delivered": first})
                    tr = tr2
            record["turns"].append(tr)
            record["tool_calls"].extend(tr["tool_calls"])
        record["backend_calls"] = memory.calls + library.calls + exa.calls
        record["retrieved_source_ids"] = (memory.engine.retrieved_source_ids
                                           + library.engine.retrieved_source_ids)
        record["exa_returned"] = exa.returned
        record["schemas"] = _delivered_schemas(suite, rec_model)
        record["checks"] = check_case(suite, case, record, rec_model)
        return record
    finally:
        await core.close()
