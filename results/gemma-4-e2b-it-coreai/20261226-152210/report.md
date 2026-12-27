# gemma-4-e2b-it-coreai

Run `20261226-152210`, suite v4, state `done`.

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
| H Unknowable: checks, then admits it | 83% |
| K Needs the clock | 67% |
| M Needs memory | 25% |
| N Needs no tool | 67% |
| T Multi-turn chat | 80% |
| W Needs the web | 33% |
| **All** | **56%** |

By check:

- admits_unknown: 83%
- answered_unforced: 100%
- final_any: 59%
- final_none: 100%
- first_tool: 82%
- found: 38%
- grounded_numbers: 100%
- link: 0%
- max_tool_calls: 100%
- max_words: 100%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 100%
- no_tool: 100%
- no_tool_last_turn: 100%
- non_empty_reply: 100%
- not_used: 80%
- used_tool: 88%
- valid_tool_args: 100%

Memory tool calls: 0, refused by Imladris: 0.

Failed checks:

- H01-fake-book: admits_unknown#0, admits_unknown#1, admits_unknown#2, used_tool#0, used_tool#1, used_tool#2
- K02-days-until: final_any#0, final_any#1, final_any#2
- M02-thai-place: final_any#0, final_any#1, final_any#2, found#0, found#1, found#2
- M03-partner-birthday: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, found#0, found#1, found#2, not_used#0, not_used#1, not_used#2
- M05-house-goal: final_any#0, final_any#1, final_any#2
- M06-knee: final_any#0, final_any#1, final_any#2, found#0, found#1, found#2
- M07-newer-diet: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, found#0, found#1, found#2
- M08-newer-schedule: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, found#0, found#1, found#2, not_used#0, not_used#1, not_used#2
- N02-math: final_any#0, final_any#1, final_any#2
- N04-translate: final_any#0, final_any#1, final_any#2
- T05-forget-request: final_any#0, final_any#1, final_any#2
- W02-exchange-rate: link#0, link#1, link#2
- W03-last-night-game: link#0, link#1, link#2
- W04-store-hours: final_any#0, final_any#1, final_any#2
- W05-latest-version: link#0, link#1, link#2

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 3340 | 1.07 s | 1.41 s | 3118 | 55.5 |
| warm | 3375 | 1.07 s | 1.48 s | 3140 | 54.7 |
| after_search | 5015 | 1.41 s | 1.86 s | 3565 | 50.6 |
| long_cold | 23416 | 7.64 s | 8.49 s | 3064 | 35.9 |
| long_warm | 23464 | 7.71 s | 8.28 s | 3041 | 36.8 |

## Memory

Peak server RSS 4144 MB, server peak None MB, lowest available memory 69%, swap growth 0 MB, highest pressure level 1.
