# Local LLM evaluation

This repository picks a local chat model for Finrod on a 16 GB Mac mini.
Each candidate runs through automatic checks in [`harness/`](harness/),
and the raw evidence lands in [`results/`](results/).

The candidate ledger, with the size limits, every verdict, and the current
baseline, is [`harness/CANDIDATES.md`](harness/CANDIDATES.md). Technical
details live there and in the suite guides under `harness/suite/`, not here.

## Current state

Three candidates compared on suite v3:

| Model | All-checks | Standing |
|---|---:|---|
| Cascade-3 30B A3B LayerFit-Q2_0 | 65% | **Baseline.** Strongest tool behavior; weak on source links and on answering when search finds nothing. |
| Gemma 4 E4B QAT Q4_0 | 53% (59% tool-forced prompt) | Lightweight fallback: passes every speed/memory rule, calls tools, but web group still 0% on missing links. |
| Gemma 4 E2B QAT UD-Q4_K_XL | 39% | Fast and light, but rarely calls tools. |
| LFM3-1.7B MLX 4bit | 31-35% | Fastest and lightest, but calls tools unnecessarily and never admits it does not know. |
| LFM3-1.7B MLX 4bit, thinking | 35% | Fixes no-tool restraint (`no_tool` 89%) but breaks multi-step search (8%); same net score, ~3.7x median case time. The one-space tool-turn workaround (llama.cpp#34360) was also tried and dropped: 27%, no loop reproduced on MLX. |

First suite-v4 run for LFM3 (2026-12-24, see CANDIDATES.md): 44%
all-checks — memory tools 100%, clock 89%, but no-tool restraint 0% and
honesty 17%, the same defects as on v3.

Cascade-3 is the baseline; LFM3-1.7B is the target to make work as
Finrod's local chatbot on the Mac mini (OpenAI-compatible endpoint).
No prompt engineering: the next run is LFM3 on suite v4, Finrod-shaped
tools under Finrod's frozen prompt, then vibes judging for Cascade-3
vs Gemma E4B (see CANDIDATES.md, "Direction"). The Gemma E4B Unsloth
sibling is deprioritised (same model, near-identical quant).

Suite v3 is the gate for new candidates; suite v4 gates the Finrod
target. Suites v1 and v2 are superseded and kept only so old runs can
be re-scored.

Model weights and secrets stay out of git.
