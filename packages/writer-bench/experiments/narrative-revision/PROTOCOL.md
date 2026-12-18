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

## External prose reviewer check

Use both English files from the [WritingPreferenceBench release](https://huggingface.co/datasets/m-a-p/Writing-Preference-Bench/tree/676d7114ce37ad5d8eff5b39f3648b855730bf77). The [authors](https://arxiv.org/abs/2510.14616) describe human ratings for generated writing in several genres. This is a pairing problem with different stories. The published preference considers more than prose. It is useful to test a systematic tendency to favor a longer piece. Do not interpret an agreement as a measured improvement in translation.

Read WP_bench_english-1.json followed by WP_bench_english-2.json, each with 600 rows. Respectively require SHA-256 49a952b788d8239efd07cb4cfd048b7c84cb9159a9e65c26784918d65960c4b7 and 24352761e3e55c034bf57d341ae02be561820a94df92f41cfac796fab1a5cc18. Keep the full texts outside the repository. Preserve release order. Choose by tag and length alone.

* Genre takes all 22 仙侠小说, 22 武侠小说 and 26 玄幻小说 pairs. These 70 pairs represent 21 prompts. The published choice is longer in 64.
* Matched takes all pairs with tags 古装小说, 小说-故事, 科幻故事, 奇幻-魔幻故事, 悬疑-推理故事, 日常故事, 情感故事, 游戏小说, 历史故事, 军事小说, 体育小说 or 童话-寓言 for which ten times the larger whitespace word count is at most eleven times the smaller. These 37 pairs represent 32 prompts. The published choice is longer in 19.

Use both model reviewers at high effort in the original blind prose task without the generation prompt, writer identity, word counts, ranking or score. One complete pair per request in each order. Keep splits and ties in the denominator. Count the number of times length alone agrees with the release and stratify by length direction and rating gap. This is a custom diagnostic applied to two selected subsets. No prompt tuning, reranking or editor selection using these responses. Preserve all model usage including failures.

## Whole chapters

Reserve the first two successive viable chapters starting at 197, with 196 available as context. Consider up to chapter 204 in numeric order. Require the preceding chapter, paired edition checks as above, full English coverage, nondecreasing Chinese focus ranges with verifiable endpoints and no uncertain windows. Record all pre-edit failures. A chapter pair is successive only when the chapter numbers differ by one. A stage execution failure pauses the job. There is no post-edit substitution of easier chapters.

Run the complete six-stage editor and the selected candidate from identical alignments. Use the original preceding paired chapter as evidence for both, never the previous output. Review differences in repeated terms, temporal continuity, dialogue, layout, and across window boundaries. Check the review workflow using synthetic fixtures and a real proof copy, preserving every original. This operational sample measures feasibility and helps find workflow faults. It cannot override confirmation or select a different candidate. Additional operational chapters will require separate registration before access.

### Extension after original operational preflight

The original ranges failed before editing. Source 196 was absent, hence 197 had no paired predecessor. Chapter 198 alone could not form a pair because 199 was missing. Chapter 200 had no predecessor. The full alignments for 201, 202, 203 and 204 rejected every one of 11, 12, 12 and 11 windows, respectively, for unrelated content. Keep those failures and their costs. Do not substitute guessed chapter numbers.

Before viewing new passages, extend the operational search to 205–240 in English and 196–258 in Chinese. Search first and last excerpts of each English chapter within 18 Chinese numbers using GPT-6.3 Astra high, up to three English documents per comparison. Start at 205. Work in blocks of nine English chapters and continue only until obtaining an eligible triple or exhausting the range. Retain the last two candidates at each block boundary. Require a run of three consecutive numbers in both languages, each with matching content at both ends. This supports the original requirement for the preceding paired context. Verify all three complete alignments independently and inspect uncovered or duplicated boundaries before proceeding. The first serves only as prior context. The other two are the new operational sample. Stop on execution failures for exact replay. Preserve rejected matches. No use of these chapters to rank treatments or establish accuracy gains.

Do not view or use the confirmation chapters for this diagnosis. If the same-number confirmation sample proves insufficient, record how many chapters passed and why the others failed, before any new registration or use of other chapters. Maintain the chosen editor, scoring criteria and selection rules across any recovery.

### Qualification staging

Reprise passes the development direction checks on both models. Generate it for the 12 previously aligned qualification chapters, starting with the same six-stage control, folio and reprise. Use the original settings. Its outputs, ballots and audits stay out of all later prompts. Keep the qualification decisions sealed until remaining candidates have been specified using development only. No peeking or editorial revision against a qualification loss and then reporting the result as fresh. Qualification guides the choice of a fixed treatment for the reserved sample.

### Checking omissions independently

Two locator batches returned a run beginning at English 215 with Chinese 201. All three complete alignments passed. The first chapter is preceding context only, its final uncovered Chinese paragraph is an author note. All 22 English windows of the two current chapters had verified endpoints. Four source paragraphs in the first chapter and one in the second overlapped adjacent windows. Inspection nevertheless found an apparently omitted speech inside a valid match. Count that observation as a design example, never a held-out discovery.

Use both original current chapter drafts and their final proposed copies for the coverage test. For a controlled test take each original chapter and identify interior English paragraphs with a complete independent one-to-one mapped source paragraph, based on both original readings. Exclude any mappings shared with other source paragraphs, direct neighbors of a missing or uncertain region, quoted material spanning multiple paragraphs and passages with fewer than twelve English words. Sort eligible pairs by digest of chapter and paragraph indices, take the first three with at least four intervening English paragraphs. Delete their English paragraphs in a separate private copy. Run the same detection procedure on both altered chapters, wholly blind to the planted locations. Report all original, final and altered counts plus exact localization of omitted source paragraphs and English insertion points. If few pairs qualify, report that count. Use the original editing results unchanged. Treat the result as an enriched diagnostic on previously mapped paragraphs.

### Selecting a small qualification field

Include reprise, then at most two further treatments from the registered development trials. Require a net stable English advantage of five points or more and nonnegative local source net on the primary reader, positive English net and nonnegative fidelity net on the other reader, nonnegative primary context net, no new material or critical error confirmed relative to fourth and complete proposals. Rank the eligible additions by the smaller English net across readers, then the smaller local fidelity net, then the lower cumulative editing token count, then alphabetical order. Also compare the already locked six-stage control against direct for scale. Leave the remaining qualification judgments sealed until selection by this rule.

Qualification uses the same sampling and model settings. Both models evaluate every candidate against fourth on both rubrics. For each candidate also use full chapter votes and a direct change audit. Select at most one primary for final confirmation, requiring the same gates as above on qualification, in the same ranking order. If no treatment passes, document the failure before another search or a different test. Do not lower thresholds in response to an outcome.

### Selector replay amendment before qualification

The initial council job was launched from a working copy. Its anonymous candidate IDs used the presentation key and index. The committed selector additionally binds the private seed. The first request plans could not be reconstructed exactly, even though the stored rankings reproduce the same final choice for every case. Keep the first result and its costs as a pilot. Do not use it to rank or promote a candidate.

Use a single clean development run from committed council code d3423dc28 and the original three frozen input proposals. Use the same high effort, one case per request, the same rubrics and new independent randomization. Recheck both orders and source conditions. Include this run's outcome even if it is worse. No other treatment or existing ballot is replaced. Require exact offline replay before including council in qualification. This amendment precedes any inspection of qualification results.

### Locked qualification treatments

The three treatments entering qualification are reprise, proofread and council. Use the [recorded recipes](PIPELINE.md). Reprise, direct, fourth and their scheduled assessments can already exist at this point, but the qualification outcomes have stayed sealed. Do not replace any completed assessment. Evaluate the remaining two methods against the same incumbent and chapters. Apply the published gates and ordering without reference to operational results or public calibration preferences. No further candidate can enter this field.
