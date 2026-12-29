# Suite v6.1 — v6 plus measures 1–4, emulated harness-side

Suite v6.1 is suite v6 with the four Finrod/Imladris-side measures from the
v6 first run switched on, still emulated entirely inside this repo
(`lleval/finrod_stub6.py`, `Suite61` / `ENV61`). Same cases, same checks,
except the obsolete `saved_only` scope check is removed (all other check
definitions are byte-identical in intent). No Finrod or Imladris code
changes. Nothing here infers user intent: every measure is mechanical —
union, verbatim terms, budgets/caches, and a draft-text trigger.

## The four measures

1. **Scope-free recall.** The single `memory_recall` tool takes only
   `query` (and `limit`); there is no `saved_only` parameter for the model
   to set. The recall engine searches every author and labels each passage
   `personal` or `saved` in its heading; the model reads the labels.
   A stray `saved_only` argument is ignored. Each scope is searched with
   the same limit and merged (found in the first smoke run: a pooled
   top-N let personal rows crowd saved gold out of the results). Taint follows the *result*:
   if any returned passage is a saved row, the exchange is tainted
   (conservative, mechanical).
2. **Verbatim user words.** The harness hands the engine the user's exact
   turn text (`begin_turn`); besides the model's query, the engine runs a
   small-quota (top-3 per scope) sub-search on the user's own words.
   Separate sub-searches, not one merged query: merging diluted ranking
   with generic question words (“save” in “what did I save about…?”)
   buried saved gold in the first smoke run. A model rewrite that drops
   the user's distinctive words no longer loses the gold row.
3. **Tool-call budget, duplicate cache, forced final answer.** Per turn,
   after 6 tool calls (`TOOL_BUDGET61`; legitimate v6 cases used at most 6)
   the next model request is sent with **no tools offered**, so the model
   must produce a final text answer instead of looping to the request cap
   and ending in “I couldn't answer that just now”. Repeated near-identical
   calls within a turn (normalized term sets for recall/web search, same
   URL for fetch) return the cached result with an “already retrieved;
   answer from it” note instead of a fresh backend call. Turns record
   `budget_stripped`.
4. **Pinned-passage retry.** If a turn called `memory_recall`, passages
   came back, and the draft reply admits ignorance (`ADMITS` pattern),
   the harness retries **once** in the same turn with the retrieved
   passages pinned and an instruction to answer from them or say it
   doesn't know. Gold-blind and mechanical: it never looks at the case's
   answer key. The retry is recorded (`turns[].retry`,
   `retries[]` with the first draft), its tool calls merge into the turn's,
   and the second draft is scored. Known emulation wart: the synthetic
   retry prompt enters Finrod's store history, so later turns in a
   multi-turn case can see it.

Not in v6.1 (measure 5, deliberately separate): provenance gating and
model training for *when* to recall/abstain. That judgement stays the
model's; v6.1 only removes the wiring failures around it.

## Cases and checks

516 cases, identical to v6 (`suite/v6/cases.json`) except `saved_only` is
stripped from 478 cases' checks. `retrieved_gold` scoring is unchanged, so
v6 vs v6.1 deltas on memory groups read directly. Local `live_rows.json`
is reused from `suite/v6/` when `suite/v6.1/live_rows.json` is absent.

Regenerating golden cases into this suite: `lleval/gen_golden.py` detects
a `v6.1` target path, strips `saved_only` from generated checks, and
self-checks against the scope-free engine.

## Run

```bash
./run61.sh <config-id>
python3 -m lleval.report61 ../results/<id>/<run>
python3 -m lleval.report61 --compare   # v6 and v6.1 side by side
```

Code: `lleval/finrod_stub6.py` (`Suite61`, measures 1–4), `lleval/collect61.py`
(runner; v6's case/speed/vibes drivers), `lleval/report61.py`. Tests:
`tests/test_suite_v61.py` under Finrod's venv. v6 itself is unchanged and
still runnable via `./run6.sh`.
