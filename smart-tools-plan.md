# Smart tools plan: bigger golden evals, less judging, dumber model

Goal: Finrod's local model (LFM3-1.7B) should have to make as few
tool-use decisions as possible. The tools themselves — Imladris for
memory, the Exa web wrapper in Finrod for the web — should clean up
queries, pick sensible defaults, and return answer-ready text.
Finrod shows the small model few tools, each with one simple input.

Status: plan agreed 2026-12-28. Item 3 implemented 2026-12-28:
Imladris branch `smart-search` (commit 1801422), Finrod branch
`smart-web-tools` (commit 451ed8d; the Exa wrapper lives in Finrod,
there is no separate Exa repo). One deliberate deviation: `web_fetch`
kept its name (now one `url` input) so the v5 harness cases and tool
names in stored history stay valid. Not yet deployed to the Mac mini
or home server; v5 still stubs Imladris search (item 4). Owner decision
2026-12-28: the hardcoded cleanup lists in Imladris stay as-is for now
(flagged provisional on that branch, commit a8ae85e) — a general,
non-hardcoded replacement is future work there. The harness may keep
using hardcoded logic; its job is measuring, not serving patterns.
Harness v6 built 2026-12-28 in this repo only (`harness/suite/v6/`,
`lleval/finrod_stub6.py`, `collect6`/`report6`, `./run6.sh`): the
envisioned environment (recall-only memory with cleaned queries,
one-input trimmed web_search, single-url web_fetch) emulated
harness-side against a real Finrod Core, 60 cases with gold-item
retrieval scoring. No Finrod/Imladris code changed. Note: 5 v5 tests
fail while the local Finrod checkout sits on `smart-web-tools` (they
assert the old web_search schema) — pre-existing, unrelated to v6.

## 1. A bigger golden dataset mined from Imladris

- Mine real questions from the live Imladris store on the home server
  (read-only snapshot; the repo's local `data/silver.sqlite` is an old
  December archive, not live data).
- Reuse Finrod's existing memory eval (`finrod/.model-eval/eval/round-1/`)
  instead of building a new pipeline; reuse real `author='me'`
  questions and Finrod answers already stored as rows.
- Rewrite variations of real questions (different wording, voice-note
  style, indirect references) for volume without losing realism.
- Privacy: keep the dataset in a private, git-ignored folder, never
  committed. Sending raw memory items to a cloud model to write
  questions ships private data to that provider; scrub identifiers or
  generate locally.
- Free "trap" cases from the schema:
  - rows are never edited, so outdated facts sit next to current ones
    (old job/address/diet next to the new one) — tests whether the
    model gives the latest version or the stale one;
  - `author='me'` vs `author='other'` separates "about my life" from
    "in my reading list" unambiguously.
- Language: English only (the owner writes/talks mostly in English).

## 2. Scoring without leaning on an LLM judge

Do **not** score by embedding distance to a reference answer:
embeddings measure topic similarity, not truth ("allergic to shrimp"
≈ "loves shrimp" in embedding space; right date ≈ wrong date). Use
embeddings only to *generate* questions and for retrieval checks.

Give each generated question a structured answer key instead:

1. **Gold source IDs (exact, no judge).** The question was built from
   specific Imladris rows, so we know which IDs contain the answer.
   Score deterministically whether search returned those items and
   whether the model read them. This separates retrieval failure from
   answering failure (missed memories were mostly ranking/wording
   failures, per Finrod's memory eval: 50 short passages beat 10 whole
   messages, recall 0.37 → 0.66).
2. **Required facts and forbidden claims (deterministic).** Strings,
   numbers, and dates that must appear, plus wrong/stale values that
   must not (old address, superseded numbers). Extends the harness's
   existing `grounded_numbers` check.
3. **Expected behaviour label.** One of `answer_direct`,
   `search_memory`, `search_library`, `web_search`,
   `ask_clarification`, `admit_unknown`, checked against recorded
   tool calls. Report abstention rate and direct-answer accuracy side
   by side so refusing everything cannot game the score.
4. **LLM judge only for narrow yes/no checks, never open scores:**
   "Does this contradict a source excerpt?" / "Does it state a
   specific fact absent from the excerpts?" Calibrate once against
   ~100 human verdicts. For overall chat feel, keep blind pairwise
   A-vs-B judging (`harness/lleval/vibes.py`, position-swapped, plus
   human spot checks) — pairwise preference is far more reliable
   than 1–10 scores.

## 3. Smart tools: Imladris and the Exa wrapper

Design reversal (2026-12-28): "no thinking at Imladris" was too
harsh and not sound. Imladris should encapsulate all its own
complexity (FTS5, ranking, query cleanup). Consumers (Finrod,
coding agents) should see a simple MCP server. The old
`docs/second-brain.md` rule ("no model in the server; the agent
that asks does the reasoning") still suits frontier agents, so the
plain tools stay for them; the smart path is for small models.

### Imladris (`smart-search` branch)

- Smarter `search_items` query handling in the store:
  - strip filler/question words, keep proper nouns, numbers, nouns;
  - stop silently dropping short terms (acronyms like "NY", units like
    "kg") — search them by substring instead of listing them as
    ignored;
  - expand wording server-side (synonyms/related terms) before
    ranking, instead of asking the model to supply synonyms; do not
    merge separate indexes by score (measured worse).
- Relative dates server-side: "last month", "yesterday", "last week"
  become `at` filters using the server clock; the model no longer
  writes ISO dates.
- Wider, answer-ready passages: search returns more context per hit
  so the model is not forced into a search → `get_item` dance that
  small models abandon halfway (searching then hedging instead of
  opening the item).
- New one-input `recall(query, kind?)` tool: one call, answer-ready
  labelled passages (who said it, when, how long ago), for Finrod.
- No LLM inside the server and no answer-writing: retrieval gets
  smarter, composing stays with the model so honesty stays testable.
  No learned component on the write path.

### Exa web wrapper in Finrod (`smart-web-tools` branch)

Today Finrod shows the model: 4 `memory_*` + 4 `library_*` tools,
`clock`, `web_search(query, objective, num_results)`, `web_fetch(urls)`
— eleven tools, several knobs.

- `web_search(query)` only: `objective` filled automatically inside
  the wrapper (from the query), result count fixed inside. Exa's own
  search already reads pages in one shot.
- Trim Exa output before the model sees it: cap each result to key
  highlights with title/date/URL, deduplicate domains/pages, cap
  total size (roughly 6,000–10,000 chars) so a 1.7B model is not
  buried in markdown dumps.
- `web_fetch` becomes single-URL `read_page(url)` for links the user
  pasted; one parameter, no budget list handling for the model.
- Guardrails stay in Finrod code, never delegated to Exa/Imladris:
  canary refusal, and "only open URLs already seen from the user or
  from search" egress rule.
- Finrod memory exposure: prefer the single `recall` tool per
  connection (`memory_recall`, `library_recall`) when the server
  advertises it; fall back to the old `search_items`-family tools
  against an undeployed server so nothing breaks before deployment.

## 4. Harness follow-up (not in these branches)

Suite v5 stubs Imladris search over SQLite fixtures with a frozen
tool-schema snapshot, so smarter Imladris tools would not show up in
scores. Wire v5's memory backend to Imladris's real `Store`/search
code loaded with fixture rows, and add the awkward cases: search
server down, missing detail → ask the user, outdated vs current fact,
ambiguous match between two people/places — plus the structured
answer keys from section 2 for the larger Imladris-derived set.
