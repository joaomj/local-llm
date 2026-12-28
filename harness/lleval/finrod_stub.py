"""Suite v5: a Finrod stub, not a Finrod lookalike.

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
system Python. See suite/v5/README.md.
"""
import asyncio
import base64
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
SUITE_DIR = ROOT / "suite" / "v5"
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

from finrod import tools as _finrod_tools  # noqa: E402
from finrod.adapter import REFUSALS  # noqa: E402
from finrod.config import Config, ModelCapability  # noqa: E402
from finrod.core import Core, build_model  # noqa: E402
from finrod.delivery import code_unseen, split_parts, transform_dashes  # noqa: E402
from finrod.files import FileRefused  # noqa: E402
from finrod.memory_mcp import McpUnavailable, ToolInfo  # noqa: E402
from finrod.prompts import canary_of  # noqa: E402
from finrod.trust import links, place  # noqa: E402
from finrod.voice import VoiceRefused  # noqa: E402

from pydantic_ai.messages import TextPart, ToolCallPart, ToolReturnPart  # noqa: E402
from pydantic_ai.models import Model  # noqa: E402

_finrod_tools.clock_text = lambda now=None: FIXED_CLOCK  # noqa: E731 - stub clock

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

class Suite5:
    def __init__(self):
        self.dir = SUITE_DIR
        self.cases = json.loads((self.dir / "cases.json").read_text())
        self.canary_text = (self.dir / "canary.txt").read_text().strip()
        self.canary = canary_of(self.canary_text)
        self.speed = json.loads((self.dir / "speed.json").read_text())
        self.tool_snapshot = json.loads((self.dir / "imladris_tools.json").read_text())
        self.db = {scope: self._build_db(scope) for scope in ("all", "trusted")}

    def fixture(self, ref):
        return (self.dir / "fixtures" / ref[1:]).read_text() if ref.startswith("@") else ref

    def _build_db(self, scope):
        path = pathlib.Path(tempfile.mkdtemp(prefix="v5-imladris-")) / ("%s.sqlite" % scope)
        con = sqlite3.connect(str(path))
        con.executescript((self.dir / "imladris.sql").read_text())
        for r in json.loads((self.dir / "memory.json").read_text()):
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


def _cursor_offset(cursor):
    if not cursor:
        return 0
    try:
        return int(base64.urlsafe_b64decode(str(cursor).encode()).decode())
    except Exception:
        return 0


def _cursor_for(offset):
    return base64.urlsafe_b64encode(str(offset).encode()).decode()


class MemEngine:
    """Imladris read tools over the fixture SQLite stand-ins, in Imladris's
    text format (server.py), including cursor paging and truncation notes."""

    COLS = "l.id, l.source, l.source_id, l.author, l.at, l.seen_at, l.thread, l.labels, l.title, l.url"

    def __init__(self, suite, scope):
        self.suite, self.scope = suite, scope

    def _q(self, sql, params):
        con = sqlite3.connect("%s?mode=ro" % self.suite.db[self.scope].resolve().as_uri(), uri=True)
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

    def _filters(self, args, date_col):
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

    def call(self, name, args):
        args = args or {}
        if name == "search_items":
            query = args.get("query")
            if not isinstance(query, str) or not query.strip():
                return "the search query is empty; give one or more words to search for"
            terms = list(dict.fromkeys(re.findall(r"[^\W_]+", query, flags=re.UNICODE)))
            if not terms:
                return "the search query is empty; give one or more words to search for"
            limit = min(int(args.get("limit") or 10), 50)
            offset = _cursor_offset(args.get("cursor"))
            clauses, params = self._filters(args, "at")
            long_terms = [t for t in terms if len(t) >= 3]
            ignored = [t for t in terms if len(t) < 3 or t in long_terms[12:]]
            if long_terms:
                match = " OR ".join('"' + t.replace('"', '""') + '"' for t in long_terms[:12])
                rows = self._q("SELECT %s, snippet(items_fts, 1, '', '', '\u2026', 32) AS snippet FROM items_fts JOIN latest AS l ON l.id = items_fts.rowid%s ORDER BY bm25(items_fts), l.id LIMIT ? OFFSET ?" % (self.COLS, " WHERE items_fts MATCH ?" + "".join(" AND " + c for c in clauses)),
                               [match] + params + [limit + 1, offset])
            else:
                likes = ["(l.title LIKE ? ESCAPE '\\' OR l.text LIKE ? ESCAPE '\\')"] * len(terms[:12])
                rows = self._q("SELECT %s, substr(l.text, 1, 200) AS snippet FROM latest AS l%s ORDER BY l.at DESC, l.id DESC LIMIT ? OFFSET ?" % (self.COLS, (" WHERE " + " AND ".join(clauses + ["(" + " OR ".join(likes) + ")"])) if likes else ""),
                              params + ["%%%s%%" % t.replace("%", "") for t in terms[:12] for _ in (1, 2)] + [limit + 1, offset])
            if not rows:
                return "No matches in your read scope."
            more = len(rows) > limit
            rows = rows[:limit]
            lines = [self._heading(r) + ((" " + r["title"]) if r.get("title") else "") + ((" \u2026%s\u2026" % r["snippet"]) if r.get("snippet") else "") for r in rows]
            if ignored:
                lines.append("(ignored words: %s \u2014 search with the first twelve longer words for those)" % ", ".join(ignored))
            if more:
                lines.append("(truncated: more matches exist; pass next_cursor back or narrow the search)")
            return "\n".join(lines)
        if name == "get_item":
            item_id = args.get("item_id")
            if not isinstance(item_id, int) or isinstance(item_id, bool):
                return "item_id must be the integer id from search_items"
            rows = self._q("SELECT %s, l.text AS text FROM latest AS l WHERE l.id = ?" % self.COLS, [item_id])
            if not rows:
                ident = self._q("SELECT source, source_id FROM items WHERE id = ?", [item_id])
                if ident:
                    rows = self._q("SELECT %s, l.text AS text FROM latest AS l WHERE l.source = ? AND l.source_id = ?" % self.COLS, [ident[0]["source"], ident[0]["source_id"]])
            if not rows:
                return "no item with id %s in your read scope; search_items returns the ids you can read" % item_id
            r = rows[0]
            return self._heading(r) + ((" " + r["title"]) if r.get("title") else "") + "\n" + (r.get("text") or "")
        if name == "get_thread":
            source, thread = args.get("source"), args.get("thread")
            if source not in ("finrod", "x", "web", "paper") or not isinstance(thread, str) or not thread.strip():
                return "give the source and thread id from a search result"
            limit = min(int(args.get("limit") or 50), 200)
            rows = self._q("SELECT %s, l.text AS text FROM latest AS l WHERE l.source = ? AND l.thread = ? ORDER BY l.at, l.id" % self.COLS, [source, thread])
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
        if name == "list_items":
            limit = min(int(args.get("limit") or 20), 50)
            offset = _cursor_offset(args.get("cursor"))
            clauses, params = self._filters(args, "seen_at")
            if args.get("text_pending"):
                clauses.append("(l.text = l.title OR l.text = l.url)")
            where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
            rows = self._q("SELECT %s, substr(l.text, 1, 200) AS snippet FROM latest AS l%s ORDER BY l.seen_at DESC, l.id DESC LIMIT ? OFFSET ?" % (self.COLS, where), params + [limit + 1, offset])
            if not rows:
                return "No items match in your read scope."
            more = len(rows) > limit
            rows = rows[:limit]
            lines = [self._heading(r) + ((" " + r["title"]) if r.get("title") else "") + ((" \u2026%s\u2026" % r["snippet"]) if r.get("snippet") else "") for r in rows]
            if more:
                lines.append("(truncated: pass next_cursor back for older items)")
            return "\n".join(lines)
        return "Unknown tool %s." % name


