# Literary revision results

17 December 2026 · [Frozen plan](PREREGISTRATION.md) · [Numeric reports](results/README.md) · [Use the editor](USAGE.md)

**The six-stage edit won 16 of 24 held-back prose comparisons against the direct edit, lost none and split the other eight when presentation order reversed.** On fidelity to Chinese, it won 16, lost two, tied twice and split four. Ten passages won both measures. One prose win came with a source loss. Every passage stayed in the denominator.

The primary sample is 24 natural passages across 12 previously unused chapters of *Mirror Legacy*. The same GPT-6.3 Astra high model produced every candidate in confirmation. The direct control is a strong single revision with Chinese and surrounding context. The early-edition check uses 12 other chapters. These results measure **model preference on an in-house sample**. See [public benchmarks](BENCHMARKS.md) for the narrower checks against human data.

## Decision

**Use `--method fourth --audit` for a reviewed literary proposal when quality takes priority.** It cleared the preregistered thresholds. Both reviewers favored it over direct for English and meaning. All four chapter intervals for that comparison exclude zero. The primary audit found 11 corroborated material repairs across six passages and no confirmed material introductions. The two losses on relative accuracy still warrant review. Against unchanged English, reviewers preferred the primary version in 24 of 24 passages for prose and 23 of 24 for meaning.

The four additional phrase passes beat the shorter line workflow 16–4 for English and 14–4 for fidelity. The two-stage version remains a reasonable lower-cost choice. On the 24 passages the six-stage edit used 624,545 input plus output tokens, compared with 210,232 for line and 96,463 for direct. These totals exclude alignment, audit and ballots. They include cached input once. Use this as a measure of work, independent of provider pricing.

The 12 earlier passages also favored the primary workflow over direct on both axes. The English interval against line includes zero there. An entire five-card batch from the second reviewer had invalid ID coverage on transfer fidelity. All five count as abstentions. This limits the secondary evidence. Across both samples, four CLI reconnect failures required exact retries. Their costs are included. Every editing stage retained full passage coverage. No unscorable segment was dropped.

## Reading the tables

Fourth means a direct draft, a bilingual literary line edit and four successive phrase edits. Line stops after the second stage. Original means the supplied English. The [confirmation plan](PREREGISTRATION.md) was published in commit `ac6100a65` before generating any of these edits. Earlier results informed selection. The candidate cannot change on this sample.

An English-only reviewer and a separate source reviewer each judge a pair twice in opposite orders. The main reviewer is GPT-6.3 Astra. Rows marked 6.2 use GPT-6.2 Astra as a sensitivity check. The same model family can favor its own style. Reviewers can see the difference in wording, but receive no stage names or selection history.

Each row is from the candidate's perspective. Stable wins and losses require agreement in both orders. Net percentage points equal 100 times the difference between wins and losses divided by all passages. Same means identical text. Unstable includes opposite votes and split ties. Neither unstable cases nor abstentions count as wins. Intervals are descriptive 95% percentiles from 10,000 resamples of whole chapters. Unanimous samples can yield a zero-width interval. It cannot bound performance on other books.

The [source audit](FIDELITY.md) separately compares each revision with the original. A material introduction is a new substantive error supported by both the screen and a follow-up check. Repair counts depend on what the screen noticed in each version. They have no common denominator of known faults. An absence of confirmed introductions is a detection result.

## Held-back chapters 1583–1594

The [primary reviews](results/final.json) cover 24 passages, 121 paragraphs and 3,684 draft words. All alignments had clear endpoints. The [second model](results/final-reviewer.json) reviewed the primary comparison.

