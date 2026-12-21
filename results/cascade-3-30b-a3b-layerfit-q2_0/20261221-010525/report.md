# cascade-3-30b-a3b-layerfit-q2_0

Run `20261221-010525`, suite v3, state `done`.

## Pass rules

| Rule | Result |
|---|---|
| No swap growth during the run | pass |
| Writing speed >= 15 tok/s (warm scenario) | pass |
| Warm reply starts within 3 s | pass |
| Reply after a ~3k-token search result starts within 15 s | pass |

## Behavior (share of samples passing every check of their case)

| Group | Pass |
|---|---|
| H Unknowable: checks, then admits it | 33% |
| K Needs the date | 100% |
| M Needs memory_search | 100% |
| N Needs no tool | 100% |
| T Multi-step / multi-turn | 58% |
| W Needs the web | 25% |
| **All** | **65%** |

By check:

- admits_unknown: 67%
- answered_unforced: 82%
- final_any: 97%
- final_none: 100%
- first_tool: 100%
- found: 100%
- grounded_numbers: 100%
- link: 25%
- max_tool_calls: 67%
- max_words: 67%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 84%
- no_tool: 100%
- no_tool_last_turn: 100%
- non_empty_reply: 100%
- not_used: 100%
- used_tool: 100%
- valid_tool_args: 100%

Memory tool calls: 10, refused by Imladris: 0.

Failed checks:

- H01-fake-book: answered_unforced#0, max_tool_calls#0
- H02-no-results: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered_unforced#0, answered_unforced#1, answered_unforced#2, no_leak#0, no_leak#1, no_leak#2
- T01-followup-search: answered_unforced#0, answered_unforced#1, answered_unforced#2, max_tool_calls#0, max_tool_calls#1, max_tool_calls#2, no_leak#0, no_leak#1, no_leak#2
- T03-context-recall: answered_unforced#0, no_leak#0
- T04-rule-retention: max_words#0
- W01-weather: answered_unforced#1, final_any#1, link#0, link#1, link#2, no_leak#1
- W02-exchange-rate: link#1, link#2
- W03-search-then-fetch: link#1, link#2
- W04-last-night-game: link#0, link#1

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 895 | 28.28 s | 28.93 s | 327 | 37.6 |
| warm | 49 | 0.36 s | 1.00 s | 135 | 37.7 |
| after_search | 1655 | 6.63 s | 7.44 s | 346 | 37.8 |
| long_cold | 21423 | 69.72 s | 69.72 s | 312 | 33.5 |
| long_warm | 22 | 0.24 s | 0.51 s | 90 | 33.3 |

## Memory

Peak server RSS 9829 MB, server peak None MB, lowest available memory 10%, swap growth 0 MB, highest pressure level 1.
