# Requirements for local model candidates

A model is a candidate for Finrod's local chat model only if it meets every rule below on the Mac mini.

Target machine: Apple M4, 16 GB unified memory, one request at a time, served by mlx-vlm `0.8.4` (MLX configs) or llama-server (GGUF configs) — see `runtime.json`. The size limits below come from earlier llama.cpp `b12785` runs.

## Size limits

| Rule | Limit | Why |
|---|---|---|
| Model weights | 6.5 GB or less | Larger files push the Mac into swap. |
| Weights read per token | 4.5 GB or less | Writing speed stays at 15 tok/s or more, also with a long history. |
| Active parameters per token | 5B or less | Reading a 3k-token search result takes 15 s or less. |

### Model file: 6.5 GB or less

Measured peaks, from `status.json` in each run directory:

| Model | File | Peak llama-server memory | Lowest free memory | Swap |
|---|---|---|---|---|
| Nemotron 3.5 Bolt E4B Q4_K_M | 6.18 GB | 7.1 GB | 58% | none |
| Gemma 4 12B QAT Q4_0 | 6.98 GB | 8.8 GB | 15% | 1.2 GB, run stopped by the watchdog |

The limit sits between these two results. A file near 6.5 GB can still fail. The watchdog in `mac/watchdog.sh` stops the run if that happens.

### Weights read per token: 4.5 GB or less

To write one token, the model reads every weight that the token uses. Memory bandwidth sets the upper limit on writing speed:

```
write tok/s ≈ effective bandwidth / weights read per token
```

Gemma 4 12B wrote 12.4 tok/s with a 6.98 GB file. The effective bandwidth is therefore about 87 GB/s. The M4 specification gives 120 GB/s.

At 4.5 GB, the expected speed is 87 / 4.5 ≈ 19 tok/s in a short chat. A 21k-token history cost Nemotron 17% of its speed (27.2 to 22.5 tok/s). With that history, the expected speed is about 16 tok/s, which still meets the 15 tok/s pass rule.

To find the weights read per token:

- Dense model: the file size.
- Mixture-of-experts (MoE) model: about the file size × active parameters / total parameters. The shared layers make the real value a little higher.
- Gemma E-series and Nemotron Bolt (per-layer embeddings): less than the file size. Nemotron wrote 27 tok/s from a 6.18 GB file, so it reads about 3.2 GB per token.

### Active parameters: 5B or less

Prompt reading is limited by compute, not bandwidth, so it scales with active parameters:

| Model | Active parameters | Prompt reading |
|---|---|---|
| Nemotron 3.5 Bolt E4B | about 4B | 550 tok/s |
| Gemma 4 12B | 12B | 128 tok/s |

At 128 tok/s, a 3k-token search result takes 24 s before the reply starts. That breaks the 15 s pass rule. The 5B limit is an estimate between the two measurements, and new runs can move it.

## Evaluation order

Each step is cheaper than the next. A candidate goes to the next step only if it passes the current one.

1. Check the size limits above. No download is needed.
2. Neutral suite v3 on the Mac mini, one model at a time (`./run_one.sh <config-id>`). Vibes recording is separate (`./run_one.sh <config-id> --vibes`) because it costs generation time and tokens; judging is a third step (`lleval.vibes`). This suite is the whole gate for now: conversation quality, latency, hallucination checks, memory footprint, and basic tool calling (web search, emulated memory search, date) — not Finrod's Imladris SQL tools. Many past v2 failures traced to that tool design, so v2 is not evidence about these models yet; it can return later as an integration test for a winner.
3. Read the scores in `report.md` (`python3 -m lleval.report <run-dir>`; `--compare` writes one table per suite), then the blind vibes pairs (`python3 -m lleval.vibes`). Chat quality in real use is still judged by the user.

Each run is self-contained and hardened: it takes the model as its one parameter, resumes instead of repeating finished cases, records a failed case and continues, caps every turn at 4 tool steps / 240 s with same-call doomloop detection (small models loop), and hands the Mac's memory back afterwards (`mac/cleanup.sh`; `memory_after` in status.json). **No model weights are deleted without the user's explicit permission** — downloads are kept and reused.

## Other rules

