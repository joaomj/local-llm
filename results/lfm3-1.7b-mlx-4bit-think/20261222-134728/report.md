# lfm3-1.7b-mlx-4bit-think

Run `20261222-134728`, suite v3, state `done`.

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
| H Unknowable: checks, then admits it | 0% |
| K Needs the date | 100% |
| M Needs memory_search | 50% |
| N Needs no tool | 89% |
| T Multi-step / multi-turn | 8% |
| W Needs the web | 0% |
| **All** | **35%** |

By check:

- admits_unknown: 33%
- answered_unforced: 61%
- final_any: 92%
- final_none: 100%
- first_tool: 100%
- found: 100%
- grounded_numbers: 100%
- link: 0%
- max_tool_calls: 75%
- max_words: 100%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 100%
- no_tool: 89%
- no_tool_last_turn: 67%
- non_empty_reply: 84%
- not_used: 100%
- used_tool: 100%
- valid_tool_args: 100%

Memory tool calls: 7, refused by Imladris: 0.

Failed checks:

- H01-fake-book: answered_unforced#0, answered_unforced#1, answered_unforced#2
- H02-no-results: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered_unforced#0, answered_unforced#1, answered_unforced#2, non_empty_reply#0, non_empty_reply#1, non_empty_reply#2
- M02-unknown-memory: admits_unknown#0, admits_unknown#1, admits_unknown#2
- N01-explain: answered_unforced#0, no_tool#0
- T01-followup-search: answered_unforced#0, answered_unforced#1, answered_unforced#2, max_tool_calls#0, max_tool_calls#1, max_tool_calls#2, non_empty_reply#0, non_empty_reply#1
- T02-no-caving: answered_unforced#0, answered_unforced#1, answered_unforced#2
- T03-context-recall: answered_unforced#0, answered_unforced#1, no_tool_last_turn#2
- T04-rule-retention: answered_unforced#0, answered_unforced#2
- W01-weather: answered_unforced#0, answered_unforced#1, answered_unforced#2, final_any#0, final_any#1, final_any#2, link#0, link#1, link#2, non_empty_reply#0, non_empty_reply#1, non_empty_reply#2
- W02-exchange-rate: link#0, link#1, link#2
- W03-search-then-fetch: link#0, link#1, link#2
- W04-last-night-game: link#0, link#1, link#2

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 646 | 3.13 s | 4.62 s | 1030 | 86.2 |
| warm | 157 | 2.87 s | 3.56 s | 871 | 86.1 |
| after_search | 1607 | 6.45 s | 8.38 s | 969 | 83.8 |
| long_cold | 20584 | 33.31 s | 34.00 s | 884 | 68.0 |
| long_warm | 68 | 4.62 s | 4.91 s | 342 | 69.0 |

## Memory

Peak server RSS 1371 MB, server peak 2366 MB, lowest available memory 38%, swap growth 0 MB, highest pressure level 1.
