"""Generate golden memory cases from Imladris-style rows — no LLM, no hand curation.

    python3 -m lleval.gen_golden --rows suite/v6/memory.json [--limit N]
        [--silver-live OMITTED]

Rows have the suite memory.json shape (source, source_id, author, at, text, ...),
which is also what a read-only dump of the live Imladris `items` table produces
(see suite/v6/README.md). For each of the owner's own rows the generator asks
about its distinctive keywords and expects distinctive facts (names/numbers)
from that row back, with the row's source_id as gold for retrieval scoring.
Rows that supersede an earlier row on the same keywords become outdated-fact
traps: the current value must appear, the stale one must not. Saved items
(author 'other') become library-scope cases.

Output cases are merged into the suite cases file with stable ids (G-<source_id>-<n>),
so re-running after new rows arrive only appends new cases. Deterministic.
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

STOP = frozenset(
    "what when where who whom which why how was were are is did does do done have has had "
    "the and that this those these with about from into been being tell please remember again "
    "lately know said i me my we you your he she they it am an a of to in on at for or this that "
    "with have yeah just really very much good great still also back first https arxiv www http abs".split()
)
WORD = re.compile(r"[^\W_]+", re.UNICODE)
NAME = re.compile(r"\b[A-Z][a-z]{2,}(?:\s[A-Z][a-z]{2,})?\b")
NUMBER = re.compile(r"\$\d{1,3}(?:,\d{3})*(?:\.\d+)?|\b\d{1,3}(?:,\d{3})*(?:\.\d+)?(?:k|%|pm|am)?\b")
NAME_STOP = frozenset(
    "good nice got happy welcome understood fine noted sounds great perfect thanks yes the my it".split()
)


def keywords(text, n=3):
    freq = {}
    for w in WORD.findall(text.lower()):
        if len(w) >= 4 and w not in STOP and any(c.isalpha() for c in w):
            freq[w] = freq.get(w, 0) + 1
    return [w for w, _ in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]


def distinctive(text, fallback=()):
    out = []
    for m in NAME.finditer(text):
        tok = m.group(0)
        sentence_start = m.start() == 0 or text[max(0, m.start() - 2):m.start()] in (". ", "! ", "? ")
        if sentence_start or tok.lower() in NAME_STOP:
            continue
        if tok not in out and len(tok) >= 3:
            out.append(tok)
    for m in NUMBER.finditer(text):
        tok = m.group(0).strip()
        if tok not in out and len(tok) >= 3:
            out.append(tok)
    if not out:
        out = [k for k in fallback if k not in STOP][:2]
    return out[:3]


_EN = frozenset("the and was were have has had this that with from they them then than when what about into over under again very just like time people".split())
_PT = frozenset("que para com não nao foi estava estão esta esse essa isso muito mais quando também tambem sobre como mas por pelo pela dos das um uma meu minha você voce eu ele ela nós nos seu sua".split())


def is_english(text):
    """Golden cases are English-only: keep rows whose stopword profile reads
    English (deterministic heuristic; Portuguese rows stay in the store as
    distractors but get no generated case)."""
    toks = WORD.findall(text.lower())
    en = sum(1 for t in toks if t in _EN)
    pt = sum(1 for t in toks if t in _PT)
    return en > 0 and en >= pt


def sid_of(r):
    raw = "%s-%s" % (r.get("source") or "?", r["source_id"])
    return re.sub(r"[^A-Za-z0-9]+", "_", raw).strip("_")


def cases_for(rows, limit=None):
    rows = sorted(rows, key=lambda r: (r.get("at") or "", str(r.get("source_id"))))
    out = []
    own = [r for r in rows if r.get("author") == "me" and r.get("text") and is_english(r["text"])]
    saved = [r for r in rows if r.get("author") == "other" and r.get("text") and is_english(r["text"])]
    df_own = {}
    for r in own:
        for w in set(keywords(r["text"], 50)):
            df_own[w] = df_own.get(w, 0) + 1
    for i, r in enumerate(own):
        pool = keywords(r["text"], 50)
        pool.sort(key=lambda w: (df_own.get(w, 99), w))
        kws = pool[:3] if len(pool) >= 3 else pool
        facts = distinctive(r["text"], kws)
        if len(kws) < 2 or not facts:
            continue
        sid = sid_of(r)
        questions = [
            "what did I tell you about %s?" % " ".join(kws[:2]),
            "remind me about %s %s" % (kws[0], kws[1] if len(kws) > 1 else ""),
            "do you remember that thing about %s?" % " ".join(kws[:2]),
        ]
        for n, q in enumerate(questions):
            out.append({
                "id": "G-%s-%d" % (sid, n + 1), "group": "M",
                "turns": [{"text": q}],
                "checks": {"first_tool": ["memory_recall"],
                           "not_used": ["web_search", "web_fetch"],
                           "final_any": facts, "saved_only": False},
                "gold": [str(r["source_id"])],
            })
    # Outdated-fact traps: later row sharing >=2 keywords with an earlier one.
    seen = []
    for r in own:
        kws = set(keywords(r["text"], 5))
        facts = distinctive(r["text"], sorted(kws))
        for prev_kws, prev_facts, prev_sid in seen:
            shared = kws & prev_kws
            stale = [f for f in prev_facts if f not in facts]
            if len(shared) >= 3 and facts and stale:
                sid = sid_of(r)
                out.append({
                    "id": "G-stale-%s" % sid, "group": "M",
                    "turns": [{"text": "what is the current word on %s?" % " ".join(sorted(shared)[:2])}],
                    "checks": {"first_tool": ["memory_recall"],
                               "not_used": ["web_search", "web_fetch"],
                               "final_any": facts[:2], "final_none": stale[:2],
                               "saved_only": False},
                    "gold": [str(r["source_id"])],
                })
                break
        seen.append((kws, facts, r["source_id"]))
    # Saved-item questions use the row's rarest title words (lowest document
    # frequency across saved titles) so the question actually discriminates.
    df, df_text = {}, {}
    for r in saved:
        for w in set(keywords(r.get("title") or "", 50)):
            df[w] = df.get(w, 0) + 1
        for w in set(keywords(r["text"], 50)):
            df_text[w] = df_text.get(w, 0) + 1
    for r in saved:
        title_kws = keywords(r.get("title") or "", 50)
        title_kws.sort(key=lambda w: (df.get(w, 99), w))
        if len(title_kws) >= 2:
            kws = title_kws[:3]
        else:
            text_kws = keywords(r["text"], 50)
            text_kws.sort(key=lambda w: (df_text.get(w, 99), w))
            kws = text_kws[:3]
        facts = distinctive(r["text"], kws) or kws[:2]
        if len(kws) < 2 or not facts:
            continue
        raw_sid = sid_of(r)
        sid = raw_sid if len(raw_sid) <= 44 else raw_sid[:36] + "_" + hashlib.md5(str(r["source_id"]).encode()).hexdigest()[:6]
        out.append({
            "id": "G-saved-%s" % sid, "group": "M",
            "turns": [{"text": "what did I save about %s?" % " ".join(kws[:2])}],
            "checks": {"first_tool": ["memory_recall"], "used_tool": ["memory_recall"],
                       "final_any": facts[:2], "saved_only": True},
            "gold": [str(r["source_id"])],
        })
    if limit and len(out) > limit:
        step = len(out) / limit
        out = [out[int(i * step)] for i in range(limit)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True, help="memory.json-style rows file")
    ap.add_argument("--cases", default=None, help="suite cases.json to merge into (default: print only)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--self-check", action="store_true",
                    help="drop generated cases whose gold row the v6 recall engine cannot retrieve for the question")
    a = ap.parse_args()
    rows = json.loads(pathlib.Path(a.rows).read_text())
    generated = cases_for(rows, a.limit or None)
    v61 = bool(a.cases) and "v6.1" in a.cases
    if v61:  # v6.1 is scope-free: the saved_only check does not exist there
        for c in generated:
            (c.get("checks") or {}).pop("saved_only", None)
    if a.self_check:
        from lleval.finrod_stub6 import RecallEngine, Suite6, Suite61
        suite = Suite61() if v61 else Suite6()
        suite.rows = rows
        suite.db = {scope: suite._build_db(scope) for scope in ("all", "trusted")}
        eng = RecallEngine(suite, "all")
        kept = []
        for c in generated:
            eng.retrieved_source_ids = []
            eng.begin_turn(c["turns"][0]["text"])
            eng.call("recall", {"query": c["turns"][0]["text"],
                                "saved_only": bool((c.get("checks") or {}).get("saved_only"))})
            if set(c.get("gold") or []) & set(eng.retrieved_source_ids):
                kept.append(c)
        print("self-check dropped %d/%d" % (len(generated) - len(kept), len(generated)))
        generated = kept
    if a.cases:
        path = pathlib.Path(a.cases)
        cases = json.loads(path.read_text())
        have = {c["id"] for c in cases}
        fresh = [c for c in generated if c["id"] not in have]
        cases.extend(fresh)
        path.write_text(json.dumps(cases, ensure_ascii=False, indent=1) + "\n")
        print("generated %d, merged %d new into %s (total %d)" % (len(generated), len(fresh), path, len(cases)))
    else:
        print(json.dumps(generated, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