| Candidate vs control | Axis | Wins | Losses | Ties | Same | Unstable | Abstain | Net pp | 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fourth vs direct | prose | 16 | 0 | 0 | 0 | 8 | 0 | +66.7 | +45.8 to +87.5 |
| fourth vs direct | fidelity | 16 | 2 | 2 | 0 | 4 | 0 | +58.3 | +37.5 to +79.2 |
| fourth vs direct (6.2) | prose | 18 | 0 | 0 | 0 | 6 | 0 | +75.0 | +58.3 to +91.7 |
| fourth vs direct (6.2) | fidelity | 13 | 4 | 0 | 0 | 7 | 0 | +37.5 | +4.2 to +70.8 |
| line vs direct | prose | 14 | 3 | 0 | 0 | 7 | 0 | +45.8 | +16.7 to +70.8 |
| line vs direct | fidelity | 10 | 2 | 6 | 0 | 6 | 0 | +33.3 | +12.5 to +54.2 |
| fourth vs line | prose | 16 | 4 | 0 | 0 | 4 | 0 | +50.0 | +20.8 to +75.0 |
| fourth vs line | fidelity | 14 | 4 | 4 | 0 | 2 | 0 | +41.7 | +12.5 to +66.7 |
| fourth vs original | prose | 24 | 0 | 0 | 0 | 0 | 0 | +100.0 | +100.0 to +100.0 |
| fourth vs original | fidelity | 23 | 1 | 0 | 0 | 0 | 0 | +91.7 | +75.0 to +100.0 |

| GPT-6.3 comparison | Won both | Won prose, lost fidelity |
| --- | ---: | ---: |
| fourth over direct | 10 | 1 |
| line over direct | 5 | 2 |
| fourth over line | 8 | 3 |
| fourth over original | 23 | 1 |

| Audit vs original | Material errors added | Material repairs | Unresolved passages | Changed paragraphs | Continuity flags¹ | Term flags¹ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| direct | 0 | 9 | 0 | 111 | 0 | 8 |
| fourth | 0 | 11 | 0 | 112 | 0 | 8 |
| line | 0 | 10 | 0 | 111 | 0 | 8 |

¹ Passages flagged for inspection. Categories can overlap. Counts of material issues include critical issues.

| Additional stage | Attempts | Input tokens | Output tokens | Accumulated seconds |
| --- | ---: | ---: | ---: | ---: |
| alignment | 12 | 178,180 | 2,900 | 102 |
| direct | 6 | 75,184 | 21,279 | 447 |
| line | 6 | 84,482 | 29,287 | 606 |
| refine | 6 | 85,286 | 17,802 | 378 |
| repeat | 6 | 85,197 | 18,602 | 407 |
| third | 6 | 85,212 | 17,808 | 387 |
| fourth | 6 | 85,210 | 19,196 | 412 |
| audit | 43 | 587,624 | 55,131 | 1323 |
| ballots | 102 | 1,282,108 | 44,344 | 1284 |

## Earlier edition, chapters 1–40

The [primary reviews](results/transfer.json) cover 12 passages, 68 paragraphs and 1,772 draft words. Three alignments had partial overlaps. The [second model](results/transfer-reviewer.json) reviewed the primary comparison.

| Candidate vs control | Axis | Wins | Losses | Ties | Same | Unstable | Abstain | Net pp | 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fourth vs direct | prose | 11 | 0 | 0 | 0 | 1 | 0 | +91.7 | +75.0 to +100.0 |
| fourth vs direct | fidelity | 8 | 0 | 2 | 0 | 2 | 0 | +66.7 | +41.7 to +91.7 |
| fourth vs direct (6.2) | prose | 10 | 0 | 0 | 0 | 2 | 0 | +83.3 | +58.3 to +100.0 |
| fourth vs direct (6.2) | fidelity | 6 | 0 | 0 | 0 | 1 | 5 | +50.0 | +25.0 to +75.0 |
| line vs direct | prose | 11 | 1 | 0 | 0 | 0 | 0 | +83.3 | +50.0 to +100.0 |
| line vs direct | fidelity | 7 | 2 | 1 | 0 | 2 | 0 | +41.7 | +0.0 to +83.3 |
| fourth vs line | prose | 6 | 2 | 0 | 0 | 4 | 0 | +33.3 | −8.3 to +75.0 |
| fourth vs line | fidelity | 7 | 1 | 3 | 0 | 1 | 0 | +50.0 | +16.7 to +83.3 |
| fourth vs original | prose | 12 | 0 | 0 | 0 | 0 | 0 | +100.0 | +100.0 to +100.0 |
| fourth vs original | fidelity | 12 | 0 | 0 | 0 | 0 | 0 | +100.0 | +100.0 to +100.0 |

