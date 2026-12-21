# Local LLM evaluation

This repository picks a local chat model for Finrod on a 16 GB Mac mini.
Each candidate runs through automatic checks in [`harness/`](harness/),
and the raw evidence lands in [`results/`](results/).

The candidate ledger, with the size limits, every verdict, and the current
baseline, is [`harness/CANDIDATES.md`](harness/CANDIDATES.md). Technical
details live there and in the suite guides under `harness/suite/`, not here.

Suite v3 is the gate for new candidates. Suites v1 and v2 are superseded
and kept only so old runs can be re-scored.

Model weights and secrets stay out of git.
