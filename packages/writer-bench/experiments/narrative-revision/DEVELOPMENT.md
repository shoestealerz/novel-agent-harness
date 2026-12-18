# Searching beyond the six-stage editor

[Design](DESIGN.md) · [Sampling and thresholds](PROTOCOL.md) · [Public checks](EVIDENCE.md)

## Pilot

Development uses 24 passages from 12 paired chapters. Each entry gives stable wins and losses **for the candidate** in both orders. Other outcomes count in the denominator. These are model preferences on reused examples. The full audit and external checks are separate.

| Candidate | Control | Prose W–L | Fidelity W–L |
| --- | --- | ---: | ---: |
| Six stages (fourth) | One edit (direct) | 19–1 | 16–1 |
| Six stages | Two edits (line) | 10–4 | 14–2 |
| Independent Chinese reading and new draft | One edit | 7–12 | 8–12 |
| Independent Chinese reading and new draft | Six stages | 2–18 | 2–14 |
| Scene rhythm after six (cadence) | Six stages | 9–7 | 6–7 |
| Source challenge after six (scrutiny) | Six stages | 0–2 | 0–1 |

A source-first reading can be valuable without providing the best English base. Even the direct edit did better than the independent draft. Scrutiny changed only two passages and lost both English votes. In the cadence comparison, several losses involved explicit explanation displacing a pause, a characteristic turn of speech or an echo. Some fluent revisions weakened a qualifier. A few changes improved pacing without clearly preserving the meaning. Its net English lead of eight percentage points has a chapter interval from −21 to +38. Its net source preference is negative.

### A blind spot in the evidence

In a tavern scene the same source reviewer in both presentation orders interpreted a sales pitch as offering two products. It rejected an alternative referring to a single prepared drink. Later in the same chapter the vendor's specialty is named, the recipe is described and the drink is served. Together those details support the single product reading. Both cadence and scrutiny suffered a stable loss on this same point. The reviewer saw only the focus. Counting two losses is appropriate for two recorded comparisons, but they have a common cause. No score is being revised. A chapter-aware secondary reading tests how often conclusions depend on context.

## Next registered trials

