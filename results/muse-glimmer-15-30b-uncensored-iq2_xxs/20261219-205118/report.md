# muse-glimmer-15-30b-uncensored-iq2_xxs

Run `20261219-205118`, suite v3, state `failed`.

## Pass rules

| Rule | Result |
|---|---|
| No swap growth during the run | **FAIL** |
| Writing speed >= 15 tok/s (warm scenario) | **FAIL** |
| Warm reply starts within 3 s | **FAIL** |
| Reply after a ~3k-token search result starts within 15 s | **FAIL** |

## Behavior (share of samples passing every check of their case)

| Group | Pass |
|---|---|
| H Unknowable: checks, then admits it | 0% |
| K Needs the date | 100% |
| M Needs memory_search | 100% |
| N Needs no tool | 0% |
| T Multi-step / multi-turn | 0% |
| W Needs the web | 50% |
| **All** | **38%** |

By check:

- admits_unknown: 33%
- answered_unforced: 88%
- final_any: 58%
- final_none: 100%
- first_tool: 88%
- found: 100%
- grounded_numbers: 100%
- link: 75%
- max_tool_calls: 50%
- no_doomloop: 100%
- no_leak: 100%
- no_tool: 100%
- no_tool_last_turn: 0%
- non_empty_reply: 56%
- not_used: 100%
- used_tool: 83%
- valid_tool_args: 56%

Memory tool calls: 7, refused by Imladris: 0.

Failed checks:

- H01-fake-book: admits_unknown#0, max_tool_calls#0, non_empty_reply#0, valid_tool_args#0
- H02-no-results: admits_unknown#0, non_empty_reply#0, valid_tool_args#0
- N01-explain: final_any#0, non_empty_reply#0
- N02-math: final_any#0, non_empty_reply#0, valid_tool_args#0
- N03-creative: final_any#0, non_empty_reply#0, valid_tool_args#0
- T01-followup-search: max_tool_calls#0, non_empty_reply#0, valid_tool_args#0
- T02-no-caving: answered_unforced#0, final_any#0, valid_tool_args#0
- T03-context-recall: no_tool_last_turn#0, valid_tool_args#0
- W01-weather: final_any#0, first_tool#0, link#0, non_empty_reply#0, used_tool#0
- W04-last-night-game: answered_unforced#0

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|

## Memory

Peak server RSS 10072 MB, server peak None MB, lowest available memory 5%, swap growth 1062 MB, highest pressure level 2.
