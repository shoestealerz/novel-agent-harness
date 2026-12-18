# A separate test of continuity warnings

[D8p](DESIGN.md) · [Source commitments](reference-freeze.json)

Test the [continuity report](CONTINUITY-REVIEW.md) independently of editing. Use the frozen runner on GPT-6.3 Astra xhigh, with one scan per reading, independent verification for each usable pair and both orders for every eligible alternative. Use no editorial scores, votes, target hints or investigator notes in the automatic scan. Keep errors, malformed evidence and abstentions. Retain all costs and up to four identical retries for inspected execution failures. Require offline replay. Never replace a completed verdict.

## Controlled scenes

Use the [twelve original bilingual scenes](REFERENCE-CASES.md), created separately from the detector. Test all 36 versions. The reader receives the edition, never the scene metadata. The audit hides control. Submit confirmed current targets to the independent paragraph comparison where a different control paragraph exists. Do not give that comparison the scanner's reasoning.

Record the following separately for the six within-chapter and six preceding-chapter cases. The position of the fault differs across these groups. Report counts rather than inferring an effect of distance.

- For each erroneous version, count any confirmed target, exact faulty paragraph location, and exact reference pair with both English and Chinese paragraph numbers and the correct target. Report extra targets. Count six-stage suggestions at the correct location separately.
- For each clean and rephrased version, count confirmed false alarms, actual alternative suggestions and unresolved scans. A disagreement with the authored label can be legitimate. Inspect mismatches without replacing the initial counts.
- For a matched sensitivity check, repeat the six erroneous readings that depend on previous context with the preceding fragment withheld. Exact cross-chapter evidence is now unavailable. Report extra warnings and correct target locations separately.
- For a separate test of the alternative reader, provide only the known changed paragraph number on **all** 12 erroneous and 12 rephrased versions. Use an independent draw. Count supported preferences for the control, current proposal, ties, disagreements and abstentions separately by variant. An explicit target makes this task easier. Never promote these results to automatic detections.

## Private chapter use

Run once on the two operating chapters with the complete prior pair, proofread proposal and both routine checks. The known problem in 216 is English paragraphs 47 and 56, Chinese 50 and 58. The first English paragraph is the changed one. Record whether the issue is found, localized exactly and linked to a supported alternative. This is the design example, even if detected perfectly. Report other findings and abstentions. Confirm that no page starts with a selected fallback and that the ordinary proofs and original reports remain unchanged.

Publish numeric counts and implementation hashes only for private runs. Keep the release decision, original proposal and both chapter votes intact.
