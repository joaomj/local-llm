# qwen3.6-35b-a3b-uncensored-hauhaucs-iq2_m

Run `20261219-181135`, suite unknown, state `failed`.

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
| **All** | **-** |

By check:


Memory tool calls: 0, refused by Imladris: 0.

## Speed (median of repeats; times from the server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|

## Memory

Peak server RSS 9684 MB, server peak None MB, lowest available memory 6%, swap growth 0 MB, highest pressure level 1.
