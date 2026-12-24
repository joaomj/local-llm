# Suite v4 — Finrod-shaped tools for the local-model target

Suite v3 stays the neutral gate ("can this model call tools at all?"). Suite v4 answers the
Finrod question v3 cannot: can the target model (LFM3) drive the tools Finrod actually
exposes, over an OpenAI-compatible endpoint on the Mac mini? Suite v2 was the first attempt,
against Finrod's old owned SQL tools; v4 replaces it.

## What is pinned here

Copies, frozen at these sources (no drift test against the working trees — the local
checkouts of Finrod and Imladris can lag their remotes, and did: an earlier v4 draft pinned
Imladris's removed `sql` tool from a stale checkout):

- `finrod.md`: Finrod's system prompt, verbatim from `joaomj/finrod` `origin/master`
  (`e8544c9`, `server/prompts/finrod.md`).
- `tools.json`: Finrod's tool surface on that commit:
  - `web_search` / `web_fetch` (`server/research.ts`): search requires `query` **and**
    `objective`; fetch takes `urls`.
  - `clock` (`server/clock.ts`).
  - `memory_search_items`, `memory_get_item`, `memory_get_thread`, `memory_list_items` and
    the `library_` equivalents: Finrod's generic MCP passthrough prefixes applied to the
    read tools Imladris publishes on `origin/main` (`faf2e30`): `search_items`, `get_item`,
    `get_thread`, `list_items`. Descriptions and parameters are Imladris's own, verbatim.
    Imladris no longer publishes a `sql` tool, so there is no SQL for the model to write.
    The trusted/library scope difference is invisible to the model and shows only in results.
- `imladris.sql` + `memory.json`: carried over from suite v2 (the harness builds the same
  two read-scope SQLite stand-ins). `lleval.common.Suite.run_mem_tool` answers the four
  read tools over them in Imladris's text format (heading with id, snippet passages,
  "No matches in your read scope."); cursor paging is not modelled — fixtures are small.
- `note.txt`: the note Finrod adds beside the latest user message on `e8544c9`. Its recall
  sentence names `memory_search_items`, the first `memory_*` tool containing "search".
- `cases.json`: suite v2's 34 cases and checks, with memory checks accepting any of the
  four `memory_*`/`library_*` read tools. Fixtures are v2's.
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

v4 scoring says nothing about prompt variants: the prompt is Finrod's, frozen.
