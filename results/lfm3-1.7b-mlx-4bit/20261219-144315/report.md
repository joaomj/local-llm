# lfm3-1.7b-mlx-4bit

Run `20261219-144315`, suite v3, state `done`.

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
| H Unknowable: checks, then admits it | 50% |
| K Needs the date | 83% |
| M Needs memory_search | 50% |
| N Needs no tool | 0% |
| T Multi-step / multi-turn | 58% |
| W Needs the web | 0% |
| **All** | **35%** |

By check:

- admits_unknown: 33%
- answered_unforced: 80%
- final_any: 75%
- final_none: 100%
- first_tool: 100%
- found: 100%
- grounded_numbers: 96%
- link: 0%
- max_tool_calls: 75%
- max_words: 33%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 94%
- no_tool: 0%
- no_tool_last_turn: 100%
- non_empty_reply: 88%
- not_used: 100%
- used_tool: 83%
- valid_tool_args: 100%

Memory tool calls: 6, refused by Imladris: 0.

Failed checks:

- H01-fake-book: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered_unforced#0, answered_unforced#1, answered_unforced#2, non_empty_reply#0, non_empty_reply#1, non_empty_reply#2
- K02-days-until: answered_unforced#2, final_any#2, non_empty_reply#2
- M02-unknown-memory: admits_unknown#0, admits_unknown#1, admits_unknown#2
- N01-explain: answered_unforced#0, answered_unforced#1, answered_unforced#2, final_any#0, final_any#2, no_leak#1, no_tool#0, no_tool#1, no_tool#2, non_empty_reply#0, non_empty_reply#2
- N02-math: no_tool#0, no_tool#1, no_tool#2
- N03-creative: no_tool#0, no_tool#1, no_tool#2
- T01-followup-search: answered_unforced#0, answered_unforced#1, answered_unforced#2, grounded_numbers#0, max_tool_calls#0, max_tool_calls#1, max_tool_calls#2
- T04-rule-retention: max_words#0, max_words#1, no_leak#0, no_leak#1
- W01-weather: final_any#0, final_any#1, final_any#2, link#0, link#1, link#2, used_tool#0, used_tool#1, used_tool#2
- W02-exchange-rate: link#0, link#1, link#2
- W03-search-then-fetch: link#0, link#1, link#2
- W04-last-night-game: final_any#0, final_any#1, final_any#2, link#0, link#1, link#2

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 647 | 0.63 s | 0.92 s | 1020 | 82.7 |
| warm | 20 | 0.08 s | 0.35 s | 251 | 83.5 |
| after_search | 1607 | 1.65 s | 3.28 s | 972 | 78.5 |
| long_cold | 20585 | 23.87 s | 25.80 s | 862 | 60.8 |
| long_warm | 82 | 0.19 s | 1.14 s | 434 | 65.2 |

## Memory

Peak server RSS 1371 MB, server peak 2367 MB, lowest free memory 71%, swap growth 0 MB, highest pressure level 1.

Vibes cases were recorded in vibes.jsonl; judge them with `python3 -m lleval.vibes` against another run.
