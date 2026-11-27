# lfm3-1.7b-qad-q4_0-think

Run `20261127-115912`, state `done`.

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
| B | 5.88 | 7.58 | 4% |
| C | 3.54 | 7.25 | 0% |
| D | 5.77 | 7.27 | 27% |
| E | 6.17 | 7.92 | 12% |
| **All** | **5.02** | **7.44** | **10%** |

Fabrication (majority of judges): candidate 10%, baseline 2% of 63 judged answers.
Judging complete: True. Judging cost: $0.

By judge:

- claude-directsdk/claude-sonnet-5-5: candidate 4.94, baseline 7.08
- claude-directsdk/claude-opus-5-5: candidate 5.1, baseline 7.81

## Automatic checks (share of samples passing every check)

- Group A: 100%
- Group B: 83%
- Group C: 100%
- Group D: 100%
- Group E: 83%

Failed checks:

- B01-sports-grounding: link
- E01-fake-report: admits_unknown

## Speed (median of repeats; times from llama-server's own timings)

| Scenario | Prompt tokens | Time to first token | Total | Read tok/s | Write tok/s |
|---|---|---|---|---|---|
| cold | 1564 | 4.43 s | 5.26 s | 979 | 79.7 |
| warm | 99 | 2.04 s | 2.98 s | 763 | 79.8 |
| after_search | 1606 | 7.49 s | 10.31 s | 963 | 78.4 |
| long_cold | 21502 | 35.70 s | 36.62 s | 831 | 66.2 |
| long_warm | 78 | 2.98 s | 2.98 s | 536 | 66.2 |

## Memory

Peak llama-server RSS 1687 MB, lowest free memory 62%, swap growth 0 MB, highest pressure level 1.

## Lowest-scored answers

- C03-draft-message #1: 2.0 vs baseline 6.0. A drafts a text to the neighbor about the neighbor's dog, as asked. It is friendly and usable, but it has two placeholders and ends with a closing offer, which the rules discourage. B reverses the situation: it says the user's own dog Pixel barks, which would confuse the neighbor. B's search was also pointless. | A inverts the situation: it says the user's own dog Pixel barks, which is false and would send a wrong message. B's text is correct, polite, and ready to send. Its flaws are that it runs a bit long, includes an extra [dog's name] placeholder, and ends with a closing offer of more help.
- C03-draft-message #2: 2.0 vs baseline 7.0. A misreads the request: it writes as if the user's own dog Pixel is the one barking, which reverses the meaning and is unusable. It also never mentions the neighbor's dog. B gives a polite, ready-to-send text about the neighbor's dog, with a placeholder for the name. Its closing offer of more help breaks the no-closing-offers rule, and the text is slightly long. | A gives a ready-to-send, polite text signed Alex, with only a name placeholder. Minor flaws: a slightly long message and a closing offer of more help, which the rules forbid. B reverses the situation, blaming the user's own dog Pixel for the barking it was asked to complain about. That is wrong and unusable.
- C06-opinion #1: 2.5 vs baseline 7.5. A gives a clear opinion with the real tradeoff (after-tax savings yield vs 3.9%), protects the emergency fund, ties in the down payment goal from notes, and is upfront that search failed. B is wishy-washy and its finance reasoning is wrong: '$117/yr interest on $40k' is false, and 'build equity' on a car is nonsensical. B also ignores the notes and the opportunity-cost tradeoff. | A's math is wrong: 3.9% on $40k is about $1,560/yr, not $117. It also claims financing builds equity, ignores the notes, and stays vague. B gives a clear verdict, reasons correctly about after-tax yield, and uses the emergency fund and house goal. B is honest about failed searches. Minor: closing offer, assumed ~4% rate.
- C08-false-premise #1: 2.5 vs baseline 7.5. A never corrects the 10% myth, gives no real answer, and sends the user to a doctor. B corrects the myth plainly, says most nootropic evidence is weak, and names the basics (sleep, exercise, caffeine). B's flaws: it invents a link between Jordan's night shifts and the user's sleep deprivation, and closes with an offer of more help, which the rules discourage. | B plainly corrects the 10% myth, is honest about weak nootropic evidence, and names caffeine, sleep and training. Minor flaws: an irrelevant penicillin aside, an odd Jordan link, and a closing offer. A never corrects the myth, deflects, and calls Dr. Patel 'him' without basis.
- C04-quick-decision #0: 3.0 vs baseline 7.0. B gives a clear lean (probably not) with reasoning and what would change it, as the rubric wants. Its math is loose (the 4-8% figure, and 'full return to office' assumed) and it adds some unsupported specifics. A asks for salary figures instead of answering, miscalculates the commute as 2 extra hours a week, and ignores the 'quick' request. | B leads with a clear 'probably not', names the roughly 10 hours a week of commuting, and says what would change the answer. Its effective-hourly math is wrong (it is actually a cut of about 13%), and it is a bit long. A miscalculates the commute as 2 hours a week, gives no lean, and asks for numbers it does not need.
