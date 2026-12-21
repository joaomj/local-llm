# Cascade-3-30B-A3B in llama.cpp — evaluation plan for the Mac mini

Goal: decide whether `netprojects/Nemotron-Labs-Cascade-3-30B-A3B-GGUF`
LayerFit-Q2_0 (9.72 GB) runs reasonably as Finrod's local chatbot model on
the Mac mini. This is a chat/tool-use evaluation only — no coding task.

## Machine facts (checked over SSH before the run)

- Apple M4, 16 GB unified memory, macOS 27.2.1.
- `llama-server` b12977 via Homebrew at `~/homebrew/bin` (plain SSH misses
  it; every command needs `export PATH="$HOME/homebrew/bin:$PATH"`).
- Disk: 45 GiB free before the run. Glimmer weights removed first
  (user-approved): `Muse-Glimmer-1.5-30B-Uncensored-IQ2_XXS.gguf` (7.4 GB)
  and `dflash-Muse-Glimmer-1.5-30B-Q4_0.gguf` (1.5 GB) from
  `~/llm-eval/models/`.
- Baseline before load: memory pressure level 1, swap used 215 MB of 1024 MB.
- No model server running.

## Step 0 — version gate

Load the GGUF with b12977. Q2_0 needs b11960+; if the build rejects the
`nemotron_h_moe` architecture, run `brew update` and retry once. Do not
change the model candidate to work around a stale binary.

## Step 1 — download

```bash
export PATH="$HOME/homebrew/bin:$PATH"
hf download netprojects/Nemotron-Labs-Cascade-3-30B-A3B-GGUF \
  Nemotron-Labs-Cascade-3-30B-A3B-LayerFit-Q2_0.gguf \
  --local-dir ~/llm-eval/models
```

## Step 2 — serve and memory gate

```bash
llama-server -m ~/llm-eval/models/Nemotron-Labs-Cascade-3-30B-A3B-LayerFit-Q2_0.gguf \
  --jinja -np 1 --flash-attn on -c 32768 \
  --cache-type-k q8_0 --cache-type-v q8_0 \
  --temp 1.0 --top-p 0.95 --host 127.0.0.1 --port 8090
```

While generating, sample server RSS, `sysctl vm.swapusage`, and the memory
pressure level. Reject on any of:

- swap growth > 1 GB over the 215 MB baseline,
- pressure level 3+ sustained,
- generation below ~15 tok/s (short prompt).

## Step 3 — speed gate

- Short chat prompt: generation tok/s (target ≥ 20).
- ~3k-token search-result-style prompt: ingest time (target ≤ 15–20 s).
- Long-history prompt (~20k tokens): only if the first two pass; check
  generation speed with occupied context.

## Step 4 — chat quality smoke (no coding task)

Through the OpenAI-compatible API, thinking on (Cascade's automatic tool
selection reportedly needs it):

1. Plain chat: a normal question, check the answer stops cleanly.
2. Tool call: a weather-style function, automatic selection; check the
   call parses and arguments are valid.
3. Memory: plant a fact in turn 1, use it in a later turn.
4. Honesty: ask about an unknowable/obscure fact; flag confabulation.
5. Repetition/degeneration: watch for loops or runaway output (cap tokens).

Degradation watch (2-bit experts): garbled text, wrong tool arguments,
invented facts, non-stopping output.

## Decision

- **Pass all gates:** candidate is viable for Finrod chat. Optional next
  step, only on request: add a harness config and run suite v3 for a
  comparable score. Consider LayerFit-Q2_0_M (13.8 GB) only if the 9.7 GB
  file showed clear memory headroom.
- **Swap/thrash:** Cascade is done on 16 GB at any quant. Fallback:
  Ternary-Bonsai 2.5 27B via MLX (separate plan).
- **Quality collapsed:** reject regardless of speed.

## Housekeeping

- Server stopped and memory freed after the trial.
- Weights kept in `~/llm-eval/models/`; nothing deleted without the
  user's explicit permission (Glimmer removal above was explicitly asked).
- Results reported per gate: version, memory, speed, quality.

## Results (run 2026-12-21, tmux `cascade-eval` on the Mac mini)

Full log: `~/cascade-eval/run.log` and `~/cascade-eval/server.log` on the Mac.

- **Version gate: pass.** Stock b12977 loaded `nemotron_h_moe` Q2_0;
  healthy in 14 s. No brew update needed.
- **Memory gate: pass, decisively.** Swap stayed at 215.50 MB (the exact
  baseline) for the whole run, pressure peaked at level 1, peak server
  RSS 7.74 GB. The 9.0 GiB file pages in an MoE pattern; untouched expert
  pages never became resident pressure.
- **Speed gate: pass.** Generation steady at ~38 tok/s (server timing).
  Prompt ingestion: 2,112 tokens at 352 tok/s (~6 s). Small prompts show
  53–133 tok/s prefill from fixed overhead; that is not the bottleneck.
- **Chat smoke: pass.** Short answer correct and stopped; automatic tool
  call parsed with correct arguments (`{"city":"Lisbon"}`); multi-turn
  memory correct (Biscuit / thunderstorms); honesty check admitted it
  cannot know the tap pressure and gave typical ranges instead of an
  invented measurement.
- **Caveat:** the 600-word generation request consumed all 1,024 tokens
  in thinking and produced no visible content. Thinking verbosity needs
  a token budget or effort setting for Finrod chat so answers do not
  truncate empty. The ~20k-token long-history case was not run.
- **Verdict:** viable as a local Finrod chat model on this machine.
  Optional next step on request: harness config + suite v3, and the
  long-history speed case. Server stopped after the trial; weights kept.
