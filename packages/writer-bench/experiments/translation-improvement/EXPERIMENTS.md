# Development protocol

D7 of the [translation improvement study](DESIGN.md). Registered during the direct development run. No validation or sealed passage has informed this plan.

## What the first 70 direct edits revealed

All 70 windows changed. Four no longer had one output paragraph per input paragraph. Of the 573 paragraphs in count-aligned windows, 387 changed. Inspection confirmed two different spelling errors introduced into the same main character's name. Other automatic alerts reflected benign paraphrases or changes of capitalization. The safety and usefulness of an edit must be tested separately.

## What to compare

1. Start with identity and a general direct edit. [Tan et al.](https://aclanthology.org/2026.acl-long.268/) found that a simple segment-level refinement is a serious baseline for literary translation. Preserve the same prompt, evidence, model and decoding for repeat controls.
2. Reuse direct completions to test a postprocessor without a new model call. Validate line counts and content against the original. Compare conservative rejections at paragraph level with rejecting entire windows. Collect reasons, rejected edits and retained text separately. A rejected proposal is distinct from a model that chose to make no edits.
3. Try a sparse alternative. Ask for changed paragraphs by ID, and allow an explicit empty set. Resolve each change against the exact original. Require unique known IDs, nonblank plain text, complete replies and the original paragraph structure. Report raw contract failures and repaired prose separately.
4. Compare the simplest format at fixed cost with selective safeguards. [TARL](https://aclanthology.org/2026.wmt-main.119/) motivates protecting terms during later edits. [TermJudge](https://aclanthology.org/2026.wmt-main.6/) motivates looking past exact matches during review. These studies cover other domains. Test which locks help here. Count unsupported changes to character roles, quoted speech and degrees of certainty. Inspect valid variation as well as losses.
5. Based on the errors, test a narrower request, a passage-specific term list, better context, a sentence-level local correction or a bounded retry. Change one factor per diagnostic where feasible. Keep failed experiments in the record. Keep source-grounded repairs distinct from English-only preservation. Conflicts with approved wording should go to review.
6. Test full chapters in addition to window samples. Reconstruct them by passage ID, verify complete contiguous coverage, inspect window seams and provide a read-only local comparison. Make the selected revision path usable for fresh input through an explicit command with separate output files.

## Controls and measurements

The initial pilot covers English-only chapters 1–60 and Chinese-grounded chapters 1595–1600. Also use a distributed development sample for generalization and run the direct editor across all development windows. Development samples may overlap. They provide observations for optimization only. Natural and seeded suites remain separate. Compare raw and accepted edits at the same model setting. Limit the cost of exploratory variants by first testing on matched subsets. A filter applied to saved completions inherits all of their generation tokens and latency. Never claim inference savings from offline replay.

Record exact planted recovery with no other changes and recovery of the edited paragraph. Check natural windows for substantive shifts in facts, names, ambiguity, terms, tense, dialogue and voice. Evaluate disagreements in both orders with a separate model, after checking its fluency decisions on DITING. Low agreement means preference is exploratory. Independent human review is still needed. Compare with general Chinese-to-English post-edits in a separate WMT diagnostic. Keep external and book measurements distinct.

## Private source probes

In development only, select a small set of matched Chinese and English passages across chapters 1595–1630. Manually inspect alignment of whole turns including mergers. Annotate one deliberate, unambiguous meaning error per item, such as an actor, quantity, relationship or polarity change. Keep original, defect, acceptable evidence and rationale in a separate key. Do not ask the generator to find a preannounced error. Compare clean and altered drafts, with and without the aligned Chinese text. Score specific repairs and damage separately, retaining unresolved cases. Report these as author-created diagnostics. No claim of independent professional labeling.

## Reading the results

A local reader consumes two complete single-target records files from the same tasks and an optional third. It shows the English input alongside the proposed prose, surfaces differences and available Chinese evidence, and reports coverage. Require complete matches of tasks and paragraphs before presenting a chapter as whole. Keep the reader offline and escape arbitrary text. A reading copy is private, never a public demo.

The validation decision and minimum effect will be recorded before opening validation. Freeze the final models, code and evaluation before touching the sealed corpus. No prompt or threshold tuning on sealed outcomes.

## D7c implementation

From `packages/writer-bench`, use the environment from [the controls](BASELINES.md). All below use the same endpoint and greedy decoding. The two direct variants use identical prompts and change what the application accepts after generation.

```sh
# A fresh sparse run
node --experimental-strip-types src/translation/baseline-run.ts \
  --suite "$private/ri-sample.jsonl" --out "$private/sparse" \
  --strategy sparse --model-id "$model"

# Exact replay using the raw completions already collected
node --experimental-strip-types src/translation/editor-replay.ts \
  "$direct/records.jsonl" "$private/local" guarded
node --experimental-strip-types src/translation/editor-replay.ts \
  "$direct/records.jsonl" "$private/window" guarded-window
node --experimental-strip-types src/translation/editor-replay.ts \
  "$private/sparse/records.jsonl" "$private/checked-sparse" sparse-guarded
```

The sparse request names each editable paragraph and permits a single UNCHANGED result. Unknown and duplicate IDs, malformed lines, empty edits and incomplete generations invalidate the response. Copying an original paragraph is allowed. The original text is always used for omitted IDs. Raw outputs and rejected IDs remain in private artifacts.

The local guard checks changes in multiword capitalized phrases, numbers, negation, modal expressions, speaker pronouns, quotation count, format and the fraction of shared words. Withhold a changed paragraph if it introduces or drops more than a quarter of its words, allowing one changed word when at least one word is retained. The window variant withholds the entire window on any such alert. The local and sparse guard variants withhold only affected lines. Format or count failures return the original and an explicit invalid status. A changed paragraph that requires a source-supported change of speaker, number or polarity will also be withheld. Test this limitation on the bilingual challenge.

These rules partly overlap the automatic alerts. A drop in alert rate alone is expected by construction. Check independent repair outcomes, blind preference, rejection reasons and actual name errors. A word inventory cannot reliably detect reordering or an altered causal relationship. The original and replacement remain available for human review.

## Development observations before the second iteration

The direct editor changed 489 of 490 English development windows. It broke count alignment on 28. Among count-aligned outputs, 3,093 of 4,415 paragraphs changed. Local checks retained 1,892 changed paragraphs. A whole-window veto kept 293. In the bilingual track there were four count failures in 36 windows. One response echoed the editing instruction. The full chapter can contain boilerplate. For a separate check use manually aligned passages without site text.

On the first 60 English probe windows direct revision restored 12 original paragraphs exactly. None of the 60 whole windows matched the unaltered text. The local veto also restored 12 and the whole-window veto restored three. In particular, a passage could lose credit for an unrelated tense change after correctly repairing the grammar. Add the [localized measurement](EVALUATION.md) to see how often this happens.

The next experiments vary the editing request and the scope of an individual change. Compare a restrained paragraph editor against the initial sparse request, holding the contract fixed. Try requiring a unique original span for a local replacement. Test the effect of checks on the same raw responses. Keep the controlled task generator and its class labels out of the editor. Test actual English, bilingual meaning changes, clean controls, genuine professional post-edits and whole chapters separately before selecting a method. Preserve protected content and allow questionable source corrections to be reviewed separately.

## D7d2 localized editing trial

Applying the auxiliary measurement to the first 60 English probes gave 46 locally recovered phrases for direct editing, 37 after the paragraph guard and nine with the whole-window veto. The unmodified controls recovered zero. The veto protects many sound lines but also discards useful fixes. Test whether requesting less rewriting is a better first defense than rejecting an expansive edit after generation.

- **Focused** keeps the sparse paragraph format and narrows the brief to identifiable faults. It asks the editor to name only affected paragraphs, respect intentional style, avoid retelling, and return no changes when uncertain.
- **Fragment** uses the same narrow brief and asks for an exact unique substring within a passage plus its replacement. Refuse malformed, duplicate, ambiguous, blank, unsupported or out-of-scope edits. A fragment cannot replace part of a word. Apply each change to its own original passage, without cascading substitutions.
- **Guarded variants** replay each output through the same paragraph policy as the earlier comparison. Keep model-authorized changes and withheld proposals distinguishable. A source can justify changing an actor or quantity, so separately evaluate the unguarded and guarded bilingual outputs.

Run on the same first 60 English and first six bilingual development sample windows, both natural and seeded. Compare timing, tokens, raw invalidity, local and exact recovery and unrelated changes. A focus on precise corrections can miss literary improvements. Inspect representative output in addition to scores. Then evaluate the promising variants on a disjoint development sample and independent controls.

## D7d3 local acceptance inside a paragraph

Among the 490 English development probes, 368 direct replies restored the local words around the planted fault. The local paragraph veto retained 264 of these. In 43 of the 104 lost repairs a capitalized phrase changed somewhere in the paragraph. Other causes included changed pronouns (34) and polarity (23), with overlap. The whole-window policy retained just 67 repairs. Retire the whole-window policy from further selection.

Test a narrower filter on the same saved replies. Match unchanged words in order and identify isolated changes with stable surrounding words. Keep the original typography and punctuation outside accepted spans. Reject multiword substitutions, boundaries with punctuation changes, unfamiliar capitalized words, nearby competing changes, and protected factual markers. Start from the original, and require that every accepted fragment still passes the paragraph checks when combined. Do not splice words across paragraphs or accept a repair from a response with invalid alignment. Explicitly log partial acceptance. This does not establish semantic equivalence. Independent substitutions can interact even across word boundaries. Evaluate edits that survive, words lost to veto and independent source cases before deciding whether to keep this filter.

A synthetic check caught a risk before scoring. A single invented adjective fit both length and token overlap limits. Limit word insertions and deletions in this trial to common grammatical words. Leave content-word additions and deletions for manual review. The filter still permits a one-word substitution, which can change meaning. It intentionally leaves punctuation-only improvements uncommitted. Test that limitation on actual examples.

On the same 490 saved replies, the local filter recovered 287 anchored phrases, 212 full original paragraphs and 47 unchanged-except-for-repair windows. The unfiltered editor recovered 368 anchored phrases, 80 paragraphs and two windows. These measures move in opposite directions. The filter also changed 1,146 paragraphs in the corresponding unperturbed passages. Spot checks found a spurious switch from singular to plural in a creature classification, a change of direction in dialogue and shifts out of the story's past tense. Even an output with no automatic preservation alerts can be wrong. Keep the method as an ablation and seek a stricter acceptance signal for unattended suggestions.

## D7d4 development confirmation

After the initial matched prompt pilot, test promising methods on additional chapters sampled across the rest of development. Select every fourth English chapter from 101 through 477 inclusive (95), plus every third bilingual chapter from 1603 through 1627 inclusive (nine). Reuse the identical sampled passages in the direct controls. The direct editor saw these tasks in the development study, so this remains an exploratory comparison.

Use all paragraphs of English chapters 1–3, 190–192, 297–299 and 468–470, and bilingual chapters 1595–1596 and 1610–1611 for whole-chapter checks. This includes cases of term drift identified earlier. Compare coverage and seams across consecutive chapters. Do not add their outcomes to the window comparison. Test the four manually aligned source conditions separately. Report results on the general professional edit sample as a transfer diagnostic.

The fluency comparison on the first 60 development windows was highly sensitive to presentation order. When comparing the English input to the paragraph-guard variant, the reviewer chose the second presentation 105 times in 110 votes. Even the best of the three small calibration results therefore gives no reliable route to an automatic literary quality claim. Retain the votes for audit and retire this reviewer from selection.

## Source fact audit

The formal checks could only recognize a correct or incorrect anchored fact when most of its sentence survived. On the 36 altered drafts with Chinese evidence, direct editing produced one known repair and 35 unresolved readings. A wording change is insufficient evidence of either success or failure.

For close reading, pool the four direct-output conditions, mask condition and system names, deduplicate identical renderings within an item and randomize order. Each private card contains a short Chinese cue, Chinese context, an English rendering and two contrasting English descriptions of the fact presented in random order. Reviewers identify which description matches the output, irrespective of which description matches the source. A different value, missing fact or ambiguity gets its own label. Two separate agent sessions assess the same cards in independently shuffled orders without generation prompts, keys or measured scores. Count disagreements before inspecting them. Use the separate condition map and key only to aggregate. These are model-assisted checks of an explicitly nominated fact, separate from independent human review or a comprehensive fidelity score.

Next, test a bilingual-only request to report an actual contradiction, identify a verbatim Chinese cue and replace a unique existing English span in a named paragraph. Enforce literal evidence and proposed edit boundaries. Direct the editor to leave alternate phrasings and unconfirmed changes alone. Return visible evidence for review. A matching substring alone cannot prove that the correction is warranted. Measure changes on both the original English and the altered copy. Also test a constrained same-language edit without a separate source-check step.

## D7d5 reviewable bilingual corrections

The `source-check` strategy requires the matching Chinese passage in the task. For each proposed correction it requests a paragraph ID, a unique English span, a replacement and a literal Chinese citation. Require at least two Han characters in the quoted evidence. Reject malformed records, missing evidence, unknown or repeated IDs, nonunique matches, unchanged replacements and replacements over 30 words. Show successful proposals through `artifacts.data.citations` with each before and after. This verifies that the strings occur in the evidence. It cannot establish that a citation supports the proposed change. Keep review separate from applying a correction.

Run the two Chinese-evidence suites in [the private challenge](grounding/README.md) with `--strategy source-check` under the same model settings. Compare against the direct editor on the same inputs. No English-only source-check run is defined. Use the separate focused control for editing without Chinese.

## D7d6 prompt and format comparison

Of the first 60 unaltered English tasks the sparse prompt copied 534 of 536 paragraph IDs, including unchanged text. This increased generated tokens while maintaining alignment. On 60 probes the sparse format recovered 54 local phrases and 17 exact paragraphs, but no entire window. The focused prompt under the paragraph guard recovered 33 local phrases, all of which restored the entire window. It also had seven invalid responses on natural input. Fragment replacement had 15 invalid responses on natural input and 14 on the probes. A viable approach must improve the amount of useful work as well as suppress unnecessary changes.

On the 142 deduplicated direct outputs for 144 bilingual challenge conditions, two blinded agent sessions agreed on the designated fact in all cases. The 36 normal inputs preserved the fact with and without source evidence. The 36 altered inputs yielded 25 correct facts with Chinese and none without. The agents assessed the stated fact only. They may share model biases. This analysis is exploratory and cannot substitute for a professional translator. In contrast, the exact source-check contract failed on 33 of the 36 unaltered units before any review of the changed units. One common failure added a fifth field after reproducing the entire original text.

Try two simpler contracts, with no changes to the earlier variants.

1. **Copyedit** keeps the focused brief and explicitly returns all numbered paragraphs. Validate the entire set. Compare before filtering, with the paragraph policy and with the local policy. Evaluate on the same pilot. The model must preserve each paragraph's original ID. A complete contract failure returns the original and is counted separately.
2. **Source lines** asks for complete English lines citing a Chinese paragraph ID. Require every ID to exist and every English line to be represented once. Resolve evidence directly from the source. Withhold substitutions too broad for a factual check. Accepting a citation is a mechanical check, never automatic approval. Rate both original and altered bilingual inputs, and inspect the evidence for actual support.

All confirmation runs use fresh output directories. The initial focused English probe run overlapped adding a separate bilingual mode to the shared target file. Repeat that focused pilot from a single code revision and check whether outputs match. Report any difference.

## D7d7 recovery policy

Strict complete copyediting with paragraph checks restored all text exactly on 42 of the 60 perturbed English passages and altered two paragraphs on the corresponding natural sample. Ten responses failed ID checks in each condition. Eight had the correct numeric ID sequence with the p prefix omitted throughout. The other two contained a shifted sequence and IDs starting at one for a noninitial passage.

The two experimental postprocessors retain the original raw output. First allow a bare numeric representation only when the complete ordered list of numbers matches the p-prefixed focus list one-for-one. A partial set, mixed notation, changed order or a Chinese c prefix is never rebound. Then consider one separate focused reply solely for remaining invalid cases, with the same task and decoding. Use the existing separate generations for this estimate and charge their full measured token and time cost on those cases. Never inspect gold edits to choose whether to retry. Keep invalid outputs, content vetoes, returned unchanged text and accepted revisions distinct. Do not call an identity fallback a successful repair.

Compare sparse, focused and complete modes on the disjoint development sample. Prefer the least complex method that achieves high local repair and exact full-window recovery while seldom changing unrelated paragraphs. Evaluate changed wording on the unaltered sample. Treat high rejection or excessive caution as a limitation. Record final criteria before the separate validation split is opened.

In the initial pilot, accepting the eight complete numeric sequences raised exact-window recovery from 42 to 48 of 60. Retrying two invalid cases recovered no additional exact windows. On natural input the two proposals that passed ordinary paragraph checks were both harmful. One introduced spurious markup in a name and the other inserted an ungrammatical string of function words. Keep those results. Add an explicit conservative alternative that accepts at most a single word insertion, deletion or substitution within a changed paragraph and withholds new markup, while retaining the standard paragraph checks. Score this variation independently. It cannot certify factual correctness or style.

Replay examples use separate, matched checkpoint runs from the same tasks and model. Here `first` is a copyedit run and `second` a focused run. The second is needed for the paired-file check even in the no-retry replay.

```sh
node --experimental-strip-types src/translation/polish-replay.ts \
  "$first/records.jsonl" "$second/records.jsonl" "$private/compact" compact
```

The first 60 English probes yielded 50 entirely restored windows using the single-word limit, ID normalization and a single retry where needed. The unaltered pilot kept all 60 windows. One of those 60 was an invalid-response fallback. These are development results. The perturbations typically involve one word, so this comparison favors restraint and says little about how to fix longer mistranslations. Verify independently on natural prose and source-based cases.

## D7d8 selection before validation

The additional 95 English chapters gave the compact approach 63 exact recoveries versus zero direct, and 68 local recoveries versus 67. The latter difference was uncertain. Copying cannot earn repair credit. Of the six changed natural windows, inspection found a stray letter inside a title, an extra preposition inside a term and an article removed from an idiom. Other changes included a possible shift from past to present. The remaining nine bilingual windows were all unchanged on the unaltered inputs, and three of nine introduced faults were fully restored, versus one with direct editing.

The candidate for validation is **proofread**. Use complete copyediting, exact numeric reference normalization, a single focused retry on invalid replies only and the compact policy. Additionally keep length changes that add or remove distinct words, tense changes to common auxiliaries, changes between progressive and past participles, and newly introduced single letters in a review queue. The reading copy preserves the original when the queue takes a change. Preserve rejected proposals and why they were withheld in the audit. The policy favors small corrections and does not aim to rewrite a voice. This is the last development intervention before validation.

### Validation decision

Freeze the following rules before opening chapters 491–560 and 1631–1642. Compare the direct baseline and proofread on all 70 English and 12 bilingual samples, both unaltered and with a single mechanical perturbation. Separate estimates by novel. All cells must have a recorded outcome and identical input tasks per pair. No replacements of difficult samples. Count invalid replies, including those handled by fallback. Keep any transport failures and record retries. Evaluate at temperature zero and 1,024 output tokens per attempt using the registered 4-bit editor, with up to one focused retry. Each candidate receives exactly the same English and source evidence as its control.

For the main English-only study require all of the following, carried through unchanged to the sealed evaluation.

- Improve exact whole-window restoration on the planted suite by at least 20 percentage points. The chapter bootstrap lower 95% bound on the paired difference must exceed zero.
- The local phrase recovery point estimate may fall by at most 10 percentage points. This is a practical guardrail, not a statistical noninferiority claim.
- No increase in collateral changes on the perturbed set or flagged windows on the natural set. All candidate outputs must preserve paragraph counts. Final invalid responses must be at most 10% of each suite after retries.
- Sum of candidate input plus output tokens, including retries, at most 1.5 times direct across the two English suites. Wall time is descriptive on the shared machine.

The bilingual sample, professional transfer diagnostic, blind reviews, chapter runs and actual changed lines are separate descriptive outcomes. Do not imply a broad translation-quality gain based on the mechanical test. If a gate fails, keep the candidate experimental, report the failure and still run the locked comparison without tuning on either validation or final examples.

## D7e validation outcome

The rule set registered in commit `165a57dec` passed on the 70 English validation chapters. Proofreading fully restored 52 of the 70 perturbed windows versus zero with direct editing. The paired difference was 74.3 percentage points with a 95% chapter bootstrap interval of 64.3 to 84.3. Local phrase recovery was 53 versus 51. The small local difference had an interval from −11.4 to 17.1 percentage points. The point guard passed, but this does not establish higher local repair ability. Collateral changes or alignment failures affected 1 versus 70 windows. Candidate outputs remained aligned. Five of 140 inputs required a retry and none ended invalid. The candidate used 124,178 input plus output tokens versus 99,266, or 1.251 times as many.

On the natural English set two paragraphs changed. One edit added a word accent and the other shifted a verb from past to present. That tense change warrants review even though no automatic alert fired. The direct baseline had six unaligned windows and raised at least one alert in 62 of the 70. There is no evidence here that the proofreader made an already edited chapter more enjoyable.

The separate bilingual validation sample had 8 of 12 whole-window restorations versus 1 of 12 with direct editing. Local phrase recovery was 8 versus 7. The candidate left all 12 natural windows unchanged. It used 139,855 tokens versus 105,734. These are descriptive results from the same mechanical perturbation study. No settings changed in response to validation. See the [chapter command](USAGE.md) for a local reproduction path.
