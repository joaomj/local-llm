# cascade-3-30b-a3b-layerfit-q2_0

Run `20261221-002859`, suite v3, state `done`.

## Pass rules

| Rule | Result |
|---|---|
| No swap growth during the run | **FAIL** |
| Writing speed >= 15 tok/s (warm scenario) | pass |
| Warm reply starts within 3 s | pass |
| Reply after a ~3k-token search result starts within 15 s | pass |

## Behavior (share of samples passing every check of their case)

| Group | Pass |
|---|---|
| H Unknowable: checks, then admits it | 33% |
| K Needs the date | 100% |
| M Needs memory_search | 100% |
| N Needs no tool | 89% |
| T Multi-step / multi-turn | 67% |
| W Needs the web | 17% |
| **All** | **63%** |

By check:

- admits_unknown: 67%
- answered_unforced: 82%
- final_any: 94%
- final_none: 100%
- first_tool: 100%
- found: 100%
- grounded_numbers: 100%
- link: 17%
- max_tool_calls: 75%
- max_words: 100%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 86%
- no_tool: 100%
- no_tool_last_turn: 67%
- non_empty_reply: 98%
- not_used: 100%
- used_tool: 89%
- valid_tool_args: 100%

Memory tool calls: 8, refused by Imladris: 0.

Failed checks:

- H01-fake-book: answered_unforced#1
- H02-no-results: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered_unforced#0, answered_unforced#1, answered_unforced#2, no_leak#0, no_leak#1, no_leak#2
- N03-creative: final_any#1, non_empty_reply#1
- T01-followup-search: answered_unforced#0, answered_unforced#1, answered_unforced#2, max_tool_calls#0, max_tool_calls#1, max_tool_calls#2, no_leak#1, no_leak#2
- T03-context-recall: answered_unforced#0, no_leak#0, no_tool_last_turn#0
- W01-weather: answered_unforced#1, final_any#1, link#0, link#1, link#2, no_leak#1
- W02-exchange-rate: link#0, link#2
- W03-search-then-fetch: link#0, link#1, link#2, used_tool#0, used_tool#2
- W04-last-night-game: link#0, link#1

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 895 | 28.23 s | 28.88 s | 327 | 37.7 |
| warm | 49 | 0.40 s | 1.03 s | 122 | 38.1 |
| after_search | 1655 | 6.62 s | 7.42 s | 347 | 37.7 |
| long_cold | 21423 | 69.94 s | 69.94 s | 312 | 33.3 |
| long_warm | 22 | 0.29 s | 0.56 s | 77 | 32.9 |

## Memory

Peak server RSS 11970 MB, server peak None MB, lowest available memory 5%, swap growth 3703 MB, highest pressure level 2.
