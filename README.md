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
| Gemma 4 E2B QAT UD-Q4_K_XL | 39% | Fast and light, but rarely calls tools. |
| LFM3-1.7B MLX 4bit | 31-35% | Fastest and lightest, but calls tools unnecessarily and never admits it does not know. |

Next to test, in order:

1. Gemma 4 E4B-it QAT Q4_0 (Google)
2. Gemma 4 E4B-it UD-Q4_K_XL (Unsloth), only if the QAT arm moves

Suite v3 is the gate for new candidates. Suites v1 and v2 are superseded
and kept only so old runs can be re-scored.

Model weights and secrets stay out of git.