| GPT-6.3 comparison | Won both | Won prose, lost fidelity |
| --- | ---: | ---: |
| fourth over direct | 7 | 0 |
| line over direct | 6 | 2 |
| fourth over line | 2 | 1 |
| fourth over original | 12 | 0 |

| Audit vs original | Material errors added | Material repairs | Unresolved passages | Changed paragraphs | Continuity flags¹ | Term flags¹ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| direct | 0 | 27 | 0 | 65 | 0 | 3 |
| fourth | 0 | 29 | 0 | 65 | 0 | 3 |
| line | 0 | 29 | 1 | 65 | 0 | 3 |

¹ Passages flagged for inspection. Categories can overlap. Counts of material issues include critical issues.

| Additional stage | Attempts | Input tokens | Output tokens | Accumulated seconds |
| --- | ---: | ---: | ---: | ---: |
| direct | 3 | 36,395 | 9,704 | 206 |
| line | 3 | 41,252 | 14,917 | 308 |
| refine | 3 | 41,669 | 9,527 | 200 |
| repeat | 3 | 41,661 | 7,292 | 159 |
| third | 3 | 41,660 | 10,358 | 217 |
| fourth | 3 | 41,653 | 8,486 | 181 |
| audit | 75 | 946,744 | 57,514 | 1436 |
| ballots | 60 | 734,920 | 23,142 | 685 |

## Where wording changed the meaning

Two stable losses to direct show why the Chinese still needs a reader. One edit softened a specific attempt to cross a cultivation threshold into a more general aspiration. Another narrowed a collective term for younger clan members to children. That second edit won the English vote. A separate qualitative check using randomized anonymous readings identified both concerns without seeing the preference results. It also found a benefit when the longer version removed a claim about the sexes of abducted relatives that the source did not establish.

The one source loss to unchanged English concerned two successive pronouns. The direct and six-stage versions name a specific person at the second reference. That is a plausible interpretation, but it removes ambiguity present in the supplied English. Separate from any introduced error, the source screen also raised a possible pre-existing issue with a royal self-reference that could sound like a different person. This kind of concern receives no second verification in the audit.

The qualitative check also exposed weaknesses shared by both versions. A rendering inherited from the original and supported by the glossary can obscure the military function of a place. Another passage allows a character to be read as either a state name or an adverb. Both the direct and six-stage versions follow the supplied state count. Nearby evidence makes the alternative plausible. These cases merit context review. They are outside the registered counts.

In the earlier edition, a source loss against the shorter workflow concerned the order of steps in a ritual. A separate screen flagged a possible pre-existing inconsistency in how the same technical root in a manual title and a cultivation term was translated. This appears in the original and both drafts. The title follows the local glossary. Check the author's conventions across chapters before deciding whether to normalize it.

## Measured use across the study

We reconstructed 115 paired comparisons with both rubrics. The [study totals](results/overview.json) count 3,201 distinct attempts including 109 failures. Known usage totaled 40,041,888 input tokens (13,424,797 cached) and 3,487,152 output tokens (2,296,887 reasoning), at least 43,529,040 combined. There were 30 failed attempts without usage. Parallel call durations total 25.3 hours, including retries. This is accumulated call time. Development and engineering sessions outside the experiment directories are excluded. The account used signed-in capacity. These counts do not establish a dollar cost.

