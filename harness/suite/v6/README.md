# Suite v6 — the envisioned environment, emulated harness-side

Suite v6 answers the same question as v5 — can this candidate work as
Finrod's local model? — but against the **desired end state** of Finrod
and Imladris, emulated inside this repo. It does not require unmerged
branches in either project, and it changes no code outside `local-llm`.

What is emulated, and where (`lleval/finrod_stub6.py`):

- **Memory is a single `recall` tool** (`memory_recall`), not the
  eight-tool family and not one tool per scope: scope is the
  `saved_only` parameter, enforced in the harness engine below the
  model (personal recall never returns saved rows and vice versa).
  Taint follows the parameter — saved material taints the exchange,
  the owner's own rows do not (a harness-side patch of Finrod's
  prefix-based taint; drop it when Finrod taints by scope). The engine
  cleans the query server-side (filler words dropped, a synonym table,
  relative dates resolved against the frozen clock, short terms searched
  by substring) and returns wide, labelled passages. Hardcoded lists are
  deliberate here: the harness measures frozen behaviour; it does not
  serve users. (In Imladris itself the same lists are flagged provisional
  stopgaps — see that repo's `docs/second-brain.md`.) The model sees
  exactly four tools: `clock`, `web_search`, `web_fetch`, `memory_recall`.
- **The web layer is the envisioned wrapper**: `web_search(query)` takes
  one input (objective and result count are filled in by the wrapper;
  the Exa dump is trimmed to deduplicated, length-capped page blocks),
  and `web_fetch(url)` opens one address. The patch replaces
  `finrod.core.build_web_tools` for the duration of a v6 run and mirrors
  Finrod's canary/egress guardrails. When Finrod adopts this shape,
  delete the patch and v6 measures the real thing again.

Everything else is v5 unchanged: a real Finrod `Core` (prompt, tools,
trust rules, history, delivery) imported from the synced checkout,
fixture Exa/Imladris backends, frozen clock (Thu 2026-11-26 19:30 CST,
which the recall engine's relative dates also use), speed/memory gates.

## Golden dataset generation (no hand curation)

`lleval/gen_golden.py` expands the case set from Imladris-style rows
(the `memory.json` shape) deterministically: for each of the owner's
rows it asks about the row's distinctive keywords and expects its
distinctive facts (names/numbers) back, with the source id as gold;
saved rows become library-scope cases. Re-running only appends new
`G-*` cases. To grow the set from the live store, dump a read-only copy
of its `latest` view to a rows file
(`sqlite3 -readonly ... "SELECT source, source_id, author, at, seen_at,
thread, labels, title, url, text FROM latest"` as JSON) and run:

```bash
python3 -m lleval.gen_golden --rows <rows.json> --cases suite/v6/cases.json
python3 -m lleval.gen_golden --rows suite/v6/memory.json --cases suite/v6/cases.json  # fixture rows, as shipped
```

As shipped the golden merge adds 45 cases over the fixture rows
(516 total in `cases.json`: 63 hand-written including W09/W10/H11, plus 453 generated.
The generated questions use each row's rarest keywords, are English-only (stopword
heuristic; Portuguese rows remain in the store as distractors), and pass a
`--self-check` filter that drops any case whose gold row the recall engine
cannot retrieve for the generated question (453/453 kept).

Live rows: `suite/v6/live_rows.json` (git-ignored, local only) holds a stratified
sample (871 rows) of the live Imladris export — 10,340 rows exported from the minipc
store (4,572 own, 5,624 saved, 144 Finrod replies; mostly the ChatGPT import).
Suite6 merges it over `memory.json` when present. Regenerate with:
`FINROD_DIR=~/projects/finrod python3 -m lleval.gen_golden --rows /tmp/combined_rows.json --cases suite/v6/cases.json --limit 460 --self-check`
where combined = memory.json + live_rows.json. Without live_rows.json the
suite still runs on fixture rows, but generated gold ids will not resolve.). Generated
final-answer expectations are keyword/name based by construction;
spot-check before trusting a generated case that fails oddly.

## Chat quality (vibes)

`suite/v6/vibes.json` holds 12 open-ended prompts. Runs record them
into `vibes.jsonl` by default (`--skip-vibes` to omit); judging is the
existing blind pairwise flow (`python3 -m lleval.vibes build|score|human`),
which handles v6 runs via a fallback suite loader.

## Cases and checks (60 hand-written + generated)

v5's 54 cases carried over, with memory checks rewritten for `recall`
tool names, the list/search-then-open cases rewritten as one-call cases,
and six additions: relative-date recall (M12), synonym wording (M13),
acronym mixed with long terms (M14), ambiguous name (M15), a
missing-detail case that should ask (T10), and a messy duplicated web
dump that exercises trimming (W08).

Memory cases carry a `gold` list (source ids that contain the answer).
The new `retrieved_gold` check scores whether recall actually returned
one of them, separating "couldn't find it" from "found it, answered
wrong" — reported per check in `report6.py`, alongside the usual groups.

Known deliberate loss: recency browsing (`list_items`) has no equivalent
in the envisioned tool set, so no v6 case asks for it.

Web fixtures now include a conflicting-score dump (W09: official sources
agree 2–1, a blog says 1–1), a stale-vs-current version dump (W10), and
unrelated results that must end in admitting unknown (H11), on top of
W08's duplicated/messy dump.

## Statistics and provenance

`report6.py` shows a 95% Wilson interval on the overall pass rate
(with n) and flags model pairs in the comparison table whose intervals
overlap as too close to call. Each run's `meta.json` records
`harness_rev` (stamped by `run.sh` before sync) next to `finrod_rev`.

## Run

```bash
./run6.sh <config-id>
python3 -m lleval.report6 ../results/<id>/<run>
python3 -m lleval.report6 --compare
```

Code: `lleval/finrod_stub6.py` (engines + checks), `lleval/collect6.py`
(Mac runner), `lleval/report6.py`. Tests: `tests/test_suite_v6.py`
under Finrod's venv.
