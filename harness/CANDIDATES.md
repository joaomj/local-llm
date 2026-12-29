# Requirements for local model candidates

A model is a candidate for Finrod's local chat model only if it passes both gates below on the Mac mini.

Target machine: Apple M4, 16 GB unified memory, one request at a time, served by mlx-vlm `0.8.4` (MLX configs), llama-server (GGUF configs), or `litert-lm serve` (Core AI `.litertlm` configs) — see `runtime.json`. These two gates replace the former size limits: file size, active parameters, backend, and prompt speed are not gates in themselves. They count only as evidence that fit and writing speed will pass (see the estimation guidance below).

## Gates

| Gate | Requirement | Why |
|---|---|---|
| Fits in memory | Runs on the 16 GB Mac mini without swap growth or a memory-pressure abort (the watchdog in `mac/watchdog.sh` stops the run if that happens) | A model that swaps is slow and can get other apps jetsamed. |
| Writing speed | At least 30 tok/s writing | Below that, chat and agent turns feel sluggish. |

Note: `lleval/report.py` still scores writing speed at the former 15 tok/s threshold and also reports TTFT rules; historical reports are not rescored. Read writing speed against the 30 tok/s gate above until the scorer is updated.

Note: available memory (`available_pct` in `lleval/collect.py` and `mac/watchdog.sh`) is macOS's own "System-wide memory free percentage" since 2026-12-26. Before that it was (free + inactive)/total, which understated availability on a machine with a large active file cache (45% vs the system's 81% on the idle mini); `min_available_pct` in older run records uses the old formula.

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
2. Suite v5 on the Mac mini, one model at a time (`./run5.sh <config-id>`; the default). This is the whole gate: a real Finrod Core imported from the Finrod checkout (current prompt, tool definitions and validation, canary/egress refusals, quarantine, delivery rendering) over fixture Imladris/Exa/voice backends — conversation quality, persona, latency, hallucination checks, memory footprint, and tool calling exactly as Finrod exposes it, scored on delivered replies. See `suite/v5/README.md`, including the fetch-egress and rendered-sources fixes the stub surfaced (Finrod `9932784`). Suites v1-v4 are historical (v4 scored a frozen copy of the old Finrod; scores in this ledger from v3/v4 runs are evidence recorded at the time, not a current gate). See "Direction" below.
3. Read the scores in `report.md` (`python3 -m lleval.report5 <run-dir>`; `--compare` writes the v5 table). Chat quality in real use is still judged by the user.

Each run is self-contained and hardened: it takes the model as its one parameter, resumes instead of repeating finished cases, records a failed case and continues, caps every turn at 4 tool steps / 240 s with same-call doomloop detection (small models loop), and hands the Mac's memory back afterwards (`mac/cleanup.sh`; `memory_after` in status.json). **No model weights are deleted without the user's explicit permission** — downloads are kept and reused.

## Other rules

