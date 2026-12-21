# Local LLM evaluation

Find a local chat model for Finrod on a Mac mini (Apple M4, 16 GB unified
memory, one request at a time). [`harness/`](harness/) runs each candidate
through objective checks, then records the raw evidence in `results/`.
[`harness/CANDIDATES.md`](harness/CANDIDATES.md) is the candidate ledger: the
size limits, every verdict, and the next candidates.

## Current state (suite v3, 2026-12-21)

Suite v3 is the gate. It uses neutral tools (`search_web`, `fetch_url`,
`memory_search`, `get_datetime`), not Finrod's Imladris SQL tools.
See [`harness/suite/v3/README.md`](harness/suite/v3/README.md).

| Model | All-checks | Write tok/s | Peak RSS | Swap growth | Main defect |
|---|---:|---:|---:|---:|---|
| Cascade-3 30B A3B LayerFit-Q2_0 | 65% | 37.7 | 9.83 GB | 0 MB (tuned) | Missing source links; answers when search finds nothing |
| Gemma 4 E2B QAT UD-Q4_K_XL | 39% | 59.8 | 3.43 GB | 0 MB | Does not call tools (`used_tool` 28%) |
| LFM3-1.7B MLX 4bit | 31-35% | 82.4 | 1.37 GB | 0 MB | Never admits it does not know; calls tools on plain questions |

**Cascade-3 is the baseline.** It passes all four rules (no swap growth,
writing at 15 tok/s or more, warm TTFT within 3 s, after-search TTFT within
15 s) only with its tuned llama.cpp flags in its config:
`--no-repack -cram 0 --ctx-checkpoints 4`.

Next candidates, in order: Gemma 4 E4B-it QAT Q4_0 (Google), its Unsloth
UD-Q4_K_XL sibling, then BRaia-4B-v9 Q4_K_M. See `harness/CANDIDATES.md`.

In blind vibes judging (conversation quality), Gemma E2B beat LFM3-1.7B
24 pairs to 7, with 5 split. Raw scoring:
`results/vibes/lfm3-vs-gemma-20261219/report.md`.

## Run a candidate

Runs happen on the Mac mini over SSH (`MAC=joao@mac-mini` by default in
`harness/run.sh`). The Mac needs Homebrew `llama-server` and a Python
environment with mlx-vlm 0.8.4 at `~/llm-eval/mlx-vlm-0.8.4/bin/python`.
Settings live in `harness/runtime.json`. Weights download to
`~/llm-eval/models/` and are never deleted by the harness.

Run one candidate end to end (queue on the Mac, wait, fetch results, print
the report):

```bash
cd harness
./run_one.sh CONFIG_ID
./run_one.sh CONFIG_ID --samples 1   # quick run
./run_one.sh CONFIG_ID --vibes       # also record the vibes cases
```

`--vibes` is off by default because it costs generation time. Extra flags
after the config ID go to `lleval.collect` (for example `--samples`,
`--suite v2`).

Other queue controls, from `harness/`:

```bash
./run.sh queue CONFIG_ID...   # download and run each config, in order
./run.sh wait [max-minutes]   # poll the queue until it ends or stalls
./run.sh status               # latest run status and log tail
./run.sh fetch                # copy Mac results into ../results/
./run.sh stop                 # stop the queue (cleanup takes about 90 s)
```

Re-run the report from a fetched run directory. The report re-scores the
saved transcripts, so a fixed check applies to old runs:

```bash
cd harness
python3 -m lleval.report ../results/CONFIG_ID/RUN_DIR
python3 -m lleval.report --compare   # writes one results/COMPARISON-<suite>.md per suite
```

Add a candidate as `harness/configs/<config-id>.json`. MLX configs:

```bash
cd harness
python3 -m lleval.make_config REPO --like configs/lfm3-1.7b-mlx-4bit.json
```

For GGUF configs, copy an existing GGUF config and edit the `gguf` block
(URL, file, repo, sha256, bytes), then check the model against the size
limits in `harness/CANDIDATES.md` before you download it.

## Suites

| Suite | Question it answers |
|---|---|
| v3 (default) | Can the model call plain tools and follow their results? See [`harness/suite/v3/README.md`](harness/suite/v3/README.md). |
| v2 | Can the model drive Finrod's own tools, including Imladris SQL? Integration test for a winner, not a first gate. See [`harness/suite/v2/README.md`](harness/suite/v2/README.md). |
| v1 | Superseded. Kept for old run data only. |

Vibes are separate from the suites. Record them with `--vibes`, then judge
two runs blind and pairwise with `lleval.vibes` (build packets, score two
judges, optionally make a human check file). Commands are in
`harness/suite/v3/README.md`.

## Use a model locally in OpenCode

Start `llama-server` (or the MLX server) with the config's model file and
server args, on any port. Set the config ID as the server alias. Then point
OpenCode at the server:

```bash
llama-server --model MODEL.gguf --alias CONFIG_ID --jinja \
  -np 1 --flash-attn on --host 127.0.0.1 --port 8080
curl -s http://127.0.0.1:8080/v1/models
```

In `~/.config/opencode/opencode.jsonc`, add an OpenAI-compatible provider
with `baseURL` `http://127.0.0.1:8080/v1` and a model whose key is the
server alias from `/v1/models`, with `limit.context` set to the config's
`ctx_size`. Restart OpenCode and select the model with `/models`.
If the model list is empty, the server is not ready. If the model is not
found, the config key does not match the server alias.

## Repository layout

| Path | Purpose |
|---|---|
| `harness/configs/` | One JSON per candidate: source, backend, sampling, server args |
| `harness/lleval/` | Collect, report, vibes judging, config generator |
| `harness/suite/` | Test cases and fixtures, by suite version |
| `harness/mac/` | Queue, watchdog, and cleanup scripts for the Mac mini |
| `harness/CANDIDATES.md` | Size limits, candidate verdicts, next candidates |
| `results/<config-id>/<run>/` | Per-run evidence: `cases.jsonl`, `status.json`, `meta.json`, `report.md`, `memory.csv`, `server.log` |
| `scripts/`, `benchmarks/`, `tests/` | Older throughput and MT-Bench lanes. See below. |

## Older lanes

`scripts/` holds the earlier lanes. They still run, but they are not the
candidate gate:

- `scripts/throughput_context_search.py`: family search with a 50 tok/s
  gate at 32K or more context (`--dry-run` to preview).
- `scripts/mt_bench_answers.py` and `scripts/mt_bench_batch_judge.py`:
  MT-Bench answers judged through OpenRouter (`OPENROUTER_API_KEY`, paid).
- `scripts/ornith_orchestrator.py`: staged Ornith funnel. Without
  `--keep-losers` it deletes rejected weights from the local cache.
- `chat.py` and `bench.py`: the old MLX chat client with Exa search.
  Needs `EXA_API_KEY`. Run with `uv run chat.py`.

## Verification

```bash
uv run --project . python -m unittest discover -s tests
bash tests/lfm-qad-benchmark-test.sh
cd harness && python3 -m unittest discover -s tests
ruff format --check . && ruff check . && ty check   # if installed
```

Model weights, `.env`, and generated local data stay out of git (see
`.gitignore`). Results under `results/` are committed evidence; do not
commit secrets or private paths in reports.