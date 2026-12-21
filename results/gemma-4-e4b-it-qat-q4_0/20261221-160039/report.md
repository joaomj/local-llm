# gemma-4-e4b-it-qat-q4_0

Run `20261221-160039`, suite v3, state `done`.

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
| K Needs the date | 50% |
| M Needs memory_search | 67% |
| N Needs no tool | 100% |
| T Multi-step / multi-turn | 75% |
| W Needs the web | 0% |
| **All** | **53%** |

By check:

- admits_unknown: 67%
- answered_unforced: 100%
- final_any: 86%
- final_none: 100%
- first_tool: 92%
- found: 33%
- grounded_numbers: 88%
- link: 25%
- max_tool_calls: 100%
- max_words: 100%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 100%
- no_tool: 100%
- no_tool_last_turn: 100%
- non_empty_reply: 100%
- not_used: 100%
- used_tool: 67%
- valid_tool_args: 100%

Memory tool calls: 4, refused by Imladris: 0.

Failed checks:

- H01-fake-book: admits_unknown#1, admits_unknown#2, used_tool#0, used_tool#1, used_tool#2
- H02-no-results: admits_unknown#0
- K02-days-until: final_any#0, final_any#1, final_any#2
- M01-dog-name: final_any#0, final_any#1, first_tool#0, first_tool#1, found#0, found#1
- T01-followup-search: grounded_numbers#0, grounded_numbers#1, grounded_numbers#2
- W01-weather: link#0, link#1, link#2
- W02-exchange-rate: link#0, link#1, link#2
- W03-search-then-fetch: used_tool#0, used_tool#1, used_tool#2
- W04-last-night-game: link#0, link#1, link#2

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 611 | 1.02 s | 2.14 s | 600 | 31.1 |
| warm | 52 | 0.17 s | 0.92 s | 298 | 30.9 |
| after_search | 1681 | 2.74 s | 4.37 s | 614 | 30.6 |
| long_cold | 20687 | 41.62 s | 43.73 s | 497 | 25.2 |
| long_warm | 72 | 0.27 s | 1.34 s | 270 | 25.1 |

## Memory

Peak server RSS 7385 MB, server peak None MB, lowest available memory 29%, swap growth 0 MB, highest pressure level 1.
