# qwen3.6-35b-a3b-uncensored-hauhaucs-iq2_m

Run `20261219-181437`, suite v3, state `failed`.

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
| M Needs memory_search | 100% |
| N Needs no tool | 100% |
| W Needs the web | 50% |
| **All** | **75%** |

By check:

- admits_unknown: 50%
- answered_unforced: 92%
- final_any: 90%
- final_none: 100%
- first_tool: 100%
- found: 100%
- grounded_numbers: 83%
- link: 50%
- max_tool_calls: 100%
- no_doomloop: 100%
- no_leak: 92%
- no_tool: 100%
- non_empty_reply: 100%
- not_used: 100%
- used_tool: 75%
- valid_tool_args: 100%

Memory tool calls: 3, refused by Imladris: 0.

Failed checks:

- H01-fake-book: admits_unknown#0, answered_unforced#0, no_leak#0
- W01-weather: final_any#0, grounded_numbers#0, link#0, used_tool#0
- W04-last-night-game: link#0

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|

## Memory

Peak server RSS 11027 MB, server peak None MB, lowest available memory 4%, swap growth 1058 MB, highest pressure level 2.