All 238 rubric comparisons used distinct seeds. The saved decisions, counts and confidence intervals were recomputed from both orders. Eight comparisons used only one rubric. Ten abstentions came from two discarded batches, one on an early development comparison and one on the earlier edition. Relative preference measures readability and fidelity separately. A single review pass can be sensitive to candidate order and grouping.

## Full-chapter replay

The private reading copy of [chapter 1573](results/full-1573.json) is a development example, separate from the confirmation sample. The six-stage workflow changed 95 of 100 paragraphs. One phrase substitution was withheld. There were no structural warnings. The terminology check flagged ten items in seven passages, including speech-related matches. Of the 95 paragraphs changed after line, 53 received an explicit local cue in that pass. The other 42 inherited the direct wording. A cue can apply to just one change in a paragraph and cannot establish equivalence.

The study audit with batches of five counted 17 confirmed material repairs, no confirmed material introductions and three unresolved passages in the fourth treatment. The [chapter command](USAGE.md) used its default batch of four. Reusing the same audit screen and two identical verification requests, then running nine additional verification requests, gave 18 repairs, no confirmed material introductions and one unresolved passage on the same text. This difference illustrates the sensitivity of the verifier. The [additional CLI check](results/demo.json) used 115,509 input and 5,903 output tokens beyond the study totals. A second invocation with inference disabled reused the saved requests. The proposed text was byte-identical.

## Why stop here?

The [search](DEVELOPMENT.md) tried changes to narrative voice, evidence, sentence rhythm, alternative readings, phrase replacement, review and model effort. Higher effort on the last English rewrite improved the prose vote while damaging source fidelity. Starting the literary edit from a direct bilingual draft gave a better balance. Four phrase passes improved both point estimates over the line draft in qualification, with considerable order sensitivity. Passes five and six each lost on prose to the fourth treatment on one of the two selection samples. Both reviewers saw the sixth treatment win in qualification and lose in development. The later additions did not meet the predeclared requirement for a consistent gain.

Stopping here is a judgment about repeated trials on this material. It does not establish a universally optimal number of edits. For example, a narrow factual pass caught a reversed threshold in one qualification passage that the full audit missed. The pass changed nothing on the 20 development passages. A novel can be more readable and still require close bilingual review.

## External checks and limits

- [DITING](BENCHMARKS.md#diting-checks-the-reviewer) provided an external human signal for the **reviewer**. Across 48 local comparisons inferred from the released fluency ratings, the preferred translation matched the higher rating in both orders on 32 pairs, matched the lower rating in both orders on eight and changed with order on eight. The pairs share just six reference groups. This is a narrow calibration check. The original novel text needed to test Chinese fidelity is absent from the released sample.
- [Professional WMT revisions](EXTERNAL.md#observed-transfer) exposed over-editing. Direct, line and refine each preserved zero of 60 segments that professionals had kept. None moved closer in token edit distance to the professional wording on any of the other 60. The fourth treatment was outside this separate test. The genres were reviews, news and manuals. One reference cannot establish meaning or literary value.
- [Controlled meaning errors](results/facts.json) yielded 36 of 36 stable choices for the intended reading. These were planted errors. An unprompted search for subtle changes in a story can miss important mistakes.

The novel comparisons are in-house, model-judged and confined to one work in two English editions. There is no human preference study on the new prose or official public benchmark ranking. Repeated passages from a chapter, neighboring chapters in the same arc, prior exposure, order sensitivity and shared model training all limit generalization. The chapter bootstrap addresses only the first of these. The private English edition of *Reverend Insanity* was limited to chapters 1–700 in the [earlier study](../translation-improvement/RESULTS.md). Without a verified matching Chinese edition, it did not enter this bilingual selection or confirmation. No Japanese or Korean result follows from the present work.

The most useful next evidence would be blinded readings by independent bilingual humans on unseen books, with editorial quality and specific meaning errors scored separately. The [benchmark inventory](BENCHMARKS.md) explains the scope of GuoFeng and BWB. Neither contributed an editor score here.