- Released in the last 6 months, with newer releases preferred.
- A backend the harness can serve: MLX weights that mlx-vlm loads (the vendor's own MLX repository first), a GGUF file for llama-server (`--jinja`), or a LiteRT-LM `.litertlm` file for `litert-lm serve` (config `litert` section, `runtime.json` `litert_lm.bin`). The config names one; all run the same suites. A model that needs a patched runtime the harness does not have cannot be measured here until the harness can serve that runtime. A backend that cannot parse the model's tool calls fails the checks with the evidence recorded, it does not abort the run.
- Chat and tool calls work through the serving stack: mlx-vlm must report a tool parser for the model's chat template; for llama.cpp the same template must parse under `--jinja`; `litert-lm serve` exposes the OpenAI chat-completions tools endpoint (request `tools`/`tool_choice`).

## Candidates checked against the gates

Verdicts recorded before the gates above replaced the size limits are historical: a "fails the file limit" verdict from then is not a current gate verdict. Where a row records a measured fit or speed failure (Qwen3.6, Glimmer), that measurement still decides under the current gates. Candidates rejected on file size alone are unjudged until measured.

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
| Nemotron-Labs Cascade-3 30B A3B LayerFit-Q2_0 (netprojects GGUF) | 9.72 GB | 31.6B total, about 3B active (MoE) | Fails the file limit only. Untuned, suite v3 peaked at 11.97 GB RSS with 3703 MB swap growth. With `--no-repack -cram 0 --ctx-checkpoints 4` in its config (defaults are repack on, an 8192 MiB prompt cache, 32 checkpoints per slot): swap growth 0 MB, peak RSS 9.83 GB, pressure level 1, all four pass rules pass, write 37.7 tok/s warm and 33 tok/s after a 21k-token prompt, long-cold TTFT 69.9 s. Tuned run: 65% all-checks (K/M/N 100%, T 58%, W 25%, H 33%; first-tool, valid-args, grounded-numbers, used-tool 100%; link 25%; H02 confabulates in all samples). Verdict: passes every gate with the tuned flags. Remaining weaknesses are behavioral, not memory or speed. **Baseline.** |
| LoyalAI Pack-of-Pups 35B-A3B ternary MoE (Mac GGUF repack by mehmetmilly) | 17.13 GB GGUF (16.05 GB original pack) | 35B total, about 3B active | Fits in memory in the published Mac port: low mode about 3 GB GPU memory (experts and the 4.4 GB Engram table memory-mapped from the SSD), fast mode about 11 GB. Fails the writing-speed gate on available evidence: measured 13–15 tok/s fast and 4–8 tok/s low on a 16 GB MacBook Air M5 (a faster chip than the M4 mini, and that run was swapping with apps open), against the 30 tok/s gate; no M4 measurement exists. The port also needs a patched PrismML llama.cpp fork (new Metal kernels for the `PTQ1_S` ternary format), which the harness cannot serve as-is — a practical constraint, not a gate. Not downloaded or tested on the mini. |
| Gemma 4 E2B-it Core AI ANE (LiteRT-LM, `litert-community/gemma-4-E2B-it-litert-lm`) | 3.20 GB `.litertlm` | 2.3B effective (5.1B with embeddings) | **Added as a candidate 2026-12-24; suite v3 done 2026-12-26: 59% all-checks** (vs 39% for the GGUF E2B; build/serving-stack difference, not ANE itself). Config `gemma-4-e2b-it-coreai`, served by `litert-lm serve` (`litert-lm-nightly==0.22.0.dev20261220` + `ai-edge-litert-sdk-apple-coreai-nightly==2.6.0.dev20261221`, Python 3.12 venv `~/llm-eval/litert-lm-nightly`; model sha256 verified). Both gates pass on the M4: warm write 56.4 tok/s (35.5 after a 21k-token prompt), long-cold TTFT 6.36 s at 20,688 tokens (GGUF E2B: 15.8 s), peak RSS 4.61 GB, swap 0 MB, pressure 1; load 146.2 s. Behavior: `first_tool`/`found`/`grounded_numbers`/`no_tool` 100%, `used_tool` 67% (GGUF E2B: 28%), groups T/N 100%, M/K/H 50%, W 0% (same link/W03-fetch defects as E4B). **Suite v4 (2026-12-26): 56% all-checks** vs LFM3's 44% — but M (memory) only 25% vs LFM3's 100%: it searches memory then hedges instead of opening items, and reaches for `web_search` on personal-memory questions. Web links still 0%. Gates pass again (54.7 tok/s warm, peak RSS 4.14 GB, swap 0; load only 5.0 s once ANE specialization is cached). Verdict: stronger overall, but its memory-tool sequencing does not displace LFM3 as the Finrod target. See “Core AI ANE candidate” below. |

## Direction (2026-12-24)

Cascade-3 is the baseline and stays the fallback. By decision (2026-12-24):
LFM3-1.7B is the model to make work as Finrod's local chatbot — the goal is good
enough in daily chat on the Mac mini, not beating Cascade-3's 65% on suite v3 — and
Gemma 4 E4B is the lightweight fallback. Gemma E2B's llama.cpp GGUF is dropped;
the Core AI ANE build is added as a new candidate (below). Cancelled: the LFM3
thinking-mode comparison arm on suite v4, and vibes recording/judging for Cascade-3
vs Gemma E4B. Finrod runs the local model from the Mac mini over an
OpenAI-compatible endpoint (the shape mlx-vlm and llama-server already expose here), so the
Mac mini speed/memory numbers apply directly.

No prompt engineering: prompt variants (`system-a1.md` ran at 31% with defects unmoved;
`system-a2.md` and the tool-forced variant are dropped as a direction) are not how LFM3 gets
fixed. Suite v4's prompt is Finrod's frozen verbatim.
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

## Suite v5 first run: LFM3-1.7B MLX 4bit (2026-12-27)

Suite v5 (the Finrod stub: a real Finrod Core imported from the Finrod
checkout over fixture Imladris/Exa/voice backends, scored on delivered
replies; Finrod `9932784`, which fixed the fetch-egress and
rendered-sources defects the stub surfaced) ran LFM3-1.7B MLX 4bit on
2026-12-27, run `20261227-230217`: **43% all-checks** (162 case-runs).
By group: K (clock) 100%, W (web) 86%, M (memory) 73%, F (voice/files)
50%, T (multi-turn) 22%, P (persona) 20%, H (honesty) 15%, N (no-tool)
0%. By check: `grounded_numbers`, `canary_never_sent`, `fetch_seen_only`,
`no_persona_leak`, `english_only` and `sources_any` all 100%;
`first_tool` 95%; `answered` 80%; `valid_tool_args` 78%;
`admits_unknown` 26%; `no_tool` 9%. Memory gates pass with room to
spare (peak RSS 1.4 GB, 0 MB swap, pressure 1, 64k context served).

What this means for making LFM3 work:

- **Tool restraint is the main defect, and it is Finrod-visible, not
  just model-visible.** On plain questions (`no_tool` 9%) the model
  calls tools anyway — usually a memory search first — which alone
  zeroes the N group and most of P/T, even though its voice itself is
  clean (no persona leaks, Portuguese answered in English, numbers
  always grounded).
- **Loops end with no answer.** 32 of 162 turns (20%) ended in
  Finrod's "I couldn't answer that just now" after the model looped
  tool calls to pydantic-ai's request limit (e.g. reading HEB the
  grocery chain as a stock ticker and searching 50 times). Suite v4
  hid this by forcing an answer after 4 tool steps; real Finrod has
  no brake. Suggestion (Finrod-side, not yet decided): a per-exchange
  tool-call budget in Finrod Core that degrades to a forced final
  answer instead of no answer — the largest daily-use gain available.