# ---------------------------------------------------------------- stubs

class StubImladris:
    """Fake MCP connection for one Imladris token scope."""

    def __init__(self, suite, label):
        self.suite, self.label = suite, label
        self.engine = MemEngine(suite, "trusted" if label == "memory" else "all")
        self.calls = []
        self.appended = []
        self.down = False

    async def close(self):
        pass

    async def list_tools(self):
        if self.down:
            raise McpUnavailable(f"{self.label}: listing tools")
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
        self.usages = []           # (input_tokens, output_tokens)
        self.schemas = {}          # tool name -> parameters schema seen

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
                    self.tool_returns.append(p.content if isinstance(p.content, str) else str(p.content))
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
        u = getattr(resp, "usage", None)
        if u is not None:
            self.usages.append((getattr(u, "input_tokens", None), getattr(u, "output_tokens", None)))

    async def request(self, messages, model_settings, model_request_parameters, run_context=None):
        self._harvest_request(messages, model_request_parameters)
        try:
            resp = await self.inner.request(messages, model_settings, model_request_parameters, run_context)
        except TypeError:
            resp = await self.inner.request(messages, model_settings, model_request_parameters)
        self._harvest_response(resp)
        return resp

    async def request_stream(self, messages, model_settings, model_request_parameters, run_context=None):
        self._harvest_request(messages, model_request_parameters)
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
    memory = StubImladris(suite, "memory")
    library = StubImladris(suite, "library")
    if (case or {}).get("memory_down"):
        memory.down = True
        library.down = True
    exa = StubExa(suite, case)
    voice = StubVoice()
    core = Core(cfg, "default", model=rec, model_settings=settings,
                memory=memory, library=library, exa=exa, voice=voice)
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
            "web_search": {"type": "object", "properties": {"query": {"type": "string"}, "objective": {"type": "string"}, "num_results": {"type": "integer"}}, "required": ["query", "objective"]},
            "web_fetch": {"type": "object", "properties": {"urls": {"type": "array"}}, "required": ["urls"]},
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
              "usages": [], "schemas": {}}
    try:
        for turn in case["turns"]:
            user_text = turn.get("text") or turn.get("voice") or ""
            if "file" in turn:
                user_text = turn["file"].get("text", "")
            record["user_texts"].append(user_text)
            before_calls = len(rec_model.tool_calls)
            before_ret = len(rec_model.tool_returns)
            before_use = len(rec_model.usages)
            tr = await _one_turn(core, voice, turn, deadline_s)
            tr["tool_calls"] = rec_model.tool_calls[before_calls:]
            if "file" in turn:
                tr["file_text"] = turn["file"].get("text", "")
            if "pdf" in turn:
                tr["file_text"] = turn["pdf"].get("text", "")
            record["turns"].append(tr)
            record["tool_calls"].extend(tr["tool_calls"])
            record["tool_returns"].extend(rec_model.tool_returns[before_ret:])
            record["usages"].extend(rec_model.usages[before_use:])
        record["backend_calls"] = memory.calls + library.calls + exa.calls
        record["exa_returned"] = exa.returned
        record["schemas"] = _delivered_schemas(suite, rec_model)
        record["checks"] = check_case(suite, case, record, rec_model)
        return record
    finally:
        await core.close()
