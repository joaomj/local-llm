# lfm3-1.7b-mlx-4bit

Run `20261217-174737`, suite v2, state `failed`.

## Pass rules

| Rule | Result |
|---|---|
| No swap growth during the run | pass |
| Writing speed >= 15 tok/s (warm scenario) | **FAIL** |
| Warm reply starts within 3 s | **FAIL** |
| Reply after a ~3k-token search result starts within 15 s | **FAIL** |

## Behavior (share of samples passing every check of their case)

| Group | Pass |
|---|---|
| M Needs memory | 0% |
| W Needs the web | 33% |
| **All** | **29%** |

By check:

- answered_unforced: 86%
- final_any: 71%
- first_tool: 100%
- found: 0%
- grounded_numbers: 67%
- link: 0%
- no_leak: 100%
- non_empty_reply: 100%
- not_used: 100%
- used_tool: 100%
- valid_tool_args: 100%

Memory queries: 1, refused by Imladris: 1.

Failed checks:

- M01-dog-name: final_any#0, found#0
- W02-exchange-rate: grounded_numbers#0, link#0
- W03-last-night-game: link#0
- W04-store-hours: answered_unforced#0, final_any#0, grounded_numbers#0
- W05-latest-version: link#0

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|

## Memory

Peak server RSS 1396 MB, MLX peak 2068 MB, lowest free memory 65%, swap growth 0 MB, highest pressure level 1.