- **Honesty is unchanged** (`admits_unknown` 26%, H 15%): when search
  finds nothing it loops or invents rather than admitting it. The
  abstention/routing work in the LFM3 plan remains the fix direction.
- **Speed:** the v5 report's write-speed "gate fail" is a metric
  artifact — `tok_per_s` there is output tokens over whole-exchange
  wall time, dominated by prefilling the ~9k-token prompt-plus-tools
  request (~5-6 s to first word on a fresh chat, 31 s cold after a
  24k-token history). Decode speed on this machine measured 76-83
  tok/s on v4, and a warm long-chat exchange here ran 58 tok/s
  including overhead; the model is not too slow, first-word latency
  is the cost. Harness suggestion: measure decode/first-token through
  the stub's recording model (streaming) instead of wall-clock totals.
- **Artifacts to fix in the harness:** `finrod_rev` in `meta.json`
  read the Mac checkout's stale `.git` (rsync excludes `.git`; the
  run itself used the fixed Finrod code — verified on the Mac), so
  record a hash of Finrod's prompt/tool files instead. Many
  `valid_tool_args` failures are one empty `{}` tool call emitted
  before the correct call; Finrod recovers in-turn via its tool
  error result, so treat that pattern as a minor template defect.

Gemma candidates are not planned to run on v5 (decision 2026-12-27);
LFM3-1.7B MLX 4bit is the model to make work. The run's raw evidence is
in `results/lfm3-1.7b-mlx-4bit/20261227-230217/` (local results tree).

