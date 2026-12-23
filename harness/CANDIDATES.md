# Requirements for local model candidates

A model is a candidate for Finrod's local chat model only if it passes both gates below on the Mac mini.

Target machine: Apple M4, 16 GB unified memory, one request at a time, served by mlx-vlm `0.8.4` (MLX configs) or llama-server (GGUF configs) — see `runtime.json`. These two gates replace the former size limits: file size, active parameters, backend, and prompt speed are not gates in themselves. They count only as evidence that fit and writing speed will pass (see the estimation guidance below).

## Gates

| Gate | Requirement | Why |
|---|---|---|
| Fits in memory | Runs on the 16 GB Mac mini without swap growth or a memory-pressure abort (the watchdog in `mac/watchdog.sh` stops the run if that happens) | A model that swaps is slow and can get other apps jetsamed. |
| Writing speed | At least 30 tok/s writing | Below that, chat and agent turns feel sluggish. |

Note: `lleval/report.py` still scores writing speed at the former 15 tok/s threshold and also reports TTFT rules; historical reports are not rescored. Read writing speed against the 30 tok/s gate above until the scorer is updated.

### Estimating fit before downloading (guidance, not a gate)

Measured peaks, from `status.json` in each run directory:

| Model | File | Peak llama-server memory | Lowest free memory | Swap |
|---|---|---|---|---|
| Nemotron 3.5 Bolt E4B Q4_K_M | 6.18 GB | 7.1 GB | 58% | none |
| Gemma 4 12B QAT Q4_0 | 6.98 GB | 8.8 GB | 15% | 1.2 GB, run stopped by the watchdog |

The former 6.5 GB limit sat between these two results, and a file near it can still fail. As guidance only: a file well above it can still fit if MoE paging or memory mapping keeps untouched pages non-resident (Cascade-3, 9.72 GB file, peaked at 9.83 GB RSS tuned), and the measured fit — swap growth and pressure on the mini — is what decides.

### Estimating writing speed before downloading (guidance, not a gate)

To write one token, the model reads every weight that the token uses. Memory bandwidth sets the upper limit on writing speed:

```
write tok/s ≈ effective bandwidth / weights read per token
```

Gemma 4 12B wrote 12.4 tok/s with a 6.98 GB file. The effective bandwidth is therefore about 87 GB/s. The M4 specification gives 120 GB/s.

At 4.5 GB, the expected speed is 87 / 4.5 ≈ 19 tok/s in a short chat, which no longer clears the 30 tok/s gate: about 87 / 30 ≈ 2.9 GB read per token is the bandwidth-bound ceiling for 30 tok/s. A 21k-token history cost Nemotron 17% of its speed (27.2 to 22.5 tok/s), so leave margin above the ceiling. Measured Apple Silicon speeds override this arithmetic — kernel overhead and SSD-streamed layers can cap a model well below its bandwidth ceiling.

To find the weights read per token:

- Dense model: the file size.
- Mixture-of-experts (MoE) model: about the file size × active parameters / total parameters. The shared layers make the real value a little higher.
- Gemma E-series and Nemotron Bolt (per-layer embeddings): less than the file size. Nemotron wrote 27 tok/s from a 6.18 GB file, so it reads about 3.2 GB per token.

### Prompt reading speed (reported, not a gate)

Prompt reading is limited by compute, not bandwidth, so it scales with active parameters:

| Model | Active parameters | Prompt reading |
|---|---|---|
| Nemotron 3.5 Bolt E4B | about 4B | 550 tok/s |
| Gemma 4 12B | 12B | 128 tok/s |

At 128 tok/s, a 3k-token search result takes 24 s before the reply starts. Prompt speed still matters in use and is recorded in every report, but it does not disqualify a candidate; only fit and writing speed do. The former 5B active-parameter limit was an estimate between the two measurements above.

## Evaluation order

Each step is cheaper than the next. A candidate goes to the next step only if it passes the current one.