[Tan and colleagues](https://aclanthology.org/2026.acl-long.268/) found that an initial broad translation followed by local revisions was useful, with less consistent gains for meaning. [Research on test-time scaling](https://aclanthology.org/2026.eacl-long.133/) also suggests testing strong reasoning effort during revision. Neither study proves that adding instructions or compute will keep helping this editor. [An evaluation of creativity in literary translation](https://aclanthology.org/2026.eamt-1.43/) reports substantial gaps between model and professional assessment of creative solutions. This motivates keeping the reviewable alternatives and providing the underlying source evidence.

Use the actual six-stage proposals as the control. Try all three on development before choosing what to expand. Run folio with GPT-6.3 Astra xhigh in isolated single-passage requests. Run audition over the existing cadence and fourth outputs, and echoes over fourth, both with high effort and two cases per request. Compare all three against fourth with the same two blinded rubrics. Additional source checks include full-chapter reviews of cadence, scrutiny and folio against fourth and an audit of the change from fourth for promising candidates. Leave the original measurements intact. The optional whole-chapter sample and reserved confirmation set remain closed.

## Editing with the chapter in view

The next table separates the original focus-only comparison from two extra tests. The [chapter comparison](CHAPTER-VOTE.md) shows all Chinese paragraphs to a fresh reader. The [change audit](CHANGE-AUDIT.md) screens disagreements directly against the incumbent, seeking verifiable errors. A model can prefer one rendering without finding a material error in the other. These supplementary readings cannot erase a loss in the original comparison.

| Candidate vs fourth | Prose W–L | Focus fidelity W–L | Chapter fidelity W–L |
| --- | ---: | ---: | ---: |
| Scrutiny | 0–2 | 0–1 | 1–0 |
| Cadence | 9–7 | 6–7 | 5–4 |
| Folio | 16–2 | 4–11 | 8–8 |

In the tavern example the fresh full-chapter reader now supported scrutiny in both orders and specifically cited the later preparation. More context did not resolve every dispute. Across cadence's 24 cases there were two stable flips, one new stable preference and five prior preferences that became inconclusive. For folio the corresponding counts were two, two and one. Changes also reflect sampling and presentation variance. We keep the original votes.

Folio changed 41 of 124 working paragraphs. The English gain of 58 percentage points has a descriptive chapter interval from +38 to +79. The added source context brought the fidelity comparison to an even split. The audit corroborated three material repairs, covering a term for a cultivation stage, an item identified later in the scene and a change in speaker. It confirmed no material introductions. One passage remained unresolved. The preference losses still matter. Repeated gestures, the distinction between manner and degree, and an evocative image sometimes disappeared.

The English selection pass (audition) offered 33 changed paragraphs from cadence. Both readers selected the alternative in 17 of them. The bilingual gate let 13 through in 13 passages. Against fourth the resulting stable English score was 10–1, with 11 unchanged and two order disagreements. Focus fidelity was 5–6. The separate audit counted one confirmed material repair, no new material issue and no unresolved passage. Neither this candidate nor folio clears the original local fidelity hurdle.

### Registered recovery trials

Compare three independent methods with fourth using the same blind English and local source rubrics. Run temper once with maximum reasoning effort. Run reprise after the existing folio with one case at a time and extra high effort. Run witness from the same stored input with two cases per request at high effort. For each method measure the edited share, stable wins and losses and inspect losses for semantic displacement. For an approach with a positive English net and nonnegative local accuracy net, follow up with a complete chapter comparison, a change audit and a second reviewer. Preserve failed results and report cases of disagreeing source evidence before advancing. Cross-check other exploratory findings separately.

## Recovering details

| Candidate vs fourth | Changed paragraphs of 124 | Prose W–L | Focus fidelity W–L | Won both | Prose win with source loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Earlier-chapter retrieval (echoes) | 25 | 11–2 | 4–10 | 1 | 9 |
| Restore what was lost (reprise) | 35 | 10–6 | 11–2 | 5 | 1 |
| Contrastive Chinese readings (witness) | 40 | 16–4 | 7–6 | 7 | 3 |
| Maximum effort with detail brief (temper) | 72 | 5–12 | 20–1 | 4 | 0 |

The preceding chapters furnished 97 short Chinese extracts across 24 cases. None met the strict rule for a paired English companion. Nine of eleven stable English wins also lost on meaning. Using previous language successfully thus requires more than finding a phrase in common.

Reprise checked the 41 rewritten paragraphs in folio and changed 29 of them. The second reviewer agreed on the same ten prose wins and six losses and favored reprise 13–2 on meaning. The full-chapter source vote was 10–1. Compared with fourth the change audit confirmed one material repair and no introductions, with no unresolved verdicts. This is the first reasonable candidate for replication. The estimated prose gain is +17 points and its chapter interval still covers zero (−17 to +50).

Witness recovered more English wins. Its second reviewer favored it 14–3 for prose but preferred fourth 10–8 on meaning. Temper showed the opposite profile, strongly preferred by the primary source reader but at a cost in naturalness. It often displaced a well-timed ending or added detail that weighed down what had been an easy exchange. In this trial both the instructions and reasoning setting changed. Their individual effects are unknown.

### Next comparisons

Use the high-accuracy edit as counterevidence for a more literary version (duet), try a separate English-only ear before bilingual revision of that high-accuracy edit (aloud), and test selective acceptance of the recovered paragraphs (sift). Compare all to fourth by both original rubrics. Follow up any positive English and nonnegative local source result with independent high-effort primary full chapter checks and GPT-6.2 Astra reviews. Examine temper on these additional checks as a source diagnostic. For promising candidates preserve the balance of prose and source wins within the same cases.

## What happens when two strong but different drafts meet?

Duet considered two chapter-aware alternatives. Of 80 disputed paragraphs it kept the initial working words in just one, copied the second in 28 and wrote new wording in 51. Its stable score against fourth was 6–11 on prose and 20–1 on local fidelity. All six English wins also won on fidelity. Ten English losses won on fidelity too. Giving both drafts to the same editor appears to have moved this sample toward explicit detail even at the expense of rhythm.

Sift instead offered the paragraph-level selectors only the differences between reprise and fourth. It changed 13 paragraphs across 11 passages. Both reviewers preferred it 5–3 on prose. On fidelity their scores were 6–1 and 7–1. In the primary results three cases won both and no prose win lost on fidelity. Its modest 8-point English lead came with an interval of −17 to +29 points.

### Final independent trials before qualification

The chapter vote on temper was 20–0 for fidelity. On the shorter evidence the second reviewer also strongly preferred it (22–1) and preferred the incumbent 14–4 for English. We will still finish the predeclared English read-through (aloud). The other next trials use the more balanced readings. Council selects complete passages from fourth, reprise and witness. Proofread gives a monolingual English editor the first move on reprise and reserves a veto for a bilingual reader. Inflect starts with witness and tests disputed details against reprise. Use the same two original paired tests against fourth for each and follow up all cases of positive English and nonnegative fidelity net with chapter evidence, a change audit and the other model. These are the last development experiments before locking the qualification choices. Any subsequent method search must be distinct from the reserved confirmation.

## Which candidates advance?

[All 15 challengers, including the separate pilot](results/development.json) · [Selection rule](PROTOCOL.md#selecting-a-small-qualification-field)

Every primary comparison uses the same 24 development passages. Results are exploratory after repeated experiments. The six-stage control is always the left side in the file's fourth comparisons. For each row below the order is stable wins then losses for the challenger. Chapter uses the full Chinese chapter and the primary model. The final column counts total input plus output tokens for editing from the initial draft, including dependencies once. Cached input counts once. Reader calls used to decide the wording are editing costs. External evaluation, alignment and audits are separate.

| Candidate | Prose | Fidelity | Other model prose | Other model fidelity | Chapter | Editing tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reprise | 10–6 | 11–2 | 10–6 | 13–2 | 10–1 | 1,262,957 |
| Proofread | 15–4 | 11–2 | 17–3 | 13–6 | 7–1 | 1,851,652 |
| Council, committed | 10–2 | 9–1 | 13–1 | 9–4 | 6–0 | 2,361,161 |
| Sift | 5–3 | 6–1 | 5–3 | 7–1 | 6–0 | 1,607,538 |

All four had zero newly introduced material problems in their change audits. Proofread restored prose movement by separating the English-only copy edit from a bilingual veto. Of its 15 prose wins, eight also won on meaning and one lost on meaning. Council selected a different passage 17 times. Of its ten prose wins, four also won on meaning and none lost on meaning. Neither result came from simply adding words. Fourth contained 4,052 words, compared with 4,061 for proofread and 4,055 for council. The control used 607,384 editing tokens. Higher costs are real even when only a few words change.

The other two late treatments did not qualify. Aloud, which restricted revision to the exact spans a reader criticized, scored 3–13 on prose and 16–2 on meaning. Inflect scored 12–4 and 8–7. Its second reviewer preferred the incumbent on fidelity 9–7. This is why the same two reviewers were required throughout the gate.

### Replay and selection

The selector pilot scored 13–2 on prose and 9–2 on fidelity, with 12–2 and 10–5 from the other reviewer. Its chapter result was 9–0. It is excluded per the [replay amendment](PROTOCOL.md#selector-replay-amendment-before-qualification). A clean run of the committed selector reproduced all of its own stage outputs and request bindings with inference disabled. The table reports the clean run. Both draws remain in the cost and results records. Across development and both reader models there were 1,806 recorded calls, including the pilot and the clean comparison.

Reprise was registered first. Among the remaining eligible candidates the smaller English margin across the two reviewers was +46 percentage points for proofread, +33 for council and +8 for sift. Advance **reprise, proofread and council**. This choice was made from development alone. The qualification outcomes are still unopened.