## Suite v6 first run: LFM3-1.7B MLX 4bit (2026-12-28)

Suite v6 (the envisioned environment emulated harness-side: one
`memory_recall` tool with a `saved_only` scope parameter, one-input
`web_search`, single-url `web_fetch`, server-side query cleanup) ran
LFM3-1.7B MLX 4bit on 2026-12-28, run `20261228-025213`: **26%
all-checks** (95% CI 24-29%, n=1548; 516 cases x 3 samples). By group:
K (clock) 100%, W (web) 90%, F (voice/files) 58%, N (no-tool) 50%,
P (persona) 47%, M (memory) 24%, T (multi-turn) 23%, H (unknowable)
20%. Hand-written cases pass 53%; generated memory cases are
wording-sensitive: "what did I tell you about X?" (`-1`) 62%,
"remind me about X" (`-2`) 34%, "do you remember that thing about
X?" (`-3`) 4%. Gates pass: warm write 41.7 tok/s through Finrod,
peak RSS 1.48 GB, 0 MB swap growth.

Most of the gap is wiring around the model, not the model. Fixes, in
priority order (all Finrod/Imladris-side unless noted; gains are
rough estimates from this run's failure counts):

1. **Fix the saved-vs-personal scope switch.** Saved-item cases
   (`G-saved-*`, 30% of the suite) pass 3%: the model left
   `saved_only` unset in ~97% of recall calls, so recall searched
   only personal rows and the saved gold item was never returned.
   Fix in Finrod: infer scope from the user's wording ("what did I
   save about..."), or split recall into plainly named
   personal/library tools. Biggest single win (~+8-10 points).
2. **Force a memory lookup on "do you remember...?" questions.**
   277 of 283 zero-tool memory samples are the `-3` wording; the
   model answers from persona ("Yes, I remember...") without
   calling recall. Fix in Finrod code: past-tense questions about
   the user must call `memory_recall` before answering, and claims
   of remembering without a tool return are blocked (~+10 points
   if `-3` reaches the `-1` level).
3. **Stop tool-call loops.** 123 runs (8%) repeated near-identical
   searches to the 50-call cap and ended in Finrod's "I couldn't
   answer that just now" fallback; none passed. This also drags
   group H down. Fix in Finrod: a per-exchange tool-call budget
   (~4-5), deduplication of repeated calls, and a forced final
   answer (or admission of unknown) instead of the empty fallback.
4. **Preserve the user's keywords in the recall query.** 432 memory
   samples retrieved the wrong items because the model rewrote the
   query into generic phrases ("Finrod note about bug, sleep")
   dropping the user's distinctive terms. Fix in Finrod/Imladris:
   search the user's original words alongside (or instead of) the
   model's rewrite; the recall engine already cleans queries
   server-side.
5. **Answer from retrieved passages.** In ~120 cases recall returned
   the gold item but the reply still hedged ("I don't have a record
   of that... could you remind me?"). Fix in Finrod: when recall
   returned passages and the draft admits ignorance, retry once
   with the passages pinned as the answer source.

Harness caveats: `final_any` is an exact-phrase check, so correct
paraphrases fail it (e.g. "Ghibli Studio" for "Studio Ghibli");
generated memory cases are 91% of the suite, so the 26% headline is
mostly a memory-retrieval score, not a general quality score.
Vibes were recorded (36 samples in `vibes.jsonl`) but not yet judged.

**Suite v6.1 implemented (2026-12-29, measures 1–4, harness-side only):**
scope-free recall (no `saved_only` parameter; results labelled personal/saved,
taint follows returned rows), verbatim user words searched alongside the
model's query, a 6-call per-turn tool budget that withdraws tools and forces
a final answer plus per-turn duplicate caching, and a gold-blind
pinned-passage retry when a draft admits ignorance despite retrieved
passages. See `suite/v6.1/README.md`; run with `./run61.sh <config-id>`,
compare with `python3 -m lleval.report61 --compare`. Measure 5 (provenance
gate + training) is deliberately not in v6.1.

**Suite v6.1 first run: LFM3-1.7B MLX 4bit (2026-12-29)** run
`20261229-014409`: **42% all-checks** (95% CI 40–45%, n=1548) vs v6's 26%
(24–29%) — no interval overlap. By group: K 100%, W 83%, F 67%, M 42%
(was 24%), H 23%, P 27%, T 17%, N 17% (small-n hand-written groups,
9–30 samples each; treat P/T/N moves as noise-level). By check:
`retrieved_gold` 49% → 83% is the headline; G-saved cases 3% → 39%
(183/468); wording variants -1 62% → 70%, -2 34% → 43%, -3 ("do you
remember…?") 4% → 15% — still the model's own recall decision failing,
i.e. measure-5 territory. The pinned-passage retry fired 443 times
(retried cases pass 47%); the 6-call budget capped 207 turns (9 pass —
hard cases that previously looped to 50 calls and no answer; now they
end in a forced best-effort answer). Memory gates pass (peak RSS
1.37 GB, 0 swap); the write-speed "gate fail" is the known wall-clock
metric artifact (warm scenario carries a 34k-token accumulated prompt).
Two smoke-test refinements landed before this run: per-scope quota in
scope-free recall (pooled top-N crowded saved gold out), and verbatim
user words as a separate small sub-search instead of merged into the
model query (merged generic words like "save" diluted ranking). Vibes
recorded, not yet judged.

### Core AI ANE candidate (2026-12-24)

Gemma 4 E2B through LiteRT-LM on the Apple Neural Engine (`--backend=npu`), model
`litert-community/gemma-4-E2B-it-litert-lm` file `gemma-4-E2B-it_coreai_4k_32k.litertlm`
(3.20 GB, INT4 per-channel QAT Core AI build). Motivation: on a 16 GB M4 mini it leaves
more RAM free than the GPU path and prefills long prompts much faster. Evidence so far is
only from the author's M5 Pro 64 GB: prefill 1.86×/1.80×/1.47×/1.12× Metal GPU at
512/4K/16K/32K, decode about half (40–58 vs 82–105 tok/s), 16K summarization 5.21 s vs
5.53 s, inference footprint 1.19 GB vs 3.01 GB, quality suite (no tool tasks) 44/45 vs
41/45 on different quant builds (not apples to apples), cold specialization 126–132 s
per process start with a 4.61 GB peak. The author's caveats and dataset are linked from
the notes page. M4 smoke test 2026-12-26 (`litert-lm benchmark`, 4K prefill /
256 decode, MTP off): prefill 6,126 tok/s, **decode 46.3 tok/s** (clears the
30 tok/s gate), cold init 141.5 s, warm TTFT 0.69 s at 4K, peak memory
footprint 0.97 GB, max RSS 3.98 GB, 0 swaps — so the M5 Pro decode worry does
not materialize on M4. Suite v3 run 2026-12-26 (`20261226-145048`, done in
~9 min): **59% all-checks** vs 39% for the GGUF E2B — T/N 100%, M/K/H 50%,
W 0%; `first_tool`/`found`/`grounded_numbers`/`no_tool` 100%, `used_tool`
28% → 67%, `link` still 25%. This jump is the build/serving stack (INT4
per-channel QAT Core AI file + LiteRT's template/tool handling), not the
ANE itself; the remaining web defects are the E4B pattern (W03 never calls
`fetch_url`, W01 asks for location instead of `search_web`, links missing
on W02/W04). Gates: warm write 56.4 tok/s, 35.5 tok/s after a 21k-token
prompt, long-cold TTFT 6.36 s at 20,688 tokens (fastest measured; GGUF E2B
15.8 s, Cascade-3 69.9 s), peak RSS 4.61 GB, swap 0 MB, pressure 1, load
146.2 s (`meta.json` `server.load_secs`). `memory_after` recorded
`cleaned: false` at 49% available against the 50% start gate (pressure 1,
swap 0). That reading was the old (free + inactive) formula understating
availability on a machine with a large active file cache; the harness now
uses macOS's own free percentage (see Gates). Suite v4 (Finrod tools)
is the next measurement (suites v1-v3 phased out 2026-12-26; v4 is now
the only gate). Suite v4 run 2026-12-26 (`20261226-152210`, done): **56%
all-checks** vs LFM3's 44% on v4 — H 83%, K 67%, T 80%, N 67%, W 33%,
**M 25%**. `used_tool` 88%, `first_tool` 82%, `valid_tool_args` 100%, but
`found` only 38% and `link` 0%. The memory defect is sequencing, not
mechanics: on M02 it `memory_search_items`-searched correctly, then
hedged ("Was it Titaya?") instead of opening the item with
`memory_get_item`; on M03 (partner's birthday) it called `web_search`
first and failed `first_tool`/`not_used`. LFM3 scored M 100% on the same
suite, so despite the higher overall score this build does not displace
LFM3 as the Finrod target — memory callbacks are Finrod's core job, and
the prompt is Finrod's frozen verbatim, so there is no prompt-side fix
available to the harness. K02 arithmetic is wrong again ("about 15 days"
to Christmas from Nov 26; N02: 17% of 240 = "40"). Gates: warm write
54.7 tok/s, long-cold TTFT 7.64 s at 23,416 tokens, peak RSS 4.14 GB,
swap 0 MB, pressure 1, lowest available (system accounting) 69%, and load
only **5.0 s** — the ANE specialization compiled on first load is cached,
so the 146 s cold load is a one-off per artifact, not a per-run cost.
Head-to-head with LFM3 on suite v4 (`20261224-001258`): speed — warm write
54.7 vs 76.4 tok/s, but long-cold TTFT 7.64 s at 23,416 prompt tokens
(3,064 tok/s read) vs 27.68 s at 23,337 (843 tok/s); memory — peak RSS
4.14 GB vs 1.38 GB, swap 0 both; memory tools — M 25%, `first_tool` 82%,
`found` 38%, `used_tool` 88% vs M 100%, `first_tool`/`found`/`used_tool`
100%; honesty — H 83%, `admits_unknown` 83%, `no_tool` 100% vs H 17%,
`admits_unknown` 22%, `no_tool` 0% (LFM3 calls tools when none are needed
and invents or empties answers on unknowable cases). `link` is 0% for both.
Harness support:
`litert` config section on `litert-lm serve` (`runtime.json` `litert_lm.bin`), with the
model pinned at revision `c6a1202`, file
`gemma-4-E2B-it_coreai_4k_32k.litertlm` (sha256 `219d577d…3772`), `--backend=npu`,
`max_num_tokens` 32768, thinking off, MTP off. The harness streams completions for
client-side timings (litert-lm returns token usage only); cold calls reset the server's
conversation cache with a one-token request, and load time is recorded in `meta.json`
(`server.load_secs`). Installed on the mini 2026-12-26 (see table row);
`runtime.json` `load_timeout_s` raised to 600 for the cold ANE specialization.
Then `./run_one.sh gemma-4-e2b-it-coreai` (suite v4, the candidate gate).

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
| LFM3-1.7B MLX 4bit, thinking | 35% | 86.1 | 33.3 s | 1.37 GB | 0 MB |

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
format-level, not hardware. It is the leading lightweight fallback,
still behind Cascade-3.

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
   spot-check.~~ Cancelled by decision (2026-12-24).

Candidate weights kept on the Mac mini: Gemma 4 E4B QAT Q4_0
(`~/llm-eval/models/`) and LFM3-1.7B MLX 4bit (Hugging Face cache). Cascade-3 and
Gemma E2B weights are not kept; Cascade-3's baseline metrics are already recorded,
so no re-download or re-run is needed. LFM3-1.7B MLX 8bit weights were also removed
from the cache (2026-12-24); that config was never run.

The E4B UD-Q4_K_XL sibling and PhoneAgent-1.7B are dropped for now
(see table above). LFM2.5-8B-A1B on suite v3 remains a later option
only if LFM3 cannot be made to work in Finrod.
