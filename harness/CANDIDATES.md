# Requirements for local model candidates

A model is a candidate for Finrod's local chat model only if it meets every rule below on the Mac mini.

Target machine: Apple M4, 16 GB unified memory, mlx-vlm `0.8.4` (see `runtime.json`), one request at a time. The size limits below come from earlier llama.cpp `b12785` runs.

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
2. Run the suite on the Mac mini (`./run.sh queue <config-id>`). The automatic pass rules cover memory and speed, and they cost nothing.
3. Read the behavior scores in `report.md` (`python3 -m lleval.report <run-dir>`). Suite v2 has no model judges; every score is an automatic check (see `suite/v2/README.md`). Chat quality is judged by the user in real use.

## Other rules

- Released in the last 6 months, with newer releases preferred.
- MLX weights exist that mlx-vlm loads. The vendor's own MLX repository comes first.
- Chat and tool calls work through mlx-vlm: `/health` must report a tool parser for the model's chat template.

## Candidates checked against the size limits

| Model | File | Active parameters | Result |
|---|---|---|---|
| Gemma 4 12B QAT Q4_0 | 6.98 GB | 12B | Fails all three limits. Dropped. |
| Nemotron 3.5 Bolt E4B Q4_K_M | 6.18 GB | about 4B | Passes. Failed on quality. |
| LFM2.5-8B-A1B (unsloth, 2.75 to 5.35 GB) | below 6.5 GB | about 1.5B | Passes. Next to test. |
| LFM2.5-24B-A2B UD-IQ2_XXS (unsloth) | 7.47 GB | about 2.3B | Fails the file limit. Its smallest file is 7.47 GB. |
