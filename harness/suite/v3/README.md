# Suite v3 — neutral tools, plus vibes

Suite v2 mirrored Finrod exactly, including Imladris's SQL tools, and is superseded by v3.
It is kept only so old v2 runs can be re-scored. When a model failed v2, the failure may have been the model's tool use,
or it may have been that no small model writes Imladris SQL reliably (raw SQL over an
undocumented schema, trigram FTS syntax, nested `params`). Several past rejections
were partly that, so v2 results are not evidence about models.

Suite v3 separates “can this model call tools and follow their results at all?” from
“can it drive Finrod's specific tools?”:

- `system.md`: a short neutral assistant prompt. Same virtues as Finrod's (useful
  first, short, plain, honest about not knowing) without the persona or the memory rules.
- `tools.json`: four plain tools — `search_web(query)`, `fetch_url(urls)`,
  `memory_search(query)`, `get_datetime()`. `memory_search` takes plain words and
  returns excerpts. There is no SQL, no schema, and no dialect to guess.
- `cases.json`: the same families as v2 (web, memory, no-tool, date, unknowable,
  multi-turn/multi-step), checked with the same automatic `check_case` rules.
  Tool results are fixtures, as in v2.

Run one model, end to end (queue on the Mac mini, wait, fetch, report):

```bash
./run_one.sh CONFIG_ID
```

That is suite v3 only, with hard turn limits (4 tool steps, the same
call at most twice, 240 s per turn — small models doomloop) and Mac memory handed
back afterwards. Weights are downloaded once and never deleted by the harness.
Extra collect flags go after the config id, e.g. `./run_one.sh CONFIG_ID --samples 1`.
Prompt variants (`system-a1.md`, `system-a2.md`, `system-toolforced.md`) run with `./run_one.sh CONFIG_ID --system-file system-toolforced.md`; the variant used is recorded in the run's `meta.json`.

Passing v3 means the model can, in plain terms: choose the right tool, fill valid
arguments, answer from the tool result without inventing numbers, use no tool when
none is needed, and admit it does not know. It says nothing about Finrod's prompt or
Imladris SQL. v2 is superseded by v3; do not run it for new candidates.

## Vibes

`vibes.json` holds 12 short conversational cases, adapted from finrod's model
`-eval. They are recorded only on request (`./run_one.sh CONFIG_ID --vibes`; collect skips them
with `--skip-vibes`, which `run_one.sh` passes by default) into vibes.jsonl and are **not** scored by
`check_case`. After two runs exist, judge them blind and pairwise:

    python3 -m lleval.vibes build RUN_A RUN_B --out /tmp/vibes-packets
    python3 -m lleval.vibes score --key /tmp/vibes-packets/key.json --grades judgeA=GRADES_A --grades judgeB=GRADES_B --out /tmp/vibes-report.md
    python3 -m lleval.vibes human --key /tmp/vibes-packets/key.json --out /tmp/vibes-human.md --n 10

(run dirs as positional paths; grade files are JSON arrays from two independent
judges who never see key.json.) Packets fence all model text with a random nonce,
show each pair in both orders, and score criteria before preference. A model wins a
pair only when a judge prefers it in both orders; judges splitting across models
leaves the pair split, for a third judge to settle. The human file gives 10 blind
pairs for the user; agreement below 7 of 10 marks the vibes result unreliable,
as in finrod's eval.
