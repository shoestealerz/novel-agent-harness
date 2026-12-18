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
