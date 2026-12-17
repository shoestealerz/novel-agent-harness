# What counts as an improvement?

[D6 study design](DESIGN.md) · [Running the controls](BASELINES.md)

A line can read more smoothly and still switch the speaker. The measurements below keep usefulness, preservation risk, reviewer preference and cost separate. Work from `packages/writer-bench`. All examples write outside Git.

## Repair and preservation

For each sampled natural window create a second, private copy with a single introduced error. Both versions have the same public task ID, editing brief and source context. Never mix them in one run directory. The unmodified paragraph, focus reference and defect class live in task metadata which the bench strips before invoking the target.

```sh
node --experimental-strip-types src/translation/evaluate-seeds.ts \
  "$private/ri-sample.jsonl" "$private/ri-probe.jsonl"
```

The probe builder enumerates auxiliary verb errors, agreement errors, repeated function words and indefinite article errors. A hash of the task ID chooses uniformly among eligible classes then among available positions in that class. The builder reports ineligible tasks. These mechanical perturbations test local editing. They do not stand in for natural translation errors, nor is the original prose automatically ideal. Check class frequencies and inspect samples for accidental valid variants. Keep the probe generator out of the editor.

Run both natural and probe suites with each strategy. <code>records.jsonl</code> is the merged output of the checkpoint runner. Compare the same suite under different systems, using identity as a separate control.

```sh
node --experimental-strip-types src/translation/evaluate.ts "$direct/records.jsonl"
node --experimental-strip-types src/translation/evaluate-paired.ts \
  "$direct/records.jsonl" "$candidate/records.jsonl"
```

| Output | Interpretation |
| --- | --- |
| restored | The exact original paragraph was recovered. Also report exact recovery of the whole window. Alternative valid edits can score zero. |
| collateral | A paragraph outside the planted error changed, or paragraph alignment failed. This measures review burden. Some changes may be useful. |
| unchanged | The returned window matches the English input byte for byte after benchmark normalization. Copying never repairs a planted error. |
| flagged | At least one review flag fired. A change to a capitalized phrase, a number, negation, uncertainty marker or quotation mark can trigger review. So can a change in paragraph count, empty output or a word count outside 75–125% of input. |
| changedParagraphs | Differences including punctuation on count-aligned windows. Alignment by index cannot detect every merge plus split. Unaligned windows have their own count. |
| meanWordDistance | Mean token edit distance divided by input length, case-insensitive, excluding punctuation except internal apostrophes. This describes edit volume. |
| usage | Sum of reported input and output tokens and measured cell time. Local inference has no metered API charge. Energy and hardware cost are unmeasured. |

A flag identifies a possible change for inspection. Capitalization alone, a contraction, conversion of a numeral to words or different quotation style can trigger one. Unflagged paraphrases can still damage the plot. Do not optimize flag rates alone. Review actual changes to identities, hierarchy, cultivation, causal order and uncertainty, especially when a fluent revision introduces a categorical statement.

The paired report checks the input task digest, unique membership, target identities and comparison keys, then compares both versions of each task. Signed differences are candidate minus baseline. A lower flag or collateral rate is preferable. Each chapter contributes its mean difference. Intervals are percentile ranges over 5,000 fixed-seed chapter resamples. Adjacent chapters from one novel need not be independent. Intervals describe variation in this sample and do not generalize across titles.

## Blind comparisons

For English fluency use the same two-way question as the [external calibration](calibration/README.md). The source mode adds the matching Chinese chapter and asks a different question. It cannot be calibrated from English-only fluency ratings.

```sh
node --experimental-strip-types src/translation/review.ts prepare \
  "$direct/records.jsonl" "$candidate/records.jsonl" "$private/fluency" fluency "$seed" 40
# Point the loopback settings at the judge, preferably from a different model family.
node --experimental-strip-types src/translation/review-judge.ts \
  "$private/fluency/pairs.jsonl" "$private/fluency/votes.jsonl" "$judgeModel"
node --experimental-strip-types src/translation/review.ts score \
  "$private/fluency/key.json" "$private/fluency/votes.jsonl"
```

Use a fixed nonempty shuffle seed. Omit the final count to include every pair. Change `fluency` to `source` only with independently aligned bilingual material. The generator never receives rating keys. The reviewer sees the texts without system identities, task identifiers, hidden checks or prior ratings. Each distinct pair appears in both orders in fresh prompts. Identical outputs count as automatic ties without model calls. Empty outputs block review until counted and handled under the registered failure policy. Keep their failure totals explicit.

The judge returns A, B, TIE or ABSTAIN. Other replies and incomplete generations count as abstentions. Only consistent choices across both orders win. Position conflicts, mixed tie and choice, stable ties, identical outputs and abstentions contribute zero to net preference and remain in its denominator. A stable candidate win contributes +1, a stable loss −1. The report lists each outcome and position totals. A person can review one independent copy of the packet using the same ID and preference fields with lowercase labels. Preserve each reviewer's votes separately. Do not describe machine preferences as human taste or proof of publication quality.

The released DITING material covers few independent source groups. The [collaborative translation collection](transfer/README.md) supplies a separate check against professional post-edits in general domains. Report both as diagnostic derivatives. Keep them out of the novel-specific aggregate.

## D7c2 reviewer sensitivity

Run the same calibration presentations with a separate votes path for each method. Append `contrast` or `evidence` after the judge model ID. The first names concrete defects to look for and requests a short verdict. The second uses the same comparison criteria and asks for a brief observation before a final label on its own line. It allows 112 generated tokens instead of 20. Only a complete reply with a valid final label is scored. Both are English-only methods. The default method remains `plain`.

These two alternatives were proposed after the first reviewer often predicted a tie on human-separated examples. This makes the calibration exploratory. Report all methods, including their costs and the number of pairs that receive the same preference when reversed. Use their results as leads for close reading. A model agreeing with individual ratings on short sentences may still be a poor judge of long passages or of the underlying story.

## D7d localized repair diagnostic

This auxiliary measure arose from development inspection. In a long paragraph a correct grammar fix plus a comma scores zero for exact paragraph restoration. Keep the two strict measures, and also compare the changed token span plus one surrounding word on either side where available. Normalize case, internal apostrophes and punctuation. Require both the original and corrupted local sequences to return to their original occurrence counts. If both counts still match the corrupted draft, label the defect as retained. For other wording label the case unresolved. Misaligned output receives no credit. Repeated word insertions include the repeated word and the following word in the original anchor. For example, an unchanged duplicate still contains the expected two-word phrase, so checking both counts is essential.

This measure can miss legitimate paraphrases. It can also miss new mistakes elsewhere, including in the same paragraph. Report restored, retained, unresolved and unaligned counts beside exact and collateral outcomes. Neither the editor nor its safeguards receive these anchors.
