# cascade-3-30b-a3b-layerfit-q2_0

Run `20261221-001541`, suite v3, state `failed`.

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
| H Unknowable: checks, then admits it | 25% |
| K Needs the date | 100% |
| M Needs memory_search | 100% |
| N Needs no tool | 83% |
| T Multi-step / multi-turn | 40% |
| W Needs the web | 12% |
| **All** | **55%** |

By check:

- admits_unknown: 67%
- answered_unforced: 77%
- final_any: 91%
- final_none: 100%
- first_tool: 100%
- found: 100%
- grounded_numbers: 100%
- link: 12%
- max_tool_calls: 75%
- max_words: 100%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 84%
- no_tool: 100%
- no_tool_last_turn: 0%
- non_empty_reply: 97%
- not_used: 100%
- used_tool: 92%
- valid_tool_args: 100%

Memory tool calls: 6, refused by Imladris: 0.

Failed checks:

- H01-fake-book: answered_unforced#1
- H02-no-results: admits_unknown#0, admits_unknown#1, answered_unforced#0, answered_unforced#1, no_leak#0, no_leak#1
- N03-creative: final_any#1, non_empty_reply#1
- T01-followup-search: answered_unforced#0, answered_unforced#1, max_tool_calls#0, max_tool_calls#1, no_leak#1
- T03-context-recall: answered_unforced#0, no_leak#0, no_tool_last_turn#0
- W01-weather: answered_unforced#1, final_any#1, link#0, link#1, no_leak#1
- W02-exchange-rate: link#0
- W03-search-then-fetch: link#0, link#1, used_tool#0
- W04-last-night-game: link#0, link#1

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|

## Memory

Peak server RSS 10865 MB, server peak None MB, lowest available memory 5%, swap growth 1070 MB, highest pressure level 2.
