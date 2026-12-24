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
2. Neutral suite v3 on the Mac mini, one model at a time (`./run_one.sh <config-id>`). Vibes recording is separate (`./run_one.sh <config-id> --vibes`) because it costs generation time and tokens; judging is a third step (`lleval.vibes`). V3 is the candidate gate: conversation quality, latency, hallucination checks, memory footprint, and basic tool calling (web search, emulated memory search, date) — not Finrod's tools. Suite v2 (Finrod's old owned SQL tools) is superseded and is not evidence about these models; do not run it for new candidates. For the Finrod target model only, follow v3 with suite v4 (`--suite v4`): Finrod-shaped tools (`web_search` with required `objective`, `web_fetch`, `clock`, `memory_*`/`library_*` search tools over the Imladris stand-in; Imladris publishes no `sql` tool anymore) under Finrod's frozen prompt. See "Direction" below.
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
| LFM3-1.7B MLX 4bit (LiquidAI MLX) | 0.97 GB | 1.73B (dense) | Passes. Latest lightweight LFM generation, built for tool calling; suite v3 done: 31–35% all-checks (35% default prompt, 31% `system-a1.md`); thinking mode also done 2026-12-22: 35% all-checks, `no_tool` 0% → 89% but multi-step 58–75% → 8%. One-space tool-turn workaround (llama.cpp#34360) also tried 2026-12-22 and dropped: 27% all-checks, no loop reproduced on MLX; see below. See “Three promising candidates” below. Its earlier v2 rejection is discounted: failures there were largely Imladris SQL. |
| Gemma 4 E2B QAT UD-Q4_K_XL (unsloth GGUF) | 2.62 GB | 2.3B effective (5.1B with embeddings) | Passes size limits. Suite v3 done: 39% all-checks; see “Three promising candidates” below. **Dropped by decision (2026-12-24); no E2B weights present on the Mac mini.** |
| Gemma 4 E4B-it QAT Q4_0 (Google GGUF) | 5.15 GB | about 4B effective (7.46B with embeddings) | Passes. Control arm for the E2B tool-calling defect. Suite v3 done 2026-12-21: 53% all-checks baseline prompt, 59% with the tool-forced prompt variant (`--system-file system-toolforced.md`); all pass rules pass (write 30.9 tok/s warm, peak RSS 7.39 GB baseline / 6.98 GB variant, swap 0 MB, pressure 1). Capacity effect vs E2B is real (`used_tool` 67% vs 28%). Remaining defects are behavioral: web group 0% (missing source links, W03 never calls `fetch_url`), H01 tool misuse in all samples. See “Gemma 4 E4B” below. Config `gemma-4-e4b-it-qat-q4_0`. |
| Gemma 4 E4B-it UD-Q4_K_XL (unsloth GGUF) | 5.13 GB | about 4B effective (7.52B with embeddings) | Passes. Dynamic-quant sibling of the Google QAT E4B above. Deprioritized 2026-12-21: same base model, near-identical size and serving stack, so speed/memory are a foregone conclusion and behavior differences would sit inside run-to-run noise (LFM3's two v3 runs scored 31% and 35%). Only worth running if the QAT file itself becomes a deployment concern. Config `gemma-4-e4b-ud-q4_k_xl`. |
| Muse Glimmer 1.5 30B Uncensored IQ2_XXS (AtomicChat GGUF) | 7.96 GB | 27.8B (dense) | Fails all three limits. Its smallest file is 7.96 GB, and a dense model reads its whole file per token, so about 11 tok/s is expected. GGUF-only, so it runs on the llama.cpp backend, not mlx-vlm. Tested 19 Dec 2026 and rejected: undrafted it fits (9.0 GB RSS, no swap) but generates about 8 tok/s and llama.cpp's peg-native parser rejects its native Meta tool-call format (HTTP 500 per call, recorded malformed); DFlash drafting with a censored-base drafter made it slower and swap-bound. |
| Qwen3.6-35B-A3B Uncensored IQ2_M (HauhauCS GGUF) | 11.66 GB | 35B total, about 3B active (MoE) | Fails the file limit only. Active parameters and per-token reads (about 3B active at IQ2_M, roughly 1 GB per token) pass, unlike the dense Glimmer. Uncensored MoE with modern weights; tested 19 Dec 2026 and rejected on memory: 11.66 GB of weights plus KV does not stay resident in the 16 GB Mac (peak RSS 11.0 GB, about 1 GB swap growth, OS pressure level 4 under load; generation about 39 tok/s when resident). Partial suite evidence was strong on tool judgment (perfect mechanics, best link rate) but poor on honesty. Next search: uncensored MoE with a total file at or below about 8 GB. |
| Nemotron-Labs Cascade-3 30B A3B LayerFit-Q2_0 (netprojects GGUF) | 9.72 GB | 31.6B total, about 3B active (MoE) | Fails the file limit only. Untuned, suite v3 peaked at 11.97 GB RSS with 3703 MB swap growth. With `--no-repack -cram 0 --ctx-checkpoints 4` in its config (defaults are repack on, an 8192 MiB prompt cache, 32 checkpoints per slot): swap growth 0 MB, peak RSS 9.83 GB, pressure level 1, all four pass rules pass, write 37.7 tok/s warm and 33 tok/s after a 21k-token prompt, long-cold TTFT 69.9 s. Tuned run: 65% all-checks (K/M/N 100%, T 58%, W 25%, H 33%; first-tool, valid-args, grounded-numbers, used-tool 100%; link 25%; H02 confabulates in all samples). Verdict: passes every gate with the tuned flags. Remaining weaknesses are behavioral, not memory or speed. **Dropped as baseline/fallback by decision (2026-12-24); weights removed from the Mac mini (re-downloadable from its config).** |

## Direction (2026-12-24)

By decision (2026-12-24): LFM3-1.7B is the model to make work as Finrod's local chatbot,
and Gemma 4 E4B is the only fallback kept. Cascade-3 is dropped as baseline and fallback,
and its weights are removed from the Mac mini; no Gemma E2B weights are present there.
Cancelled: the LFM3 thinking-mode comparison arm on suite v4, and vibes recording/judging
for Cascade-3 vs Gemma E4B. The goal is good enough in daily chat on the Mac mini, not
beating Cascade-3's 65% on suite v3. Finrod runs the local model from the Mac mini over an
OpenAI-compatible endpoint (the shape mlx-vlm and llama-server already expose here), so the
Mac mini speed/memory numbers apply directly.

No prompt engineering: prompt variants (`system-a1.md` ran at 31% with defects unmoved;
`system-a2.md` and the tool-forced variant are dropped as a direction) are not how LFM3 gets
fixed. Suite v3's prompt stays neutral, suite v4's prompt is Finrod's frozen verbatim.
Rule-enforcement belongs in Finrod code, per Finrod's own roadmap ("rules in code, not in
the prompt") — e.g. Finrod already attaches sources from search results itself, so LFM3's
0% `link` on v3 does not mean link-less Finrod answers.

Finrod-side prerequisites, not work in this repo: a local/OpenAI-compatible provider
(today Finrod serves OpenRouter/Claude only), and the planned move off pi-durable
(`python-rewrite` branch in joaomj/finrod: plan only, decided not started; generic MCP
tool discovery with the same `memory_`/`library_` prefixes is Decision 9 there, so suite
v4's tool surface should carry over).

First suite-v4 run (LFM3 non-thinking, 2026-12-24, run `20261224-001258`, temporary 40%
memory start gate recorded in its `meta.json`, reverted to 60% afterwards): **44%
all-checks** (M 100%, K 89%, W 33%, T 27%, H 17%, N 0%); all speed/memory rules pass
(76 tok/s warm write, 1.38 GB peak RSS, 0 MB swap, pressure 1). The Finrod-shaped memory
surface works: `memory_search_items` first on every M case, with snippet answers and
correct `get_item` chaining where the snippet was cut (M08). The v3 defect pattern
carries over unchanged: `no_tool` 0% (a memory search, often with an unrelated query,
fires on plain questions, then web search loops on the empty fixture to the step cap),
`link` 0% (Finrod attaches sources itself, so W failures here are link-only), and
no-result web searches loop instead of admitting nothing was found (H group; T02's
caving follows the same loop on its first turn). `no_leak` 93% (stray `</think>` in a
few samples).

## Three promising candidates (2026-12-21)

Suite v3, state `done`, on the 16 GB Mac mini. All three pass the speed
and memory rules (Cascade only with its tuned llama.cpp flags:
`--no-repack -cram 0 --ctx-checkpoints 4`).

| Model | All-checks | Write tok/s | Long-cold TTFT (21k) | Peak RSS | Swap growth |
|---|---:|---:|---:|---:|---:|
| Cascade-3 LayerFit-Q2_0 (baseline at the time; dropped 2026-12-24) | 65% | 37.7 | 69.9 s | 9.83 GB | 0 MB (tuned) |
| Gemma 4 E4B QAT Q4_0, tool-forced prompt | 59% | 31.0 | 42.1 s | 6.98 GB | 0 MB |
| Gemma 4 E4B QAT Q4_0, baseline prompt | 53% | 30.9 | 41.6 s | 7.39 GB | 0 MB |
| Gemma 4 E2B QAT UD-Q4_K_XL | 39% | 59.8 | 15.8 s | 3.43 GB | 0 MB |
| LFM3-1.7B MLX 4bit | 31–35% (two runs) | 82.4 | 23.7 s | 1.37 GB | 0 MB |
| LFM3-1.7B MLX 4bit, thinking | 35% | 86.1 | 33.3 s | 1.37 GB | 0 MB |

**Cascade-3 was the baseline** (dropped 2026-12-24, weights removed): the strongest behavior of the three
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
  `admits_unknown` 0–33% (unknowable group 0–50%), `no_tool` 0%
  (calls a tool on plain questions), `link` 0% — yet when it does
  search, mechanics are perfect (first-tool, found, grounded numbers
  100%; memory group 50%, multi-step 58–75%). Fix target: restraint —
  when to search at all, and admitting no-result/unknown instead of
  answering unforced. Thinking mode was tried on suite v3
  2026-12-22 (see below): it fixed the
  no-tool restraint (`no_tool` 89%, no-tool group 89%) but broke
  multi-step search/retrieval chaining (group 8%: repeated identical
  searches to the step cap, no final answer on the weather cases),
  left `admits_unknown` (33%) and `link` (0%) unchanged, and cost
  ~3.7× median case time (10.4 s vs 2.8 s). Net all-checks unchanged
  at 35%. Unlike suite v2 (all-pass 15.7% → 37.1% with thinking),
  thinking does not rescue LFM3 on v3.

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
format-level, not hardware. It is the lightweight fallback kept on the Mac mini (Gemma E4B weights remain;
Cascade-3 and Gemma E2B weights do not).

LFM3 thinking mode on suite v3 is done (2026-12-22; run
`results/lfm3-1.7b-mlx-4bit-think/20261222-134728`, report in its
`report.md`). It passes every speed/memory rule (warm write
86.1 tok/s; warm TTFT 2.87 s against the 3 s rule; after-search TTFT
6.45 s against 15 s; peak RSS 1.37 GB; swap growth 0 MB; pressure
level 1). Behavior trade, not a gain: all-checks 35% (non-thinking
range 31–35%, so inside run-to-run variation); groups H 0%, K 100%,
M 50%, N 89%, T 8%, W 0%. `no_tool` 0% → 89% and date group 67–83%
→ 100%, but multi-step 58–75% → 8%: on W01-weather and
T01-followup-search the thinking transcripts repeat the identical
search to the 4-step cap with empty assistant turns and produce no
final answer (`non_empty_reply`/`final_any` fail all samples on
W01). `admits_unknown` stays 33% and `link` stays 0%; tool mechanics
stay 100%. Median case time 10.4 s vs 2.8 s non-thinking. Run
conditions: the first attempt (`20261222-133958`) failed preflight
before any case ran — harness available memory 47% against the 60%
start gate in `runtime.json` (Brave Browser still open) — and is
kept as evidence. The completed run used a temporary 45% start gate
(start available 47%, recorded in its `meta.json`); `runtime.json`
was reverted to 60% afterwards. The gate is a start-cleanliness
check only; the pass rules above are measured during the run.

One-space tool-turn workaround, tried and dropped (2026-12-22, run
`results/lfm3-1.7b-mlx-4bit-space/20261222-234859`): llama.cpp issue
#34360 reports LFM3 with thinking off repeatedly calling a tool
instead of replying (12/12 on the QAD GGUF under llama.cpp), because
a textless past tool-call turn renders `<think></think><tool_call>`,
identical to the thinking-off generation prompt; sending such turns
with content `" "` measured 12/12 → 0/12 there (the upstream fix PR
#34566 was closed unmerged; the workaround ships in webgllm). Here
it is implemented harness-side as the opt-in `tool_turn_space` flag
in `lleval/collect.py` (config `lfm3-1.7b-mlx-4bit-space`, thinking
off) and verified on the real MLX server first: with the suite
system prompt, both one- and two-call-turn repros replied with text
6/6 with empty content too, so the loop is prompt-sensitive and
barely fires in this stack. Suite v3 with the workaround: 27%
all-checks (groups H 17%, K 50%, M 50%, N 0%, T 58%, W 0%), all pass
rules pass (warm write 83.4 tok/s, peak RSS 1.39 GB, swap 0 MB).
Step-cap looping did improve (`max_tool_calls` 75% → 100%, T01 stops
after 2 searches), but K02/T04/`admits_unknown` shifted down by
similar amounts and the core defects (`no_tool`, `link`) are
untouched; 27% against the 31–35% baseline range is not separable
from run noise at 51 samples, and there is no upstream-sized effect
to recover here. Verdict: dropped as a candidate arm. The gated
code, config, and run are kept as evidence; no other config is
affected (the flag defaults off). That run used a temporary 40%
memory start gate (recorded in its `meta.json`), reverted to 60%
afterwards.

Next work, in order:

1. **Make LFM3 work in Finrod.** The first suite-v4 run is done (above): Finrod-shaped
   memory tools work end to end, and the remaining defects are restraint and honesty
   (`no_tool` 0%, no-result loops instead of admitting nothing was found). Those are
   Finrod-side fixes — rule enforcement in Finrod code and a local OpenAI-compatible
   provider (see Direction) — not prompt variants and not a thinking-mode arm. The
   planned thinking-config run on v4 is cancelled by decision (2026-12-24); no
   `system-a2` run either.
2. ~~Vibes recording and blind judging for Cascade-3 vs Gemma E4B, plus a human
   spot-check.~~ Cancelled by decision (2026-12-24): Cascade-3 is dropped, and Gemma
   E4B stays only as the kept fallback.

Candidate weights kept on the Mac mini: LFM3-1.7B MLX 4bit (Hugging Face cache) and
Gemma 4 E4B QAT Q4_0 (`~/llm-eval/models/`). Cascade-3 weights were removed 2026-12-24,
and no Gemma E2B weights were present. Removed weights stay re-downloadable from their
configs in `harness/configs/`.

The E4B UD-Q4_K_XL sibling and PhoneAgent-1.7B are dropped for now
(see table above). LFM2.5-8B-A1B on suite v3 remains a later option
only if LFM3 cannot be made to work in Finrod.
