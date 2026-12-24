# Suite v4 — Finrod-shaped tools for the local-model target

Suite v3 stays the neutral gate ("can this model call tools at all?"). Suite v4 answers the
Finrod question v3 cannot: can the target model (LFM3) drive the tools Finrod actually
exposes, over an OpenAI-compatible endpoint on the Mac mini? Suite v2 was the first attempt
at this, against Finrod's old owned SQL tools; v4 replaces it.

## What is pinned here

Copies, frozen at these sources (no drift test against the working trees — Finrod's local
checkout may lag its remote):

- `finrod.md`: Finrod's system prompt, verbatim from `joaomj/finrod` `origin/master`
  (`e8544c9`, `server/prompts/finrod.md`).
- `tools.json`: Finrod's tool surface on that commit:
  - `web_search` / `web_fetch` (`server/research.ts`): search requires `query` **and**
    `objective`; fetch takes `urls`.
  - `clock` (`server/clock.ts`).
  - `memory_sql` / `library_sql`: Finrod's generic MCP passthrough prefixes
    (`memory_`/`library_`) applied to Imladris's `sql` tool. Both carry Imladris's own
    `SQL_DESCRIPTION` verbatim (joaomj/imladris `45bdc9e`, `src/imladris/server.py`); the
    trusted/library scope difference is invisible to the model and shows only in results.
- `imladris.sql` + `memory.json`: carried over from suite v2 (the harness builds the same
  two read-scope SQLite stand-ins and runs the model's SQL under Imladris's read-only rules).
- `note.txt`: the note Finrod adds beside the latest user message. On `e8544c9`,
  `noteFor` names a recall tool only if a `memory_*` tool's name contains "search";
  Imladris's tool is named `sql`, so no memory tool is named and the note carries the
  language rule only. That gap is Finrod's current behavior, recorded here, not fixed here.
- `cases.json`: suite v2's 34 cases and checks, with tool names updated
  (`memory`→`memory_sql`, `library`→`library_sql`). Fixtures are v2's.
- Quarantine follows the same commit's `trustedTool`: `clock` and every `memory_*` result
  survive into later exchanges; other tools' results are replaced by the placeholder.

Finrod's planned Python rewrite (`python-rewrite` branch, plan only, not started) keeps this
surface: generic MCP discovery with the same prefixes (Decision 9), tools owned by Finrod
where they are Finrod's (`web_search`/`web_fetch` egress checks stay in Finrod). So v4
results should carry over; re-pin the copies when the rewrite lands.

## Run

Suite v3 remains the candidate gate. Run v4 for the Finrod target only
(LFM3 configs), after v3:

```bash
./run_one.sh lfm3-1.7b-mlx-4bit --suite v4
./run_one.sh lfm3-1.7b-mlx-4bit-think --suite v4
```

v4 scoring says nothing about prompt variants: the prompt is Finrod's, frozen. A v4 failure
can still mean "bad tool design for a small model" (raw SQL over Imladris's schema) rather
than "bad model" — read the failing groups, not just the total, the way v2 was misread.
