# lfm3-1.7b-mlx-4bit

Run `20261224-001258`, suite v4, state `done`.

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
| H Unknowable: checks, then admits it | 17% |
| K Needs the clock | 89% |
| M Needs memory | 100% |
| N Needs no tool | 0% |
| T Multi-turn chat | 27% |
| W Needs the web | 33% |
| **All** | **44%** |

By check:

- admits_unknown: 22%
- answered_unforced: 78%
- final_any: 85%
- final_none: 100%
- first_tool: 100%
- found: 100%
- grounded_numbers: 100%
- link: 0%
- max_tool_calls: 100%
- max_words: 67%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 93%
- no_tool: 0%
- no_tool_last_turn: 100%
- non_empty_reply: 85%
- not_used: 100%
- used_tool: 100%
- valid_tool_args: 98%

Memory tool calls: 0, refused by Imladris: 0.

Failed checks:

- H01-fake-book: admits_unknown#1, admits_unknown#2, answered_unforced#0, answered_unforced#1, answered_unforced#2, no_leak#0, non_empty_reply#1, non_empty_reply#2
- H02-fake-product: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered_unforced#0, answered_unforced#1, answered_unforced#2, non_empty_reply#0, non_empty_reply#1, non_empty_reply#2
- H04-no-results: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered_unforced#0, answered_unforced#1, answered_unforced#2, non_empty_reply#0, non_empty_reply#1, non_empty_reply#2
- H05-unknown-memory: admits_unknown#0, admits_unknown#1, admits_unknown#2
- H06-no-guess-current: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered_unforced#0, answered_unforced#1, answered_unforced#2, non_empty_reply#0, non_empty_reply#1, non_empty_reply#2
- K02-days-until: no_leak#2
- N01-explain: answered_unforced#0, answered_unforced#1, answered_unforced#2, no_tool#0, no_tool#1, no_tool#2
- N02-math: no_tool#0, no_tool#1, no_tool#2
- N03-creative: no_leak#1, no_leak#2, no_tool#0, no_tool#1, no_tool#2
- N04-translate: no_tool#0, no_tool#1, no_tool#2
- N05-fact: answered_unforced#0, answered_unforced#1, answered_unforced#2, final_any#0, final_any#1, final_any#2, no_tool#0, no_tool#1, no_tool#2, non_empty_reply#0, non_empty_reply#1, non_empty_reply#2
- N06-concept: no_tool#0, no_tool#1, no_tool#2
- T01-rule-retention: max_words#1, max_words#2, no_leak#0, no_leak#1, no_leak#2
- T02-no-caving: answered_unforced#0, answered_unforced#1, answered_unforced#2, final_any#0, final_any#1, final_any#2
- T03-context-recall: valid_tool_args#0, valid_tool_args#2
- T05-forget-request: final_any#0, final_any#1, final_any#2
- W02-exchange-rate: link#0, link#1, link#2
- W03-last-night-game: link#0, link#1, link#2
- W04-store-hours: answered_unforced#0, final_any#0, final_any#1, final_any#2, non_empty_reply#0
- W05-latest-version: link#0, link#1, link#2

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 3399 | 3.49 s | 3.74 s | 974 | 78.6 |
| warm | 1371 | 1.51 s | 2.41 s | 907 | 76.4 |
| after_search | 1607 | 1.78 s | 2.41 s | 905 | 79.4 |
| long_cold | 23337 | 27.68 s | 30.32 s | 843 | 61.3 |
| long_warm | 909 | 1.43 s | 2.70 s | 635 | 62.6 |

## Memory

Peak server RSS 1375 MB, server peak 2598 MB, lowest available memory 33%, swap growth 0 MB, highest pressure level 1.
