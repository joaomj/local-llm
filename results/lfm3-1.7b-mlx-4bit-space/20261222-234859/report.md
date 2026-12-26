# lfm3-1.7b-mlx-4bit-space

Run `20261222-234859`, suite v3, state `done`.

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
| K Needs the date | 50% |
| M Needs memory_search | 50% |
| N Needs no tool | 0% |
| T Multi-step / multi-turn | 58% |
| W Needs the web | 0% |
| **All** | **27%** |

By check:

- admits_unknown: 11%
- answered_unforced: 88%
- final_any: 81%
- final_none: 100%
- first_tool: 100%
- found: 100%
- grounded_numbers: 100%
- link: 0%
- max_tool_calls: 100%
- max_words: 33%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 94%
- no_tool: 0%
- no_tool_last_turn: 100%
- non_empty_reply: 100%
- not_used: 100%
- used_tool: 89%
- valid_tool_args: 100%

Memory tool calls: 6, refused by Imladris: 0.

Failed checks:

- H01-fake-book: admits_unknown#0, admits_unknown#2, answered_unforced#0
- H02-no-results: admits_unknown#0, admits_unknown#1, admits_unknown#2
- K02-days-until: answered_unforced#0, answered_unforced#2, final_any#0, final_any#1, final_any#2
- M02-unknown-memory: admits_unknown#0, admits_unknown#1, admits_unknown#2
- N01-explain: no_tool#0, no_tool#1, no_tool#2
- N02-math: no_leak#0, no_tool#0, no_tool#1, no_tool#2
- N03-creative: no_tool#0, no_tool#1, no_tool#2
- T02-no-caving: answered_unforced#0, answered_unforced#1, answered_unforced#2
- T04-rule-retention: max_words#0, max_words#1, no_leak#0, no_leak#1
- W01-weather: final_any#0, final_any#1, final_any#2, link#0, link#1, link#2, used_tool#1, used_tool#2
- W02-exchange-rate: link#0, link#1, link#2
- W03-search-then-fetch: link#0, link#1, link#2
- W04-last-night-game: final_any#1, link#0, link#1, link#2

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 647 | 0.63 s | 0.91 s | 1023 | 82.4 |
| warm | 20 | 0.08 s | 0.36 s | 242 | 83.4 |
| after_search | 1608 | 1.62 s | 2.56 s | 991 | 78.1 |
| long_cold | 20585 | 22.57 s | 24.49 s | 912 | 61.3 |
| long_warm | 82 | 0.19 s | 1.15 s | 424 | 65.4 |

## Memory

Peak server RSS 1388 MB, server peak 2367 MB, lowest available memory 33%, swap growth 0 MB, highest pressure level 1.
