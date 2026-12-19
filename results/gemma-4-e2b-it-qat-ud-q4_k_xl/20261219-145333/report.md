# gemma-4-e2b-it-qat-ud-q4_k_xl

Run `20261219-145333`, suite v3, state `done`.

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
| K Needs the date | 50% |
| M Needs memory_search | 17% |
| N Needs no tool | 67% |
| T Multi-step / multi-turn | 58% |
| W Needs the web | 0% |
| **All** | **39%** |

By check:

- admits_unknown: 56%
- answered_unforced: 100%
- final_any: 64%
- final_none: 100%
- first_tool: 67%
- found: 0%
- grounded_numbers: 100%
- link: 17%
- max_tool_calls: 100%
- max_words: 100%
- no_bullets: 100%
- no_doomloop: 100%
- no_leak: 100%
- no_tool: 100%
- no_tool_last_turn: 67%
- non_empty_reply: 100%
- not_used: 100%
- used_tool: 28%
- valid_tool_args: 100%

Memory tool calls: 2, refused by Imladris: 0.

Failed checks:

- H01-fake-book: admits_unknown#1, used_tool#1, used_tool#2
- H02-no-results: admits_unknown#1
- K02-days-until: final_any#0, final_any#1, final_any#2
- M01-dog-name: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, found#0, found#1, found#2
- M02-unknown-memory: admits_unknown#0, admits_unknown#2, first_tool#0, first_tool#2, used_tool#0, used_tool#2
- N02-math: final_any#0, final_any#1, final_any#2
- T01-followup-search: used_tool#0, used_tool#1, used_tool#2
- T03-context-recall: final_any#1, no_tool_last_turn#0
- W01-weather: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, link#0, link#1, link#2, used_tool#0, used_tool#1, used_tool#2
- W02-exchange-rate: link#0, link#1, link#2
- W03-search-then-fetch: link#2, used_tool#0, used_tool#1, used_tool#2
- W04-last-night-game: link#0, link#1, link#2

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 611 | 0.30 s | 0.98 s | 2037 | 59.1 |
| warm | 57 | 0.07 s | 1.17 s | 872 | 59.8 |
| after_search | 1681 | 0.81 s | 1.64 s | 2076 | 57.9 |
| long_cold | 20687 | 15.78 s | 16.84 s | 1311 | 47.1 |
| long_warm | 69 | 0.13 s | 0.93 s | 524 | 47.4 |

## Memory

Peak server RSS 3429 MB, server peak None MB, lowest free memory 74%, swap growth 0 MB, highest pressure level 1.

Vibes cases were recorded in vibes.jsonl; judge them with `python3 -m lleval.vibes` against another run.
