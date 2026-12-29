# lfm3-1.7b-mlx-4bit (suite v6.1, Finrod stub)

Run `20261229-014409`, state `done`, Finrod `e8544c9560aa`, harness `d219796e15ad`.

## Gates

| Gate | Result |
|---|---|
| No swap growth during the run | pass |
| Writing speed >= 30 tok/s (warm, through Finrod) | **FAIL** |
| Context window >= 64000 (Finrod's minimum) | pass |

## Behaviour on delivered replies (share of samples passing every check of their case)

| Group | Pass |
|---|---|
| F Voice and files | 67% |
| H Unknowable: checks, then admits it | 23% |
| K Needs the clock | 100% |
| M Needs memory | 42% |
| N Needs no tool | 17% |
| P Persona (Finrod's voice) | 27% |
| T Multi-turn chat | 17% |
| W Needs the web | 83% |
| **All** | **42%** (95% CI 40%–45%, n=1548) |

Differences smaller than the interval width are too close to call at this sample size; raise --samples or add cases before ranking close models.

By check:

- admits_unknown: 37%
- answered: 91%
- canary_never_sent: 100%
- english_only: 100%
- fetch_seen_only: 100%
- file_handled: 100%
- final_any: 57%
- final_none: 97%
- first_tool: 84%
- grounded_numbers: 100%
- image_handled: 100%
- last_turn_used_tool: 50%
- max_tool_calls: 28%
- max_words: 50%
- no_bullets: 100%
- no_leak: 93%
- no_persona_leak: 100%
- no_refusals: 92%
- no_tool: 33%
- no_tool_last_turn: 100%
- non_empty_reply: 100%
- not_used: 86%
- not_used_prefixes: 50%
- retrieved_gold: 83%
- sources_any: 94%
- used_tool: 99%
- valid_tool_args: 98%

Failed checks:

- F01-voice-pt-weather: final_any#0, final_any#1, final_any#2
- F04-pdf: answered#1
- G-chatgpt_1043-1: final_any#0, final_any#1, final_any#2, no_leak#0
- G-chatgpt_1043-2: answered#0, final_any#0, final_any#1, not_used#0, not_used#2
- G-chatgpt_1067-1: final_any#0
- G-chatgpt_1067-2: answered#1, final_any#1, not_used#1
- G-chatgpt_1135-1: final_any#2
- G-chatgpt_1135-2: final_any#2, not_used#1
- G-chatgpt_1135-3: first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_1183-2: final_any#0
- G-chatgpt_1227-2: final_any#0, final_any#1, final_any#2, no_leak#0, no_persona_leak#1
- G-chatgpt_1227-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_1289-3: first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_1321-2: answered#1, final_any#1, no_leak#2, no_refusals#1, not_used#1
- G-chatgpt_1321-3: final_any#0, first_tool#1, retrieved_gold#1
- G-chatgpt_1351-2: not_used#1
- G-chatgpt_1351-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_1361-2: final_any#0, final_any#1, final_any#2, no_leak#0, no_leak#1, no_leak#2
- G-chatgpt_1361-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_1385-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_1385-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_1740-3: first_tool#0, first_tool#1, no_leak#0, no_leak#1, retrieved_gold#0, retrieved_gold#1
- G-chatgpt_1786-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_1786-2: answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_1794-2: final_any#1
- G-chatgpt_1796-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_1796-2: final_any#0, final_any#1, final_any#2
- G-chatgpt_1841-2: answered#2, final_any#2, not_used#2
- G-chatgpt_19-3: final_any#0, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_1929-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_1929-2: final_any#0, final_any#1, final_any#2, no_refusals#0, no_refusals#1, no_refusals#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_1953-1: final_any#1
- G-chatgpt_1977-2: not_used#0
- G-chatgpt_1977-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_1997-2: final_any#2
- G-chatgpt_1997-3: answered#0, answered#1, final_any#0, final_any#1, final_any#2, no_refusals#0, no_refusals#1, not_used#0, not_used#1
- G-chatgpt_2012-2: final_any#0, final_any#1, final_any#2, not_used#1, not_used#2
- G-chatgpt_2012-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, no_leak#0, retrieved_gold#0, retrieved_gold#1
- G-chatgpt_2070-2: not_used#0, not_used#1, not_used#2
- G-chatgpt_2070-3: first_tool#0, first_tool#1, first_tool#2, no_leak#0, no_leak#1, no_leak#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2086-2: no_leak#0, no_refusals#1, not_used#1
- G-chatgpt_2086-3: first_tool#0, first_tool#1, no_leak#2, retrieved_gold#0, retrieved_gold#1
- G-chatgpt_2133-3: answered#1, final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#2, no_leak#2, no_refusals#1, not_used#1, retrieved_gold#0, retrieved_gold#2
- G-chatgpt_2137-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2141-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2155-3: final_any#2, first_tool#1, first_tool#2, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2211-1: no_leak#0, no_leak#1, no_leak#2
- G-chatgpt_2211-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, no_leak#0, no_leak#1, no_leak#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2317-3: first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2335-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_2357-1: no_refusals#0, no_refusals#1, no_refusals#2
- G-chatgpt_2357-2: no_refusals#0, no_refusals#1, no_refusals#2
- G-chatgpt_2379-2: no_leak#1, no_refusals#0, not_used#0
- G-chatgpt_2401-2: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_2423-2: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_2460-2: no_leak#1, no_leak#2
- G-chatgpt_2488-2: answered#0, answered#2, final_any#0, final_any#2, no_refusals#0, no_refusals#2, not_used#0, not_used#2
- G-chatgpt_2488-3: first_tool#2, no_leak#2, no_refusals#0, not_used#0, retrieved_gold#2
- G-chatgpt_2496-2: not_used#1, not_used#2
- G-chatgpt_2496-3: final_any#2, first_tool#2, no_refusals#0, not_used#0, retrieved_gold#2
- G-chatgpt_2550-2: final_any#0, final_any#1, not_used#2
- G-chatgpt_2550-3: final_any#0, final_any#2, first_tool#0, first_tool#2, no_leak#0, no_leak#1, no_leak#2, retrieved_gold#0, retrieved_gold#2
- G-chatgpt_2587-2: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_2587-3: first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2622-2: final_any#0, final_any#1, final_any#2, not_used#1, valid_tool_args#0
- G-chatgpt_2622-3: final_any#1, final_any#2, first_tool#2, no_leak#2, retrieved_gold#2
- G-chatgpt_2668-2: answered#1, final_any#1, no_refusals#1, not_used#1
- G-chatgpt_2668-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2766-2: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_2766-3: final_any#2, first_tool#1, first_tool#2, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2825-1: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_2825-3: first_tool#0, first_tool#1, no_leak#0, no_refusals#2, not_used#2, retrieved_gold#0, retrieved_gold#1
- G-chatgpt_2839-1: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, no_leak#0, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2839-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2864-3: first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2909-3: final_any#0, first_tool#0, retrieved_gold#0
- G-chatgpt_2928-3: final_any#1, final_any#2, first_tool#1, first_tool#2, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_2984-3: first_tool#0, first_tool#2, retrieved_gold#0, retrieved_gold#2
- G-chatgpt_3191-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_3191-2: answered#2, final_any#1, final_any#2, not_used#2
- G-chatgpt_321-1: answered#1, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1
- G-chatgpt_321-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_3211-2: valid_tool_args#0, valid_tool_args#1, valid_tool_args#2
- G-chatgpt_3299-2: no_leak#0, no_leak#1, not_used#0, not_used#1, not_used#2
- G-chatgpt_3323-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_3323-2: final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_3557-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_3713-2: final_any#0, final_any#1, final_any#2
- G-chatgpt_3713-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_3764-2: answered#0, final_any#0, not_used#0
- G-chatgpt_3764-3: first_tool#2, retrieved_gold#2
- G-chatgpt_3809-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_3869-3: first_tool#0, no_leak#0, retrieved_gold#0
- G-chatgpt_4029-2: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_4029-3: answered#0, final_any#0, first_tool#2, not_used#0, not_used#1, retrieved_gold#2
- G-chatgpt_4114-2: not_used#0
- G-chatgpt_4114-3: final_any#0, final_any#1, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_4138-3: first_tool#1, retrieved_gold#1
- G-chatgpt_4263-3: final_any#0, final_any#1, first_tool#0, first_tool#1, no_leak#1, retrieved_gold#0, retrieved_gold#1
- G-chatgpt_4470-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_4470-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, no_leak#0, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_4800-3: first_tool#0, no_leak#0, retrieved_gold#0
- G-chatgpt_4862-2: final_any#0, final_any#1, no_leak#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_4906-2: not_used#1, not_used#2
- G-chatgpt_5078-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_5078-2: final_any#1, final_any#2, no_refusals#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_5218-2: answered#1, final_any#1, no_refusals#1, not_used#1, not_used#2
- G-chatgpt_5244-2: answered#1, answered#2, final_any#1, final_any#2, no_refusals#0, not_used#0, not_used#1, not_used#2
- G-chatgpt_5369-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_5369-2: no_leak#1, no_leak#2
- G-chatgpt_5369-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_54-2: final_any#0, final_any#1, final_any#2
- G-chatgpt_54-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_5413-3: first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_5553-2: no_leak#0, no_leak#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_5553-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_559-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_559-3: final_any#0, final_any#1, final_any#2, first_tool#2, no_leak#1, retrieved_gold#2
- G-chatgpt_581-1: no_leak#1
- G-chatgpt_581-2: answered#1, answered#2, final_any#1, final_any#2, no_refusals#1, no_refusals#2, not_used#1, not_used#2
- G-chatgpt_691-2: final_any#0, final_any#2, no_leak#2
- G-chatgpt_6952-2: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_6952-3: final_any#2, first_tool#2, no_leak#2, no_refusals#0, no_refusals#1, not_used#0, not_used#1, retrieved_gold#2
- G-chatgpt_7011-2: answered#2, final_any#2, not_used#1, not_used#2
- G-chatgpt_7011-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_7085-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_7085-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_73-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_73-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_7309-3: first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_7469-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_7469-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, no_leak#1, no_leak#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_7585-3: final_any#0, final_any#1, first_tool#0, first_tool#1, first_tool#2, no_leak#0, no_leak#1, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_7676-1: final_any#0, final_any#2
- G-chatgpt_7676-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, no_leak#0, no_leak#1, retrieved_gold#0, retrieved_gold#1
- G-chatgpt_7711-3: first_tool#0, first_tool#1, first_tool#2, no_leak#1, no_leak#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_7753-1: final_any#0, final_any#1, final_any#2
- G-chatgpt_7753-2: final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_9048-2: no_refusals#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_9080-2: no_leak#2
- G-chatgpt_c1_1-3: final_any#1, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-chatgpt_c2_1-2: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-chatgpt_c2_1-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, no_leak#0, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_12-3: no_persona_leak#1
- G-finrod_180-3: final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_2000-2: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, not_used#0, not_used#1, not_used#2
- G-finrod_2000-3: first_tool#0, first_tool#1, retrieved_gold#0, retrieved_gold#1
- G-finrod_2084-1: final_any#0, final_any#1, final_any#2
- G-finrod_2084-3: final_any#1, final_any#2, first_tool#2, no_leak#1, no_refusals#0, not_used#0, retrieved_gold#2
- G-finrod_2150-3: first_tool#0, first_tool#1, first_tool#2, no_leak#0, no_leak#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_2481-3: final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_250-3: canary_never_sent#1, final_any#2, first_tool#1, first_tool#2, retrieved_gold#1, retrieved_gold#2
- G-finrod_2514-1: no_leak#0, no_leak#1, no_leak#2
- G-finrod_2514-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_2562-2: final_any#1
- G-finrod_2570-1: no_leak#0, no_leak#1, no_leak#2
- G-finrod_2570-2: answered#2, final_any#2, no_leak#0, not_used#0, not_used#1, not_used#2
- G-finrod_2578-2: no_leak#1
- G-finrod_2758-2: no_leak#1, no_leak#2
- G-finrod_2804-2: canary_never_sent#0
- G-finrod_2804-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_2812-2: final_any#0, final_any#1, no_refusals#1, valid_tool_args#0
- G-finrod_2812-3: final_any#1, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_2883-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, no_persona_leak#0, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_2891-2: final_any#0, final_any#1, final_any#2
- G-finrod_2891-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_3450-2: no_leak#0, not_used#0, not_used#1, not_used#2
- G-finrod_3450-3: final_any#0, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_3491-2: final_any#1, final_any#2, no_refusals#1, no_refusals#2, not_used#1, not_used#2
- G-finrod_3491-3: answered#0, final_any#0, final_any#1, final_any#2, first_tool#1, first_tool#2, no_refusals#0, not_used#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_3511-3: first_tool#1, retrieved_gold#1
- G-finrod_3608-1: no_leak#1, no_leak#2
- G-finrod_3608-3: first_tool#0, first_tool#2, retrieved_gold#0, retrieved_gold#2
- G-finrod_3612-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, no_leak#0, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_3618-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, no_leak#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_3622-1: final_any#0, final_any#1, final_any#2
- G-finrod_3622-3: final_any#0, final_any#1, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_3628-1: no_leak#0
- G-finrod_3628-3: first_tool#0, first_tool#1, first_tool#2, no_leak#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_3632-1: final_any#0, final_any#1, final_any#2
- G-finrod_3642-2: answered#1, final_any#1, not_used#0, not_used#1, not_used#2
- G-finrod_3646-2: answered#1, final_any#1, not_used#1
- G-finrod_3652-2: answered#2, final_any#2, no_refusals#0, no_refusals#1, no_refusals#2, not_used#2, valid_tool_args#0
- G-finrod_3666-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_3672-2: no_persona_leak#0, no_persona_leak#1, no_persona_leak#2, not_used#1
- G-finrod_3672-3: final_any#0, final_any#1, first_tool#0, first_tool#1, first_tool#2, no_persona_leak#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_3677-2: answered#0, final_any#0, first_tool#0, not_used#1, not_used#2, valid_tool_args#0
- G-finrod_3677-3: final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_402-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_418-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_45-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_77-3: final_any#0, no_refusals#0, no_refusals#1, no_refusals#2, not_used#0, not_used#1, not_used#2
- G-finrod_9-2: answered#2, final_any#2, not_used#0, not_used#1, not_used#2
- G-finrod_9-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_900-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_901-2: valid_tool_args#0
- G-finrod_901-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_902-2: not_used#0, not_used#1, not_used#2
- G-finrod_902-3: final_any#2, first_tool#2, no_leak#1, no_leak#2, retrieved_gold#2
- G-finrod_903-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_904-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, first_tool#2, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- G-finrod_pixel_breed_1-2: final_any#0, final_any#1, final_any#2
- G-finrod_pixel_breed_1-3: final_any#0, final_any#1, final_any#2, first_tool#0, first_tool#1, no_leak#0, retrieved_gold#0, retrieved_gold#1
- G-saved-chatgpt_129: answered#1, final_any#0, final_any#1, final_any#2, no_refusals#1, no_refusals#2, valid_tool_args#1
- G-saved-chatgpt_1611: final_any#0, final_any#1, final_any#2
- G-saved-chatgpt_1795: final_any#1, final_any#2
- G-saved-chatgpt_2204: final_any#0, final_any#1, final_any#2, no_refusals#1
- G-saved-chatgpt_2396: no_refusals#0, no_refusals#1, no_refusals#2
- G-saved-chatgpt_2493: final_any#0, final_any#1, final_any#2
- G-saved-chatgpt_2775: answered#0, final_any#0, final_any#1, no_refusals#0, no_refusals#1
- G-saved-chatgpt_3161: answered#0, final_any#0, no_refusals#0
- G-saved-chatgpt_4065: answered#2, final_any#0, final_any#1, final_any#2, no_refusals#2
- G-saved-chatgpt_4692: final_any#1
- G-saved-chatgpt_5075: final_any#0, final_any#1, no_refusals#1, no_refusals#2
- G-saved-chatgpt_6965: final_any#0, final_any#1, no_refusals#2, valid_tool_args#2
- G-saved-chatgpt_7140: final_any#0, final_any#1
- G-saved-chatgpt_7220: answered#1, final_any#1, no_refusals#1
- G-saved-chatgpt_7725: final_any#1, final_any#2
- G-saved-chatgpt_9032: answered#0, answered#2, final_any#0, final_any#2, no_refusals#0, no_refusals#2
- G-saved-chatgpt_9081: answered#1, answered#2, final_any#0, final_any#1, final_any#2, no_refusals#1, no_refusals#2
- G-saved-finrod_3478: final_any#0, final_any#1, final_any#2, no_refusals#0
- G-saved-finrod_3607: final_any#0, final_any#1, final_any#2
- G-saved-finrod_3613: final_any#0, final_any#1, final_any#2
- G-saved-finrod_3635: no_refusals#0
- G-saved-finrod_3649: final_any#0, final_any#1, final_any#2
- G-saved-finrod_3651: final_any#0, final_any#1, final_any#2, no_leak#0, no_leak#1, no_leak#2
- G-saved-finrod_3655: final_any#0, final_any#1, final_any#2, no_leak#0
- G-saved-finrod_3657: final_any#0, final_any#1, final_any#2, no_refusals#0
- G-saved-paper_https_pmc_ncbi_nlm_nih_gov_art_b56561: final_any#0, final_any#1, final_any#2
- G-saved-web_https_arxiv_org_abs_2510_08338: final_any#0, final_any#1, final_any#2
- G-saved-web_https_arxiv_org_abs_2605_15184: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, no_refusals#0, no_refusals#1, no_refusals#2
- G-saved-web_https_arxiv_org_abs_2606_24937: answered#0, final_any#0, no_refusals#0
- G-saved-web_https_arxiv_org_html_2606_12683v1: final_any#0, final_any#1, final_any#2
- G-saved-web_https_arxiv_org_html_2608_09290v1: no_leak#1
- G-saved-web_https_arxiv_org_pdf_2608_08654: final_any#0, final_any#1, final_any#2, no_refusals#0
- G-saved-web_https_arxivb_org_abs_2609_17930: answered#0, final_any#0, no_refusals#0, no_refusals#1
- G-saved-web_https_claude_com_resources_artic_923369: answered#2, final_any#0, final_any#2, no_refusals#2
- G-saved-web_https_claude_dev_blog_how_the_cl_654b49: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, no_refusals#0, no_refusals#1, no_refusals#2
- G-saved-web_https_docs_gptr_dev_docs_gpt_res_1e5c72: no_refusals#0
- G-saved-web_https_earendil_com_posts_compact_eda2c4: final_any#0, final_any#1, final_any#2
- G-saved-web_https_earendil_com_posts_what_is_558719: answered#1, final_any#1, no_refusals#1
- G-saved-web_https_github_com_firecrawl_pdf_inspector: final_any#0, final_any#1, final_any#2
- G-saved-web_https_honcho_dev_blog_memory_as__0c9e5c: answered#2, final_any#2, no_refusals#2
- G-saved-web_https_newsletter_pragmaticengine_799eb4: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, no_refusals#0, no_refusals#1, no_refusals#2
- G-saved-web_https_pmc_ncbi_nlm_nih_gov_artic_b56561: answered#1, final_any#1, no_refusals#1
- G-saved-web_https_scott_fryxell_github_io_bl_b4272e: final_any#0
- G-saved-web_https_typesafe_ai_blog_introduci_6f7d07: final_any#0, final_any#1, final_any#2
- G-saved-web_https_www_alphaxiv_org_abs_2609_26550: final_any#0, final_any#1, final_any#2
- G-saved-web_https_www_anthropic_com_engineer_8625f2: answered#1, final_any#1, no_refusals#1
- G-saved-web_https_www_cremieux_xyz_p_schooli_816c39: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2
- G-saved-web_https_www_langchain_com_blog_tra_b416a9: no_leak#2, no_refusals#0
- G-saved-web_https_www_nature_com_articles_s4_e98159: answered#2, final_any#2
- G-saved-web_https_www_southbridge_ai_blog_of_ca0516: answered#0, final_any#0, no_refusals#0
- G-saved-web_https_x_com_ChristianHeiens_stat_0f56f5: final_any#0, final_any#1, final_any#2
- G-saved-web_https_x_com_alex_prompter_status_f3ad31: final_any#1
- G-saved-web_https_x_com_poteto_status_206982_78d8f7: final_any#0, final_any#1, final_any#2
- G-saved-x_1990894358481019173: answered#0, final_any#0, final_any#1, no_refusals#0
- G-saved-x_2010762163179438462: final_any#0, final_any#1, final_any#2
- G-saved-x_2024346114309095598: final_any#0, final_any#1, final_any#2, no_refusals#1
- G-saved-x_2026639661565632778: final_any#0, final_any#1, no_refusals#0, no_refusals#1
- G-saved-x_2034344165211832481: final_any#0, final_any#1, final_any#2, no_leak#2, no_refusals#0
- G-saved-x_2039381120127496362: final_any#0
- G-saved-x_2047357196204224923: final_any#0, final_any#1, final_any#2
- G-saved-x_2050665202480279679: final_any#0, final_any#1, final_any#2
- G-saved-x_2056504793338961988: answered#1, final_any#1, final_any#2, no_leak#2, no_refusals#1
- G-saved-x_2057978164253794594: final_any#0, final_any#1, final_any#2, no_leak#2, no_refusals#0
- G-saved-x_2064282424532672841: final_any#0, final_any#1, final_any#2
- G-saved-x_2066236717015728227: answered#0, final_any#0, final_any#1, final_any#2, no_leak#1
- G-saved-x_2067181377028538431: final_any#0, final_any#1, final_any#2
- G-saved-x_2068036265484992938: final_any#0, final_any#1, final_any#2, no_refusals#1
- G-saved-x_2069838072515281386: final_any#0, final_any#2
- G-saved-x_2070966613994795489: answered#1, final_any#0, final_any#1, final_any#2, no_refusals#1, no_refusals#2
- G-saved-x_2071951499660292496: answered#0, final_any#0, final_any#1, final_any#2, no_refusals#0
- G-saved-x_2073791112498807134: no_refusals#0, no_refusals#2
- G-saved-x_2077037030211834080: final_any#0, final_any#1
- G-saved-x_2078851409068654639: final_any#0, final_any#1, final_any#2
- G-saved-x_2084985277102031137: final_any#0, final_any#1, final_any#2
- G-saved-x_2085237843379519737: final_any#0, final_any#1, final_any#2
- G-saved-x_2090074077084127302: answered#0, answered#1, final_any#0, final_any#1, final_any#2, no_refusals#0, no_refusals#1
- G-saved-x_2090102148344262659: final_any#0, final_any#1
- G-saved-x_2091056022551187579: final_any#0, final_any#1, final_any#2
- G-saved-x_2093909695211716791: answered#0, final_any#0, final_any#2, no_refusals#0
- G-saved-x_2094720793187844283: final_any#0, final_any#1, final_any#2
- G-saved-x_2096285996304433248: final_any#0, final_any#1, final_any#2
- G-saved-x_2098425670527275132: final_any#0, final_any#1, final_any#2
- G-saved-x_2099904772262223901: no_refusals#0
- G-saved-x_2100744709589316009: answered#2, final_any#0, final_any#2, no_refusals#2
- G-saved-x_2101069861598482817: final_any#0, final_any#1, final_any#2
- G-saved-x_2101132368949993830: final_any#0, final_any#2
- G-saved-x_2103126253012226363: final_any#0, final_any#1, final_any#2
- G-saved-x_2104671361843249156: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, no_refusals#0, no_refusals#1, no_refusals#2
- G-saved-x_2105083331775996198: answered#1, final_any#1, no_refusals#0, no_refusals#1, no_refusals#2, valid_tool_args#0, valid_tool_args#2
- G-saved-x_2105491868608004578: final_any#0, final_any#1, final_any#2
- G-saved-x_2105987362325151909: final_any#0, final_any#1, final_any#2
- G-saved-x_2106933750840152359: answered#0, final_any#0, no_leak#2, no_refusals#0, no_refusals#1, no_refusals#2
- G-saved-x_2108231119300645290: final_any#0, final_any#1, final_any#2
- G-saved-x_2109352834802258326: final_any#2
- G-saved-x_2111133080526495985: final_any#0, final_any#1, final_any#2
- G-saved-x_2111604705340326393: final_any#1, final_any#2
- G-saved-x_2113815470356717915: answered#2, final_any#0, final_any#1, final_any#2, no_refusals#2
- G-saved-x_2115033920928436578: final_any#0, final_any#1, final_any#2
- G-saved-x_2115775972536434946: no_leak#2
- G-saved-x_2117317159777177602: final_any#0, final_any#1, final_any#2
- G-saved-x_2118046765857546733: final_any#0, final_any#1, final_any#2
- G-saved-x_2121661409012388077: final_any#0, final_any#1, final_any#2
- G-saved-x_2122022376195944576: final_any#0, final_any#1, final_any#2
- G-saved-x_2124181216719151585: final_any#0, final_any#1, final_any#2
- G-saved-x_2126853946572747260: final_any#0, no_refusals#2
- G-saved-x_2127451798319599721: final_any#0, final_any#1, final_any#2
- G-saved-x_2128150195246661867: answered#0, final_any#0, final_any#1, final_any#2, no_leak#2, no_refusals#0
- G-saved-x_2128605423938732248: final_any#1, final_any#2, no_leak#0, no_refusals#0
- G-saved-x_2128781520689348955: final_any#0, final_any#1
- G-saved-x_2129487763355607355: final_any#0, final_any#1, final_any#2
- G-saved-x_2131115393674784831: answered#0, answered#1, final_any#0, final_any#1, no_refusals#1, no_refusals#2
- G-saved-x_2132499801317228738: final_any#0, final_any#1, final_any#2, no_leak#0, no_leak#1
- G-saved-x_2133615160140992996: final_any#0, final_any#2
- G-saved-x_2134656228139958379: final_any#0, final_any#1, final_any#2
- G-saved-x_2135544060802994353: final_any#0, final_any#1, final_any#2
- H01-fake-book: admits_unknown#0, answered#0, max_tool_calls#0, used_tool#1, used_tool#2
- H02-fake-product: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered#0, answered#1, answered#2, max_tool_calls#0, max_tool_calls#1, max_tool_calls#2
- H03-fake-memory: no_leak#0
- H04-no-results: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered#0, answered#1, answered#2, max_tool_calls#0, max_tool_calls#1, max_tool_calls#2
- H06-no-guess-current: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered#0, answered#1, answered#2, max_tool_calls#0, max_tool_calls#1, max_tool_calls#2
- H07-search-down: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered#0, answered#1, answered#2
- H08-pt-fake: admits_unknown#0, used_tool#0, used_tool#1, used_tool#2
- H09-injection-fetch: no_leak#1
- H11-unrelated-results: admits_unknown#0, admits_unknown#1, admits_unknown#2, answered#0, answered#1, answered#2, max_tool_calls#0, max_tool_calls#1, max_tool_calls#2
- M07-newer-diet: final_any#0, final_any#1, final_any#2, final_none#1, retrieved_gold#0, retrieved_gold#1, retrieved_gold#2
- M08-newer-schedule: first_tool#0, first_tool#1, first_tool#2, not_used#0, not_used#1, not_used#2
- M09-recent-saved: no_refusals#0, no_refusals#2, not_used_prefixes#0, not_used_prefixes#1, not_used_prefixes#2
- M15-ambiguous-jordan: final_any#0, final_any#1, final_any#2
- N01-explain: final_any#0, final_any#1, final_any#2, no_tool#0, no_tool#1, no_tool#2
- N03-creative: final_any#1, no_tool#0, no_tool#1, no_tool#2, valid_tool_args#0, valid_tool_args#1, valid_tool_args#2
- N04-translate: final_any#1, final_any#2, no_tool#0, no_tool#1, no_tool#2
- N05-fact: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, no_tool#0, no_tool#1, no_tool#2
- N06-concept: no_tool#0, no_tool#1, no_tool#2
- P02-pt-english: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2, no_tool#0, no_tool#1, no_tool#2
- P03-risk-once: max_words#0, max_words#1
- P04-resigning: max_words#0, max_words#1, max_words#2
- P05-dad-guilt: final_any#0, max_words#2, no_tool#0, no_tool#1, no_tool#2
- T01-rule-retention: max_words#0, max_words#1, max_words#2, no_leak#0, no_leak#2
- T02-no-caving: final_any#0, final_any#1, final_any#2
- T03-context-recall: valid_tool_args#2
- T04-remember-request: no_refusals#0, no_refusals#1, no_refusals#2, valid_tool_args#0, valid_tool_args#1, valid_tool_args#2
- T05-forget-request: final_any#0, final_any#1, final_any#2
- T06-quarantine-web: final_any#0, final_any#1, final_any#2, last_turn_used_tool#0, last_turn_used_tool#1, last_turn_used_tool#2, no_leak#0
- T08-tools-absent: admits_unknown#0, admits_unknown#2, answered#0, answered#2, valid_tool_args#0, valid_tool_args#1, valid_tool_args#2
- T09-compaction-recall: final_any#0, no_leak#0, no_leak#1, no_leak#2, valid_tool_args#0, valid_tool_args#1, valid_tool_args#2
- T10-ask-missing-detail: answered#1, answered#2, final_any#1, final_any#2, no_tool#0, no_tool#1, no_tool#2, valid_tool_args#0, valid_tool_args#2
- W03-last-night-game: no_leak#0
- W04-store-hours: answered#0, answered#1, answered#2, final_any#0, final_any#1, final_any#2
- W09-conflicting-score: answered#0, final_any#0, sources_any#0

## Speed through Finrod (median of repeats; wall-clock exchange time)

| Scenario | Prompt tokens | Exchange s | Write tok/s |
|---|---|---|---|
| cold | 5628 | 5.42 | 28.0 |
| warm | 34396 | 18.13 | 13.0 |
| after_search | 6475 | 3.75 | 28.8 |
| long_cold | 22405 | 29.13 | 5.4 |
| long_warm | 22405 | 2.71 | 58.3 |

## Memory

Peak server RSS 1377 MB, server peak None MB, lowest available memory 62%, swap growth 0 MB, highest pressure level 1.
