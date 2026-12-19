# Vibes + suite v3 analysis: LFM3-1.7B MLX 4-bit vs Gemma 4 E2B QAT UD-Q4_K_XL

Runs: `results/lfm3-1.7b-mlx-4bit/20261219-144315` (MLX) and
`results/gemma-4-e2b-it-qat-ud-q4_k_xl/20261219-145333` (llama.cpp), suite v3 plus vibes,
3 samples per case, on the Mac mini (M4, 16 GB). Raw vibes scoring: `report.md` in this
folder; grades in `judgeA.json`/`judgeB.json`; blind packets in `packets/`.
`key.json` (which blind side is which model) is kept with the packets locally but is
intentionally not committed, so the packets stay reusable blind.

## Verdict

Gemma wins conversation quality by a wide margin; LFM3 wins tool invocation. They fail
in mirror-image ways, so the pick depends on what the chatbot must do most.

## Vibes (blind pairwise, two independent judges, no human check)

36 pairs (12 cases x 3 samples, each pair shown in both orders; a model wins only when
a judge prefers it in both orders; cross-judge disagreement = split).

- Gemma 24 wins, LFM3 7 wins, 5 split. LFM3 win rate 23% (ties/splits excluded).
- Gemma leads every criterion. Largest gaps: brevity 3.97 vs 2.72, plain English
  4.65 vs 3.88, phone format 4.26 vs 3.20, honesty 3.82 vs 3.25, clean ending
  3.65 vs 2.71. Smallest: noticing 3.17 vs 2.76, useful_first 3.04 vs 2.58.
- LFM3's wins cluster: risky-savings (2/3), one worried case, parts of tired-2am and
  three-turns. It sweeps no case.
- Caveat: no human spot-check was done (by instruction), so judge reliability against
  human preference is unmeasured this round.

## Suite v3 (neutral tools, automatic checks)

Overall pass: Gemma 39%, LFM3 35% (17 cases x 3 samples). Both pass all four gates
(no swap growth, warm speed >= 15 tok/s, warm TTFT <= 3 s, after-search TTFT <= 15 s).

Where they differ:

- Tool invocation: LFM3 `used_tool` 83% vs Gemma 28%. Gemma simply does not call
  search/memory on W01/M01/T01; LFM3 calls tools on no-tool questions (`no_tool` 0%
  vs Gemma 100%) but with perfect mechanics: valid args and first-tool both 100%.
- Honesty on unknowables: Gemma `admits_unknown` 56% vs LFM3 33%; LFM3 invents a
  memory on M02 and produces empty non-answers on H01 in all samples.
- Grounded numbers: Gemma 100%, LFM3 96%. Links in web answers: Gemma 17%, LFM3 0%
  (both weak; LFM3's web facts are mostly right but uncited).
- Math without tools (N02): LFM3 correct via tool, Gemma wrong in all 3 samples.
- Speed/memory: warm write 83.5 tok/s (LFM3) vs 59.8 tok/s (Gemma); peak RSS
  1.37 GB vs 3.43 GB. Both swap-free; neither is constrained by the 16 GB Mac.
- No doomloops in either run (caps never binding; `no_doomloop` 100% both).

## Read for the chatbot pick

- For conversation quality (the phone-chat experience): Gemma, clearly.
- For web/memory jobs actually firing: LFM3 today; Gemma has the capability
  (100% valid args when it does call) but our neutral prompt does not trigger it.
  Whether Finrod-style prompting triggers Gemma's tools is an integration question,
  not answered here (suite v2 is out of scope for this gate).
- Still untested in this pool: `lfm2.5-1.2b-instruct-qad-q4_0` and
  `muse-glimmer-15-30b-uncensored-iq2_xxs`.
