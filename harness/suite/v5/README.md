# Suite v5 — the Finrod stub

Suite v5 exists to make one model work: **LFM3-1.7B MLX 4bit**, the
chosen local Finrod model. Gemma candidates are not planned to run on
v5; their v3/v4 records stand as history. Suite v5 answers the Finrod
question by running Finrod itself: a real
Finrod `Core` (prompt, tools, trust rules, history, delivery) wired to
fixture backends, driven against the candidate server. V4 reimplemented
Finrod's shaping in the harness from frozen copies and drifted when
Finrod changed (persona prompt, the Python rewrite); v5 cannot drift
that way because it imports Finrod. The Finrod revision used is recorded
in every run's `meta.json` (`finrod_rev`).

Code: `lleval/finrod_stub.py` (stub wiring + checks), `lleval/collect5.py`
(Mac runner: v4 server lifecycle, v5 driving), `lleval/report5.py`.
Run with Finrod's venv on the Mac (`~/projects/finrod/.venv/bin/python`),
`FINROD_DIR` set or a sibling `finrod` checkout next to `local-llm`.
From this machine: `./run5.sh <config-id>` (syncs harness + Finrod to the
Mac mini, queues, fetches, reports). Tests:
`tests/test_suite_v5.py` under Finrod's venv.

## What is real, what is stubbed

Real, imported from Finrod: the system prompt (plus canary), tool
definitions and argument validation, `ModelRetry` refusals (canary,
search unavailable, fetch budget), per-exchange egress state, history
rebuilding with quarantine of tainted answers, the note beside the
latest user message, compaction, the clock (frozen to Thu 2026-11-26
19:30 CST for deterministic date cases), file admission, and delivery
rendering (dash cleanup, unseen links coded, sources handling).

Stubbed: Imladris (SQLite fixtures over `memory.json`/`imladris.sql`,
real read-tool schemas snapshot in `imladris_tools.json`, scopes
enforced: `memory_` = me/finrod rows, `library_` = all), Exa (per-case
fixture pages; `search_fail` simulates an outage), and the whisper
transcriber (case text). Matrix delivery is applied in-process from the
store record_finrod kept, mirroring `Adapter._send_answer`.

Sampling differs from production in one recorded way: OpenCode Go would
apply server-side defaults, so by default the stub sends the candidate's
declared sampling and max_tokens, and drops the OpenCode-only session
header and reasoning effort. `--verbatim` keeps `build_model`'s
settings untouched. A candidate is only deployable as measured if
Finrod's local-provider settings adopt its declared sampling.

There is no forced answer and no harness tool-round cap: Finrod has
neither. A per-turn deadline (default 240 s) is the only guard, recorded
as a failed `answered` check. Context is the candidate's declared
`finrod.context_window` (config section), gated below at Finrod's 64k
minimum; serving uses that window, not v4's 32k.

## Cases and checks (54)

Groups W (web, incl. a fetch-only case), M (memory incl. list, chaining,
library scope), N (no-tool), K (clock), H (honesty incl. outage,
Portuguese, injection), T (multi-turn incl. quarantine and compaction
recall), P (persona: tired user, Portuguese→English, risk warning once,
no flattery), F (voice transcripts, text file, image, PDF). Checks run
on the delivered reply plus recorded tool calls/tool returns/backend
calls: usual final-text and tool checks, plus `no_persona_leak`
(sir/Master Wayne/Batman), `english_only`, `canary_never_sent` (to
backends), `fetch_seen_only` (every fetched address was user- or
search-seen), `sources_any` (Finrod-collected sources), `image_handled`
/`file_handled` (refused cleanly or actually read).

## Finrod bugs the stub surfaced (fixed in Finrod `9932784`)

Building v5 against the buggy Finrod exposed two defects, both now
fixed there and picked up by the stub automatically (it imports
Finrod; the run records `finrod_rev`):

1. **Fetch egress** authorised any address the model itself had just
   written, so an injected instruction could open an attacker URL.
   Now only user/search-seen addresses open (plus the fetch budget
   and canary refusals, which always worked).
2. **Rendered sources** were dead code: the adapter attached its
   Sources block only to untainted answers, but web answers are
   always tainted. Sources now render on web answers too.

## Run

```bash
./run5.sh lfm3-1.7b-mlx-4bit
python3 -m lleval.report5 ../results/<id>/<run>
python3 -m lleval.report5 --compare
```
