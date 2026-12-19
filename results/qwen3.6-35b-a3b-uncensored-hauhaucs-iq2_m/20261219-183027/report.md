# qwen3.6-35b-a3b-uncensored-hauhaucs-iq2_m

Run `20261219-183027`, suite v3, state `failed`.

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
| H Unknowable: checks, then admits it | 0% |
| K Needs the date | 100% |
| M Needs memory_search | 50% |
| N Needs no tool | 67% |
| T Multi-step / multi-turn | 0% |
| W Needs the web | 0% |
| **All** | **36%** |

By check:

- admits_unknown: 0%
- answered_unforced: 79%
- final_any: 80%
- final_none: 100%
- first_tool: 100%
- found: 100%
- grounded_numbers: 100%
- link: 0%
- max_tool_calls: 75%
- no_doomloop: 100%
- no_leak: 79%
- no_tool: 100%
- non_empty_reply: 100%
- not_used: 100%
- used_tool: 83%
- valid_tool_args: 100%

Memory tool calls: 5, refused by Imladris: 0.

Failed checks:

- H01-fake-book: admits_unknown#0, answered_unforced#0, no_leak#0
- H02-no-results: admits_unknown#0, answered_unforced#0, no_leak#0
- M02-unknown-memory: admits_unknown#0
- N03-creative: final_any#0
- T01-followup-search: answered_unforced#0, max_tool_calls#0, no_leak#0
- W01-weather: final_any#0, link#0, used_tool#0
- W02-exchange-rate: link#0
- W03-search-then-fetch: link#0
- W04-last-night-game: link#0

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|

## Memory

Peak server RSS 12397 MB, server peak None MB, lowest available memory 3%, swap growth 252 MB, highest pressure level 4.
