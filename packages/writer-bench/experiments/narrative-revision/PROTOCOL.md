# Selection and comparison protocol

[D5](DESIGN.md) · 18 December 2026 UTC

The [earlier report](../literary-revision/RESULTS.md) compared stronger editing with a single direct pass. The control here is the **entire six-stage workflow**. Keep its prompts, constraints and high-effort model constant on the same new readings. No borrowing of previously scored chapters as fresh confirmation.

## Private sampling before evaluation

Use the paired early editions previously checked by [transfer.py](../literary-revision/transfer.py). Look up explicit chapter numbers and verify headings. Private source and English paragraphs need not correspond one to one.

| Sample | Eligible chapter numbers | Target | Purpose |
| --- | --- | ---: | --- |
| Development | 41–74 | First 12 viable chapters | Search and failure analysis |
| Qualification | 76–109 | First 12 viable chapters | Compare credible candidates with the incumbent |
| Confirmation | 112–195 | First 32 viable chapters | Test the locked choice once |
| Optional whole chapters | 197–240 | Register before use | Measure continuity and review on complete scenes |

Keep the preceding chapter only for backward context. Start extraction one chapter earlier than each range. The preceding chapter must be available, but need not be an evaluated chapter. Do not use another evaluated chapter's generated edits or feedback as evidence. Exclude 51, absent from the raw filename inventory. Never substitute a different chapter after looking at editor outputs. For each chapter use the established cases.pick rule with one window of 105–255 English words in each half. The rule chooses by a hash of the chapter and window positions. Align both windows to the same full Chinese chapter with the existing cases.job prompt. Each endpoint must have a verbatim cue. Accept clear and explicitly partial correspondences. Reject the chapter if the edition is missing or mismatched, heading or markup fails, there is no eligible window, the source boundaries cannot be verified or either window is uncertain. Count exclusions. Transport or schema failures stop the affected job and preserve its receipts. If alignment fails systematically, investigate the edition and document a revised method before generation. Never use protected final chapters to choose a method.

## Measurement

Use the regular signed-in Codex CLI in isolated no-tool calls. The current build passed synthetic generation and exact replay on GPT-6.3 Astra and GPT-6.2 Astra. Use GPT-6.3 Astra high for the original control, primary comparisons and conventional audit. Batch up to four passages for control editing, five for reviews. Use a fresh hidden seed per comparison, independently shuffled A/B and B/A presentations and the same English and source rubrics as in [the blind scorer](../literary-revision/BLIND.md). Preserve all cases in the denominator. Use whole-batch abstention for invalid coverage or blank reasons. A failed execution may be retried up to four times with verified identical request settings and preserved costs. Completed unfavorable judgments are never regenerated. Report net stable preference as 100 times wins minus losses divided by total passages, with the difference taken before division. Resample chapters 10,000 times using seed zero, as in the prior implementation.

Track source repairs and introductions through the separate [audit](../literary-revision/FIDELITY.md). Check additional risks in anonymous qualitative readings and a context-aware review. The same model family has correlated blind spots. Track source terms and continuity independently. Include unchanged outputs, harmful interventions, abstentions, cost and alignment quality. The prior evaluation materials and fresh tuning comparisons are diagnostics. The primary sample remains reserved for the frozen treatment. Do not combine conclusions across different editions, controls, planted errors or external scores.

## Promotion

To be a general replacement, a candidate needs a net stable English gain of at least five percentage points over the six-stage editor, nonnegative net fidelity preference, no extra confirmed material introductions and zero introduced critical errors. A candidate with fewer verified material problems and at most a five-point English loss is eligible as a separate fidelity option. Measure automated and qualitative evidence separately. Use stricter standards for automatic decisions than for proposed revisions. Seek replication across chapters and reviewers and inspect adverse results. Small effects on reused samples are exploratory. Register final comparisons, any additional safeguards, decision rule and a single primary before confirmation. If a candidate fails confirmation, keep the incumbent and report why.

### Development trials and early controls

Measure the six-stage control against direct and line. Run separate source audits of the direct and complete versions. Compare cadence and scrutiny with fourth. Compare counterdraft with direct and fourth. All three challengers start at high effort and a batch size of two to allow longer context. Use the 3,000-character default for neighboring evidence. Record lexical cue coverage, corrections withheld and source losses separately. Do not silently treat structural success as agreement on meaning.

The preflight used the first alignment block as specified. The candidate chapters were 41–50 and 53–54. Exclude 51 for missing source and 52 for its missing predecessor. A custom run has no book-specific exclusion. The preflight reused the old sampled cases format without adding even an inferred glossary. Earlier term matches are isolated to the new contextual methods. Larger later trials will be registered separately.

### External controls

Select the 29 natural accuracy contrasts from the frozen 2020 WMT Chinese-to-English release using [the audited procedure](EVIDENCE.md). The good version is reference. The other is contrast. Present contrast vs reference without labels to both reviewers on fidelity. Separately, treat reference as the original and contrast as its revision for the primary source audit. Confirmed material introductions are detections of a marked discrepancy, conditional on the cited issue actually matching the human annotation. A disagreement about another issue is not a hit. Report the 16 cases without fluency or style warnings separately.

To check unwarranted objections, group qualifying error-free outputs by source, veto inconsistent duplicate texts as in the positive selection, and take the first two different translations by lexicographic system name, ordered by document then numeric position. Exclude the 29 positive documents. Keep only the first eligible position per document, stopping at 29. Score the contrast vs reference and the same audit orientation. A strong preference or machine objection on this control deserves inspection. Both human-approved versions can still be imperfect. Report these results independently of the novel tests. Calibration measures the instruments. It does not choose an editor.

For external literary comparison lock a single first translation of DiscoX prompt IDs 26 and 79 (fiction) and 1, 51 and 86 (essays). At confirmation compare unchanged draft, complete incumbent and primary challenger against the 27 fiction and 26 essay criteria. Keep the official requirements out of every editing and selection request. Score independently, one document at a time. Report individual document and genre counts, including losses and unresolved transitions, alongside the novels. Treat each as a case study. This custom adaptation estimates performance against published criteria. It produces no official DiscoX score.
