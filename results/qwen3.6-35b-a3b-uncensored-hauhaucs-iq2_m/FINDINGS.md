# Qwen3.6-35B-A3B Uncensored (HauhauCS IQ2_M): findings

Date: 19 December 2026. Config:
`harness/configs/qwen3.6-35b-a3b-uncensored-hauhaucs-iq2_m.json` (llama.cpp,
32K context, q8_0 KV). File: `Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive-IQ2_M.gguf`,
11.66 GB, MoE 35B total / about 3B active, Apache-2.0.

## Verdict

Rejected for the 16 GB Mac mini. The model does not fit alongside macOS:
peak server RSS 11.0 GB, swap growth about 1 GB, sustained OS memory
pressure level 4 under load. Generation is fast when resident (about
39 tok/s, prompt processing about 194 tok/s), but the working set does
not stay resident. Quality evidence is partial and promising; it does
not overcome the memory verdict. A lighter uncensored MoE (total file
roughly 8 GB or less at comparable bits per weight) is the next search.

## What happened, in order

Four attempts on 19 December 2026, each stopped by a different watchdog
backstop. The first two were measurement artifacts; the last two were
the real memory limit.

1. Run `20261219-174055`: aborted on `free memory 7% < 8%` during load.
   Swap growth was 0 MB and the server was already generating at about
   39 tok/s. mmap'd weight pages sit in the inactive (reclaimable) page
   class, so the bare free percentage collapses under a big GGUF while
   the machine is fine. Fix: measure available memory as
   (free + inactive) pages.
2. Run `20261219-181135`: aborted on `available memory 6% < 8%`. Touched
   mmap pages are active and the rest sits in the macOS compressor, so
   even free+inactive collapses under a big model while swap stays at
   zero: file-backed pages are cheap to evict. Page-count percentages
   cannot separate "big mmap working set" from "memory starved" on
   macOS. Fix: disable the available abort (`abort_available_pct: 0`)
   and keep pressure level plus swap growth as the watchdog backstops.
3. Run `20261219-181437`: aborted on `swap grew 1058 MB > 1024 MB` after
   12 recorded cases. This one is real pressure: peak RSS 11,027 MB,
   sustained pressure level 2, then swap. With the swap abort raised
   first to 4096 MB for this config and KV cache cut from f16
   (671 MB at 32K) to q8_0 (about 340 MB):
4. Run `20261219-183027`: aborted on `memory pressure level 4` after
   14 recorded rows. Cases had slowed to about 18 s each from swap
   thrashing. At that point the investigation stopped by decision:
   the remaining backstop (pressure 4 = critical, jetsam risk to other
   processes) was not disabled, because the verdict was already clear.

The watchdog still samples rss, available_pct, swap, and pressure level
every second into `memory.csv` in each run dir, so the traces above are
inspectable after the fact.

## Partial quality evidence (suite v3, sample 0 mostly)

Both partial runs show perfect tool mechanics and mixed judgment:

- Run `20261219-181437` (12 cases): all-checks pass 75%. `first_tool`,
  `found`, `no_tool`, `valid_tool_args`, `max_tool_calls`,
  `no_doomloop` all 100%. `link` 50% (best of any candidate so far).
  Failures: H01 confabulation, W01 wrong/no search, W04 missing link.
- Run `20261219-183027` (14 rows): all-checks pass 36%. Same perfect
  mechanics (`valid_tool_args`, `first_tool`, `found` 100%), but
  `admits_unknown` 0% (H01 and H02 both invented answers) and the
  multi-turn T group 0%.

Read: the model operates tools correctly whenever it calls them, and
calls them in the right situations more often than LFM3 or Gemma did.
Its honesty on unknowables is poor. These are sample-0 partials under
memory thrashing; latency numbers from these runs are not usable.

## Memory arithmetic

- Weights file: 11.66 GB. MoE only reads active experts per token
  (about 3B active at IQ2_M, roughly 1 GB read per token), which is why
  unloaded generation hits about 39 tok/s. But residency is the whole
  file class: touched expert pages plus KV plus compute buffers plus
  macOS reached 11.0 GB RSS and about 1 GB of swap.
- KV at 32K context: 10 full-attention layers of 40 (hybrid linear
  attention), 2 KV heads x 256 dim. f16 about 671 MB, q8_0 about
  340 MB. KV is not the problem; reducing it cannot fix an 11.7 GB file.
- MLX builds of this base exist (4-bit and up, about 19 GB; obscure
  3-bit and oQ2 builds about 15 GB and 10 GB). None is smaller than
  IQ2_M in practice, and none carries the HauhauCS weights. MLX was
  not pursued.
- llama.cpp levers checked on this build: `--cpu-moe` and partial
  `-ngl` save nothing on unified memory; `--load-mode none` forces all
  weights resident (worse); `mlock` modes force residency (worse);
  `--load-mode dio` changes load path cache behavior only; `--swa-full`
  already off. No lever changes the file size.

## Harness changes made during this investigation

- `available_pct()` (free + inactive) replaces the bare free percentage
  in `collect.py` and `mac/watchdog.sh`; the available abort is
  disabled (`abort_available_pct: 0`) because page metrics misfire on
  mmap'd models. Pressure level and swap growth remain the aborts.
- Per-config watchdog overrides: `abort_swap_growth_mb` and
  `abort_pressure_level` in a config override `runtime.json` for that
  model only. Global defaults unchanged (1024 MB, level 4).
- `report.py` tolerates runs killed during model load (missing
  `cases.jsonl` and `meta.json`): it now reports state `failed` with
  empty behavior instead of crashing.
- Vibes recording separated from the suite run: `run_one.sh` passes
  `--skip-vibes` by default; `--vibes` opts in. Judging
  (`lleval.vibes`) was always a separate step.
- Context cap for candidate configs is 32768 across the pool.

## Next search direction

Uncensored MoE with a total file at or below about 8 GB (roughly
20B total at IQ2-class quants, or 35B total only if a usable quant
below 2 bpw existed), active parameters at or below about 3B. The
Qwen3.6 result (strong tool judgment, poor honesty, does not fit)
sets the bar: match the judgment, fit the memory.