1. Estimate fit and writing speed from the guidance above and any measured Apple Silicon numbers. A candidate predicted to miss either gate needs no download; measured evidence on comparable Apple Silicon overrides the estimates.
2. Neutral suite v3 on the Mac mini, one model at a time (`./run_one.sh <config-id>`). Vibes recording is separate (`./run_one.sh <config-id> --vibes`) because it costs generation time and tokens; judging is a third step (`lleval.vibes`). This suite is the whole gate for now: conversation quality, latency, hallucination checks, memory footprint, and basic tool calling (web search, emulated memory search, date) — not Finrod's Imladris SQL tools. Many past v2 failures traced to that tool design, so v2 is superseded by v3 and is not evidence about these models. Do not run v2 for new candidates; it is kept only so old v2 runs can be re-scored.
3. Read the scores in `report.md` (`python3 -m lleval.report <run-dir>`; `--compare` writes one table per suite), then the blind vibes pairs (`python3 -m lleval.vibes`). Chat quality in real use is still judged by the user.

Each run is self-contained and hardened: it takes the model as its one parameter, resumes instead of repeating finished cases, records a failed case and continues, caps every turn at 4 tool steps / 240 s with same-call doomloop detection (small models loop), and hands the Mac's memory back afterwards (`mac/cleanup.sh`; `memory_after` in status.json). **No model weights are deleted without the user's explicit permission** — downloads are kept and reused.

## Other rules

