# Muse Glimmer 1.5 30B Uncensored IQ2_XXS: findings

Date: 19 December 2026. Config:
`harness/configs/muse-glimmer-15-30b-uncensored-iq2_xxs.json` (llama.cpp).
Weights: AtomicChat abliterated Muse-Glimmer-1.5-30B, IQ2_XXS GGUF,
7.96 GB, dense 27.8B parameters, Apache-2.0.

## Verdict

Rejected for the 16 GB Mac mini in this harness. Two independent
blockers, either of which suffices:

1. **Tool format incompatible with llama.cpp.** The model emits tool
   calls in its native Meta format (`to=search_web<|message|>` followed
   by an invoke block). llama.cpp's peg-native parser rejects that
   shape with HTTP 500. Some turns do parse (first_tool 88% in attempt
   2), but many do not; every rejection is recorded as a malformed tool
   call. No llama.cpp flag in build 12977 changes the parser; MLX has
   no build of these weights. A Mac-native chat runtime that speaks
   this format natively (as Magnitude's app presumably does for its
   own repack) is outside this harness.
2. **Too slow undrafted, no faster drafted.** Undrafted generation was
   about 8 tok/s (server log, attempt 1). With the ggml-org DFlash v1
   drafter (1.57 GB, built for the censored base weights) plus q4_1 KV
   and 16K context, attempt 2 was slower overall: 16 case rows in
   37 minutes, one case taking 479 s. Acceptance by a mismatched
   (censored-base) drafter against abliterated target weights is the
   suspected cause; it is not proven, and it was not pursued further.

Memory alone was not the blocker undrafted: attempt 1 peaked at
9.0 GB RSS with zero swap growth and pressure level 1 at 32K context
with f16 KV (about 1.75 GB). Attempt 2, with drafter resident, peaked
at 10.1 GB RSS and swapped 1,062 MB, tripping the global 1,024 MB
watchdog abort at row 16.

## Attempts

- `20261219-201900` (undrafted, 32K, f16 KV): aborted on the first
  tool case. llama.cpp returned HTTP 500 (peg-native parse) and
  `collect.py` treated any HTTP error as fatal. Harness fix after this
  attempt: peg-native 500s are recorded per case as malformed tool
  calls, like mlx-vlm parse errors already were.
- `20261219-205118` (draft-dflash n-max 15, q4_1 KV, 16K context):
  completed 16 of 51 case rows in about 37 minutes, then aborted on
  swap growth 1,062 MB > 1,024 MB. Partial behavior (sample 0 mostly):
  all-checks pass 38%; `found` and `grounded_numbers` 100%,
  `first_tool` 88%, `link` 75%, but `no_tool` group 0% at case level
  (it calls tools on plain questions in its native format, which then
  often fails to parse) and `no_tool_last_turn` 0%.

## Decision

Stop. The batch ends here. The model fits the hardware undrafted but
runs at about 8 tok/s for phone chat, and its tool format does not
survive llama.cpp's parser. Drafting as configured does not rescue
speed and breaks the memory margin. Revisit only if a llama.cpp build
parses this model's tool format, or a matched (abliterated) drafter
appears.

## Harness changes made during this investigation

- `collect.py`: llama.cpp peg-native HTTP 500 recorded per case as a
  malformed tool call instead of aborting the run; `{draft_path}`
  substitution for speculative-drafting `server_args`.
- `mac/queue.sh`: downloads a config's `draft` GGUF beside the main
  weights file.
- Muse config: `draft` section (ggml-org DFlash Q4_0), q4_1 KV cache
  types, ctx_size 16384 by user decision (the suite's 20,585-token
  long-context speed case exceeds it and errors).