- Released in the last 6 months, with newer releases preferred.
- A backend the harness can serve: MLX weights that mlx-vlm loads (the vendor's own MLX repository first), or a GGUF file for llama-server (`--jinja`). The config names one; both run the same suites. A backend that cannot parse the model's tool calls fails the checks with the evidence recorded, it does not abort the run.
- Chat and tool calls work through the serving stack: mlx-vlm must report a tool parser for the model's chat template; for llama.cpp the same template must parse under `--jinja`.

## Candidates checked against the size limits

| Model | File | Active parameters | Result |
|---|---|---|---|
| Gemma 4 12B QAT Q4_0 | 6.98 GB | 12B | Fails all three limits. Dropped. |
| Nemotron 3.5 Bolt E4B Q4_K_M | 6.18 GB | about 4B | Passes. Failed on quality. |
| LFM2.5-8B-A1B (unsloth, 2.75 to 5.35 GB) | below 6.5 GB | about 1.5B | Passes. Next to test. |
| LFM2.5-24B-A2B UD-IQ2_XXS (unsloth) | 7.47 GB | about 2.3B | Fails the file limit. Its smallest file is 7.47 GB. |
| LFM2.5-1.2B-Instruct QAD Q4_0 (LiquidAI GGUF) | 0.70 GB | 1.2B (dense) | Passes. Lightest usable LFM chat model; in the pool to test on suite v3. |
| LFM3-1.7B MLX 4bit (LiquidAI MLX) | 0.97 GB | 1.73B (dense) | Passes. Latest lightweight LFM generation, built for tool calling; suite v3 done: 31–35% all-checks; see “Three promising candidates” below. Its earlier v2 rejection is discounted: failures there were largely Imladris SQL. |
| Gemma 4 E2B QAT UD-Q4_K_XL (unsloth GGUF) | 2.62 GB | 2.3B effective (5.1B with embeddings) | Passes. Lightest Gemma 4 variant; suite v3 done: 39% all-checks; see “Three promising candidates” below. |
| Gemma 4 E4B-it QAT Q4_0 (Google GGUF) | 5.15 GB | about 4B effective (7.46B with embeddings) | Passes. Next candidate: control arm for the E2B tool-calling defect — same family and QAT style, roughly double the effective parameters. Config `gemma-4-e4b-it-qat-q4_0`. |
| Gemma 4 E4B-it UD-Q4_K_XL (unsloth GGUF) | 5.13 GB | about 4B effective (7.52B with embeddings) | Passes. Next candidate: dynamic-quant sibling of the Google QAT E4B above; run only if the QAT arm shows a capacity effect worth separating from quant format. Config `gemma-4-e4b-ud-q4_k_xl`. |
| Muse Glimmer 1.5 30B Uncensored IQ2_XXS (AtomicChat GGUF) | 7.96 GB | 27.8B (dense) | Fails all three limits. Its smallest file is 7.96 GB, and a dense model reads its whole file per token, so about 11 tok/s is expected. GGUF-only, so it runs on the llama.cpp backend, not mlx-vlm. Tested 19 Dec 2026 and rejected: undrafted it fits (9.0 GB RSS, no swap) but generates about 8 tok/s and llama.cpp's peg-native parser rejects its native Meta tool-call format (HTTP 500 per call, recorded malformed); DFlash drafting with a censored-base drafter made it slower and swap-bound. Details in `results/muse-glimmer-15-30b-uncensored-iq2_xxs/FINDINGS.md`. |
| Qwen3.6-35B-A3B Uncensored IQ2_M (HauhauCS GGUF) | 11.66 GB | 35B total, about 3B active (MoE) | Fails the file limit only. Active parameters and per-token reads (about 3B active at IQ2_M, roughly 1 GB per token) pass, unlike the dense Glimmer. Uncensored MoE with modern weights; tested 19 Dec 2026 and rejected on memory: 11.66 GB of weights plus KV does not stay resident in the 16 GB Mac (peak RSS 11.0 GB, about 1 GB swap growth, OS pressure level 4 under load; generation about 39 tok/s when resident). Partial suite evidence was strong on tool judgment (perfect mechanics, best link rate) but poor on honesty. Details in `results/qwen3.6-35b-a3b-uncensored-hauhaucs-iq2_m/FINDINGS.md`. Next search: uncensored MoE with a total file at or below about 8 GB. |
| Nemotron-Labs Cascade-3 30B A3B LayerFit-Q2_0 (netprojects GGUF) | 9.72 GB | 31.6B total, about 3B active (MoE) | Fails the file limit only. Smoke-measured on the Mac mini 2026-12-21 (llama-server b12977, 32K, q8_0 KV): zero swap growth, pressure level 1, peak RSS 7.74 GB, generation about 38 tok/s, prompt processing 352 tok/s at 2112 tokens, automatic tool call and multi-turn memory correct. Routed experts at Q2_0 are the quality risk. Config `cascade-3-30b-a3b-layerfit-q2_0` ran suite v3 to completion 2026-12-21 (second run, swap abort overridden to 4096 MB for this config; first run was watchdog-stopped at sample 1 case 30): state done, all-checks 63% (K/M 100%, N 89%, T 67%, W 17%, H 33%; first-tool, valid-args and grounded-numbers 100%, link 17%, H02 confabulates in all samples). Speed passes all rules: write 38 tok/s warm and 33 tok/s after a 21k-token prompt, after-search TTFT 6.6 s; long-cold TTFT 69.9 s for 21k tokens. Memory initially failed the no-swap gate: untuned suite v3 (second run, swap abort overridden to 4096 MB for this config; first run watchdog-stopped at sample 1 case 30) peaked at RSS 11.97 GB with swap growth 3703 MB. Tuning found by A/B on the Mac: `--no-repack -cram 0 --ctx-checkpoints 4` (defaults are repack on, an 8192 MiB prompt cache, and 32 checkpoints per slot) removes the growth — rerun under the global gate: swap growth 0 MB, peak RSS 9.83 GB, pressure level 1, all four pass rules pass, speeds unchanged (write 37.7 tok/s warm, 33 tok/s after a 21k-token prompt, after-search TTFT 6.6 s; long-cold TTFT 69.9 s for 21k tokens). Behavior on the tuned run: all-checks 65% (K/M/N 100%, T 58%, W 25%, H 33%; first-tool, valid-args, grounded-numbers, used-tool 100%, link 25%, H02 confabulates in all samples). Verdict: passes every gate with the tuned flags; remaining weaknesses are behavioral (missing source links, answering when search finds nothing), not memory or speed. |

## Three promising candidates (2026-12-21)

Suite v3, state `done`, on the 16 GB Mac mini. All three pass the speed
and memory rules (Cascade only with its tuned llama.cpp flags:
`--no-repack -cram 0 --ctx-checkpoints 4`).

| Model | All-checks | Write tok/s | Long-cold TTFT (21k) | Peak RSS | Swap growth |
|---|---:|---:|---:|---:|---:|
| Cascade-3 LayerFit-Q2_0 (baseline) | 65% | 37.7 | 69.9 s | 9.83 GB | 0 MB (tuned) |
| Gemma 4 E2B QAT UD-Q4_K_XL | 39% | 59.8 | 15.8 s | 3.43 GB | 0 MB |
| LFM3-1.7B MLX 4bit | 31–35% (two runs) | 82.4 | 23.7 s | 1.37 GB | 0 MB |

**Cascade-3 is the baseline**: the strongest behavior of the three
(tool mechanics at 100%: first tool, valid args, grounded numbers;
date/memory/no-tool groups at or near 100%) and the only one whose
remaining failures are matters of degree (missing source links 25%,
answering when search finds nothing). Its costs are size (9.72 GB
file) and cold long-context latency (69.9 s to first token at 21k
tokens; warm is instant).

**Gemma 4 E2B and LFM3-1.7B would both be excellent if one specific
behavioral defect each can be fixed** — they are 1.6–2.2× faster than
Cascade, use a third or less of the memory, and need no tuning:

- Gemma: it does not call tools. `used_tool` 28%, `found` 0% on
  memory search, web group 0% — it answers from memory instead of
  searching, or produces no final answer after searching. Fix target:
  tool-choice behavior (system-prompt variant, sampling, or a
  forced-tool configuration), without breaking its no-tool group (67%)
  or unknowable handling (50%, best of the three lightweight models).
- LFM3: it calls tools eagerly and never admits ignorance.
  `admits_unknown` 0% (unknowable group 0%), `no_tool` 0% (calls a
  tool on plain questions), `link` 0% — yet when it does search,
  mechanics are perfect (first-tool, found, grounded numbers 100%;
  memory group 50%, multi-step 75%). Fix target: restraint —
  when to search at all, and admitting no-result/unknown instead of
  answering unforced. Thinking mode is the known lever from its v2
  runs (all-pass 15.7% → 37.1%, at 25 s median per case), to be
  weighed against latency.

Settings that only move memory/speed (the tuned llama.cpp flags
above) do not address either defect: both small models already run
swap-free with large margins. The next experiment for either is a
behavioral one (system prompt variant or thinking/sampling config)
on suite v3, judged against the numbers above.

Next candidates, in order: Gemma 4 E4B-it QAT Q4_0 (Google, control arm
for Gemma's tool-calling defect), its Unsloth UD-Q4_K_XL sibling
(only if the QAT arm moves), and BRaia-4B-v9 Q4_K_M (E4B finetune
trained for function calling/MCP). For LFM: PhoneAgent-1.7B Q5_K_M
as a cheap mechanics probe; no weights fix its restraint defects.