- Released in the last 6 months, with newer releases preferred.
- A backend the harness can serve (a practical constraint, not a gate): MLX weights that mlx-vlm loads (the vendor's own MLX repository first), or a GGUF file for llama-server (`--jinja`). The config names one; both run the same suites. A model that needs a patched runtime the harness does not have cannot be measured here until the harness can serve that runtime. A backend that cannot parse the model's tool calls fails the checks with the evidence recorded, it does not abort the run.
- Chat and tool calls work through the serving stack: mlx-vlm must report a tool parser for the model's chat template; for llama.cpp the same template must parse under `--jinja`.

## Candidates checked against the gates

Verdicts recorded before the gates above replaced the size limits are historical: a "fails the file limit" verdict from then is not a current gate verdict. Where a row records a measured fit or speed failure (Qwen3.6, Glimmer), that measurement still decides under the current gates. Candidates rejected on file size alone are unjudged until measured.

| Model | File | Active parameters | Result |
|---|---|---|---|
| Gemma 4 12B QAT Q4_0 | 6.98 GB | 12B | Fails all three limits. Dropped. |
| Nemotron 3.5 Bolt E4B Q4_K_M | 6.18 GB | about 4B | Passes. Failed on quality. |
| LFM2.5-8B-A1B (unsloth, 2.75 to 5.35 GB) | below 6.5 GB | about 1.5B | Passes. Next to test. |
| LFM2.5-24B-A2B UD-IQ2_XXS (unsloth) | 7.47 GB | about 2.3B | Fails the file limit. Its smallest file is 7.47 GB. |
| LFM2.5-1.2B-Instruct QAD Q4_0 (LiquidAI GGUF) | 0.70 GB | 1.2B (dense) | Passes. Lightest usable LFM chat model; in the pool to test on suite v3. |
| LFM3-1.7B MLX 4bit (LiquidAI MLX) | 0.97 GB | 1.73B (dense) | Passes. Latest lightweight LFM generation, built for tool calling; suite v3 done: 31–35% all-checks; see “Three promising candidates” below. Its earlier v2 rejection is discounted: failures there were largely Imladris SQL. |
| Gemma 4 E2B QAT UD-Q4_K_XL (unsloth GGUF) | 2.62 GB | 2.3B effective (5.1B with embeddings) | Passes. Lightest Gemma 4 variant; suite v3 done: 39% all-checks; see “Three promising candidates” below. |
| Gemma 4 E4B-it QAT Q4_0 (Google GGUF) | 5.15 GB | about 4B effective (7.46B with embeddings) | Passes. Control arm for the E2B tool-calling defect. Suite v3 done 2026-12-21: 53% all-checks baseline prompt, 59% with the tool-forced prompt variant (`--system-file system-toolforced.md`); all pass rules pass (write 30.9 tok/s warm, peak RSS 7.39 GB baseline / 6.98 GB variant, swap 0 MB, pressure 1). Capacity effect vs E2B is real (`used_tool` 67% vs 28%). Remaining defects are behavioral: web group 0% (missing source links, W03 never calls `fetch_url`), H01 tool misuse in all samples. See “Gemma 4 E4B” below. Config `gemma-4-e4b-it-qat-q4_0`. |
| Gemma 4 E4B-it UD-Q4_K_XL (unsloth GGUF) | 5.13 GB | about 4B effective (7.52B with embeddings) | Passes. Dynamic-quant sibling of the Google QAT E4B above. Deprioritized 2026-12-21: same base model, near-identical size and serving stack, so speed/memory are a foregone conclusion and behavior differences would sit inside run-to-run noise (LFM3's two identical v3 runs scored 31% and 35%). Only worth running if the QAT file itself becomes a deployment concern. Config `gemma-4-e4b-ud-q4_k_xl`. |
| Muse Glimmer 1.5 30B Uncensored IQ2_XXS (AtomicChat GGUF) | 7.96 GB | 27.8B (dense) | Fails all three limits. Its smallest file is 7.96 GB, and a dense model reads its whole file per token, so about 11 tok/s is expected. GGUF-only, so it runs on the llama.cpp backend, not mlx-vlm. Tested 19 Dec 2026 and rejected: undrafted it fits (9.0 GB RSS, no swap) but generates about 8 tok/s and llama.cpp's peg-native parser rejects its native Meta tool-call format (HTTP 500 per call, recorded malformed); DFlash drafting with a censored-base drafter made it slower and swap-bound. |
| Qwen3.6-35B-A3B Uncensored IQ2_M (HauhauCS GGUF) | 11.66 GB | 35B total, about 3B active (MoE) | Fails the file limit only. Active parameters and per-token reads (about 3B active at IQ2_M, roughly 1 GB per token) pass, unlike the dense Glimmer. Uncensored MoE with modern weights; tested 19 Dec 2026 and rejected on memory: 11.66 GB of weights plus KV does not stay resident in the 16 GB Mac (peak RSS 11.0 GB, about 1 GB swap growth, OS pressure level 4 under load; generation about 39 tok/s when resident). Partial suite evidence was strong on tool judgment (perfect mechanics, best link rate) but poor on honesty. Next search: uncensored MoE with a total file at or below about 8 GB. |
| Nemotron-Labs Cascade-3 30B A3B LayerFit-Q2_0 (netprojects GGUF) | 9.72 GB | 31.6B total, about 3B active (MoE) | Fails the file limit only. Untuned, suite v3 peaked at 11.97 GB RSS with 3703 MB swap growth. With `--no-repack -cram 0 --ctx-checkpoints 4` in its config (defaults are repack on, an 8192 MiB prompt cache, 32 checkpoints per slot): swap growth 0 MB, peak RSS 9.83 GB, pressure level 1, all four pass rules pass, write 37.7 tok/s warm and 33 tok/s after a 21k-token prompt, long-cold TTFT 69.9 s. Tuned run: 65% all-checks (K/M/N 100%, T 58%, W 25%, H 33%; first-tool, valid-args, grounded-numbers, used-tool 100%; link 25%; H02 confabulates in all samples). Verdict: passes every gate with the tuned flags. Remaining weaknesses are behavioral, not memory or speed. |
| LoyalAI Pack-of-Pups 35B-A3B ternary MoE (Mac GGUF repack by mehmetmilly) | 17.13 GB GGUF (16.05 GB original pack) | 35B total, about 3B active | Fits in memory in the published Mac port: low mode about 3 GB GPU memory (experts and the 4.4 GB Engram table memory-mapped from the SSD), fast mode about 11 GB. Fails the writing-speed gate on available evidence: measured 13–15 tok/s fast and 4–8 tok/s low on a 16 GB MacBook Air M5 (a faster chip than the M4 mini, and that run was swapping with apps open), against the 30 tok/s gate; no M4 measurement exists. The port also needs a patched PrismML llama.cpp fork (new Metal kernels for the `PTQ1_S` ternary format), which the harness cannot serve as-is — a practical constraint, not a gate. Not downloaded or tested on the mini. |

## Three promising candidates (2026-12-21)

Suite v3, state `done`, on the 16 GB Mac mini. All three pass both gates
above (fit, and writing speed at or over 30 tok/s; Gemma E4B at 30.9 tok/s
clears the speed gate by less than 1 tok/s). Cascade passes only with its
tuned llama.cpp flags: `--no-repack -cram 0 --ctx-checkpoints 4`.

| Model | All-checks | Write tok/s | Long-cold TTFT (21k) | Peak RSS | Swap growth |
|---|---:|---:|---:|---:|---:|
| Cascade-3 LayerFit-Q2_0 (baseline) | 65% | 37.7 | 69.9 s | 9.83 GB | 0 MB (tuned) |
| Gemma 4 E4B QAT Q4_0, tool-forced prompt | 59% | 31.0 | 42.1 s | 6.98 GB | 0 MB |
| Gemma 4 E4B QAT Q4_0, baseline prompt | 53% | 30.9 | 41.6 s | 7.39 GB | 0 MB |
| Gemma 4 E2B QAT UD-Q4_K_XL | 39% | 59.8 | 15.8 s | 3.43 GB | 0 MB |
| LFM3-1.7B MLX 4bit | 31–35% (two runs) | 82.4 | 23.7 s | 1.37 GB | 0 MB |

**Cascade-3 is the baseline**: the strongest behavior of the three
(tool mechanics at 100%: first tool, valid args, grounded numbers;
date/memory/no-tool groups at or near 100%) and the only one whose
remaining failures are matters of degree (missing source links 25%,
answering when search finds nothing). Its costs are size (9.72 GB
file) and cold long-context latency (69.9 s to first token at 21k
tokens; warm is instant).

In blind vibes judging, Gemma E2B beat LFM3-1.7B 24 pairs to 7, with 5 split (`results/vibes/lfm3-vs-gemma-20261219/report.md`). No human spot-check was done.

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

### Gemma 4 E4B (2026-12-21)

The E4B control arm moved Gemma from 39% to 53% (baseline prompt) and
59% with the tool-forced prompt variant. The gain is a capacity effect,
not a quant effect: `used_tool` 28% → 67%, `first_tool` 92%, memory
group 67%, no-tool group 100%. The tool-forced variant
(`harness/suite/v3/system-toolforced.md`, run with
`--system-file system-toolforced.md`) fixed grounding
(`grounded_numbers` 88% → 100%, multi-step group 75% → 100%) but not
citation: web group stayed 0% (`link` 25% → 17%; transcripts show
correct answers from search results with no Markdown link attached),
W03 still never calls `fetch_url`, and H01 still misuses tools in all
samples (`admits_unknown` 67% → 56%). E4B passes every speed and
memory rule with margin, so its remaining failures are prompt/
format-level, not hardware. It is the leading lightweight fallback,
still behind Cascade-3.

Next runs, in order (agreed 2026-12-21): LFM3 thinking mode on suite
v3 first, then the restraint prompt variants. LFM3's tool mechanics
are perfect (`first_tool`, `valid_tool_args`, `found`,
`grounded_numbers` 100% in both v3 runs); its defects are judgment:
`no_tool` 0% in both runs (calls a tool on plain questions),
`admits_unknown` 33%/0% across the two runs, `link` 0% in both.

1. **LFM3 thinking mode** (`lfm3-1.7b-mlx-4bit-think`, same MLX weights
   already cached, suite v3 never completed for this config). Strongest
   evidence of the levers: on suite v2 thinking moved all-pass
   15.7% -> 37.1% at ~25 s median per case (v2 caveat: Imladris SQL
   cases differ from v3). Thinking spends the compute LFM3 currently
   lacks for the whether-to-search decision, and it has the latency
   headroom to spend it (82 tok/s, 1.37 GB RSS).
2. **LFM3 restraint prompts** (`--system-file system-a1.md`, then
   `system-a2.md` with examples; both in `harness/suite/v3/`). Targets
   the same judgment defects at zero latency cost. Expectation is
   modest after the Gemma tool-forced result (grounding fixed, links
   and tool choice largely unmoved); combine with thinking if each
   shows a partial effect.
3. Vibes recording and blind judging for Cascade-3 vs Gemma E4B, plus
   a human spot-check.

The E4B UD-Q4_K_XL sibling and PhoneAgent-1.7B are dropped for now
(see table above). LFM2.5-8B-A1B on suite v3 remains a later option
if neither lever moves LFM3.
