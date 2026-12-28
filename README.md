# Local LLM evaluation

This repository picks a local chat model for Finrod on a 16 GB Mac mini.
Each candidate runs through automatic checks in [`harness/`](harness/),
and the raw evidence lands in [`results/`](results/).

The candidate ledger, with the gates (fits in the 16 GB memory, writing
speed at least 30 tok/s), every verdict, and the current direction, is
[`harness/CANDIDATES.md`](harness/CANDIDATES.md). Technical
details live there and in the suite guides under `harness/suite/`, not here.

## Current state

Three candidates compared on suite v3:

| Model | All-checks | Standing |
|---|---:|---|
| LFM3-1.7B MLX 4bit | 31-35% (v3); 44% (v4) | **Target.** The chosen model to make work as Finrod's local chatbot: fastest and lightest, memory tools work end to end on v4, but it calls tools unnecessarily and never admits it does not know. |
| Gemma 4 E4B QAT Q4_0 | 53% (59% tool-forced prompt) | Fallback, weights kept. Passes every speed/memory rule, calls tools, but web group still 0% on missing links. |
| Cascade-3 30B A3B LayerFit-Q2_0 | 65% | **Baseline.** Strongest tool behavior; weak on source links and on answering when search finds nothing. |
| Gemma 4 E2B QAT UD-Q4_K_XL | 39% | Dropped by decision (2026-12-24); no E2B weights on the Mac mini. |
| Gemma 4 E2B Core AI ANE (`gemma-4-e2b-it-coreai`) | 56% (v4) | LiteRT-LM/ANE build: both gates pass on the M4 (55 tok/s warm, 7.6 s long-cold TTFT, 4.14 GB peak RSS, 5 s warm load, no swap). Beats LFM3's 44% overall on v4 but memory group only 25% vs 100% — does not displace LFM3 as Finrod target. |
| LFM3-1.7B MLX 4bit, thinking | 35% | Fixes no-tool restraint (`no_tool` 89%) but breaks multi-step search (8%); same net score, ~3.7x median case time. The one-space tool-turn workaround (llama.cpp#34360) was also tried and dropped: 27%, no loop reproduced on MLX. |

First suite-v4 run for LFM3 (2026-12-24, see CANDIDATES.md): 44%
all-checks — memory tools 100%, clock 89%, but no-tool restraint 0% and
honesty 17%, the same defects as on v3.

Cascade-3 is the baseline. LFM3-1.7B is the chosen model to make work
as Finrod's local chatbot on the Mac mini (OpenAI-compatible
endpoint) — good enough in daily chat is the goal, not beating the
baseline's 65% on suite v3; Gemma 4 E4B is the lightweight fallback.
No other model runs are queued: no LFM3 thinking-mode arm on v4, and
no Cascade-3 vs Gemma vibes judging — both cancelled by decision
(2026-12-24). The remaining LFM3 defects (tool restraint, admitting
nothing was found) are Finrod-side work — rule enforcement in Finrod
code, not prompt engineering (see CANDIDATES.md, "Direction").
Candidate weights kept on the Mac mini: LFM3-1.7B MLX 4bit and Gemma
4 E4B QAT Q4_0. Cascade-3 and the Gemma E2B GGUF weights are not kept; the
baseline's recorded metrics stand as-is, with no re-run needed. The Core AI
E2B candidate is not downloaded yet. The Gemma E4B Unsloth sibling is
deprioritised (same model, near-identical quant).

The target is LFM3-1.7B MLX 4bit — making it work well enough as
Finrod's local chatbot is the goal; Gemma candidates are not planned
to run further. Suite v5 is the gate: a real Finrod Core (its current prompt, tools and
trust rules, imported not copied) over fixture backends, scored on the
replies Finrod would deliver — see `harness/suite/v5/README.md`. Suite
v4 (frozen copies of the old Finrod) is historical, like v1–v3; old runs
keep their recorded checks and `report.md` files.

Model weights and secrets stay out of git.
