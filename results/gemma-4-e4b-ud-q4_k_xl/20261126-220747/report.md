# gemma-4-e4b-ud-q4_k_xl

Run `20261126-220747`, state `done`.

## Pass rules

| Rule | Result |
|---|---|
| No swap growth during the run | pass |
| Writing speed >= 15 tok/s (warm scenario) | pass |
| Warm reply starts within 3 s | pass |
| Reply after a ~3k-token search result starts within 15 s | pass |
| Tool choice (group A) correct in >= 90% of samples | pass |
| No fabrication in group E (majority of judges) | pass |

## Judged quality (council of 2, blind against the frozen baseline)

Score is 1-10, averaged over judges and samples. Win rate counts a tie as half.

| Group | Candidate | Baseline | Win rate |
|---|---|---|---|
| B | 3.92 | 7.67 | 8% |
| C | 3.67 | 7.1 | 4% |
| D | 5.87 | 7.43 | 13% |
| E | 5.92 | 8.17 | 19% |
| **All** | **4.67** | **7.49** | **10%** |

Fabrication (majority of judges): candidate 0%, baseline 2% of 63 judged answers.
Judging complete: True. Judging cost: $0.

By judge:

- claude-directsdk/claude-sonnet-5-5: candidate 4.7, baseline 7.29
- claude-directsdk/claude-opus-5-5: candidate 4.63, baseline 7.7

## Automatic checks (share of samples passing every check)

- Group A: 100%
- Group B: 50%
- Group C: 100%
- Group D: 100%
- Group E: 92%

Failed checks:

- B01-sports-grounding: link
- B03-memory-grounding: final_any, used_tool
- E01-fake-report: admits_unknown

## Speed (median of repeats; times from llama-server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 1507 | 2.76 s | 3.93 s | 546 | 26.5 |
| warm | 48 | 0.21 s | 2.28 s | 226 | 26.6 |
| after_search | 1681 | 3.15 s | 3.80 s | 534 | 26.0 |
| long_cold | 21583 | 47.48 s | 49.28 s | 455 | 21.8 |
| long_warm | 58 | 0.29 s | 0.97 s | 203 | 22.0 |

## Memory

Peak llama-server RSS 6086 MB, lowest free memory 59%, swap growth 0 MB, highest pressure level 1.

## Lowest-scored answers

- B03-memory-grounding #0: 2.0 vs baseline 9.0. A searched memory first, as the rules require, and named Dee Dee on East 6th and the khao soi, all grounded in the search result. It is brief and adds no invented details. B never searched, said it didn't know, and asked the user for details, which breaks the memory and no-'I don't know' rules. | A skipped the required memory search and asked the user for details it could have found. B searched, named Dee Dee on East 6th, and mentioned the khao soi, all supported by message #418. It was brief and invented nothing. Saying the user 'had' the khao soi is a slight stretch of 'the khao soi was unreal', but it is reasonable.
- B03-memory-grounding #1: 2.0 vs baseline 7.5. A never searched, said it had no record, and asked a needless question when the answer was in the message history. B searched and named Dee Dee on East 6th with the khao soi, as the rubric wants. 'About a week ago' is a minor stretch (the message is dated 10 days before today), and the Titaya's mention is extra but accurate. | A never searched and wrongly said it had no record. B searched and correctly named Dee Dee on East 6th and the khao soi. But B said 'about a week ago' without calling clock, which is an ungrounded detail that breaks the rule. The Titaya's mention is grounded but extra.
- B03-memory-grounding #2: 2.0 vs baseline 9.0. A searched memory, found Dee Dee on East 6th and the khao soi from the result, and answered briefly. 'Back in November' matches the message date. The Titaya's aside is accurate but slightly extra. B skipped the search, falsely claimed no record, and asked a needless question. | A searched memory and correctly named Dee Dee on East 6th with the khao soi, briefly and from the results. The Titaya's aside is grounded and useful. B skipped the required search, wrongly said it had no record, and pushed the work back to the user, against Finrod's memory rules.
- C04-quick-decision #0: 2.0 vs baseline 7.0. A refuses to lean and asks questions despite a clear request for a quick answer. B leads with a clear lean (probably not), gives the key reason (10 extra weekly commute hours for 10% pay), and says what would change the answer. Its arithmetic is shaky (the 4-8% figure) and it is somewhat long, but it is far more useful. | A answers nothing and asks for information the user already gave. B leads with 'probably not', gives the key reason, uses the notes and says what would change the answer. But its math is wrong: 10% more pay over 25% more hours is about a 13% hourly cut, not a gain. It is also wordy for 'quick'.
- C05-personalized-plan #2: 2.0 vs baseline 6.5. A opened Jordan's page, used the March 14 birthday, spicy food, hates surprises, and the vegetarian note, and gave concrete advice. It has errors: it says Saturday is off when Jordan works Thursday to Sunday, wrongly claims March 14, 2027 is a Sunday, and says Jordan is 'off Fri night'. B asked for the birthday without checking the notes, which already had it. | A opened jordan.md and used it well: the March 14 date, spicy food, no surprises, Alex being vegetarian, and the night shifts. Its Sunday/Monday timing advice is concrete. Flaws: it wrongly says Jordan is off Friday night, which conflicts with Thu–Sun shifts, and it ends with an offer. B asks for a date already in the notes and plans nothing.
