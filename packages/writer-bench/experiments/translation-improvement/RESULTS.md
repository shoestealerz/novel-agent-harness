# What the editor fixed and what it damaged

17 December 2026 · [Study guide](README.md) · [Run the editor](USAGE.md) · [Frozen comparison](PREREGISTRATION.md)

**Use proofreading for suggestions that someone will review. Keep the supplied translation as the reading copy by default.** In 140 held-out *Reverend Insanity* passages with one artificial error each, proofreading restored 96 passages exactly. A general edit by the same model restored zero. It changed other paragraphs in 130 passages and lost paragraph alignment in ten. The general editor often fixed the local problem. On the original inputs the proofreader changed nine paragraphs in seven passages. At least three of those passages contained new errors missed by every automatic check.

The measurable gain was in making a repair **without changing anything else**. The study gives no evidence that a reader would prefer the edited book. Source evidence helped a different task, recovering altered facts in *Mirror Legacy*. That result suggests a useful next experiment with a bilingual reviewer.

## What was tested

We used the supplied polished English *Reverend Insanity*, limited to chapters 1–700, plus the edited English and Chinese raw editions of *Mirror Legacy*, chapters 1595–1654. Every chapter contributed one deterministic passage of roughly 250 words, respecting paragraph boundaries. Each passage also had a private copy with one planted grammar error. All 760 chapters yielded probes. The unaltered passages can contain genuine problems. Preserving them measures restraint.

| Book | Development | Validation | Held out |
| --- | --- | --- | --- |
| Reverend Insanity, English only | 1–490 | 491–560 | 561–700 |
| Mirror Legacy, English with Chinese evidence | 1595–1630 | 1631–1642 | 1643–1654 |

- **Identity** copies the draft. It preserves every unaltered passage and repairs no planted fault.
- **Direct** asks for a careful literary edit, retaining voice, meaning, speaker, terms and paragraph boundaries. It returns the revised prose in one pass.
- **Proofread** requests numbered paragraphs under a narrower brief. The host verifies the entire sequence, accepts an equivalent numeric format and retries a malformed or incomplete reply once. It withholds risky edits and limits accepted changes to one whitespace-delimited token per paragraph. Several kinds of insertions, deletions and tense changes go to a separate review queue. A final invalid reply leaves the draft intact.

Both editors used [the same four-bit Qwen3 4B Instruct 2507 model](BASELINES.md#run-a-same-model-control), greedy decoding and 1,024 output tokens per attempt. Each saw the same English and, where available, the same Chinese chapter. No later chapters, hidden labels or previous outputs entered these requests. We compared the complete methods, including their different instructions. The result cannot isolate the contribution of prompting from that of filtering.

[Validation rules](EXPERIMENTS.md#validation-decision) preceded validation. Commit `180f7d78a` froze the [code, inputs and limits](freeze.json) before final generation. All 22 frozen file digests and the sealed split matched. We verified input membership, model settings, batch digests, trial zero, token totals including retries and complete paired records. No transport failures occurred in the registered comparison. Initial development setup problems with Metal and the reviewer are recorded in [the runtime notes](BASELINES.md).

## Held-out English results

Each row uses 140 chapters. The first six rows measure the seeded copies. The last three describe the separate unaltered copies. An alignment failure counts against exact recovery and counts as collateral change.

| Outcome | Direct | Proofread |
| --- | ---: | ---: |
| Entire original passage restored exactly | 0 | **96** |
| Entire affected paragraph restored exactly | 11 | **101** |
| Original local wording recovered | 94 | 101 |
| Faulty local wording retained | 1 | 38 |
| Local wording unresolved / unaligned | 35 / 10 | 1 / 0 |
| Other paragraphs changed or alignment failed | 140 | 7 |
| Unaltered passage kept intact | 0 | 133 |
| Unaltered passage with a preservation alert | 119 | 0 |
| Unaltered passage with wrong paragraph count | 9 | 0 |

The paired gain in exact restoration was **68.6 percentage points** (95% chapter bootstrap interval **60.7 to 75.7**). The local gain was **5.0 points** (−4.3 to 14.3). In 27 cases only proofreading recovered the local wording. In 20 only direct editing did. The local estimate clears the registered practical floor but cannot establish superior grammatical repair. Intervals use 5,000 fixed-seed resamples within one novel. Neighboring chapters can be correlated. See [the definitions](EVALUATION.md) and [paired counts](results/paired.json).

**Why the numbers differ.** The local check matches words around the fault. Inspection of the 35 unresolved and ten unaligned direct cases found both ordinary paraphrases and changes of meaning. In one case the verb was fixed and a neighboring adverb changed. In another, a duty to act became an inference that the action had already happened. The strict test rejects both. Neither a low exact score nor a disappearing error string establishes semantic correctness.

| Planted fault | Cases | Direct local | Proofread local | Proofread exact passage |
| --- | ---: | ---: | ---: | ---: |
| Article | 60 | 37 | 47 | 47 |
| Repeated function word | 50 | 42 | 41 | 37 |
| Auxiliary plus incorrect verb form | 21 | 10 | 7 | 6 |
| Agreement | 9 | 5 | 6 | 6 |

Articles and duplicates made up 110 of 140 cases. This distribution and the single-token errors favor a conservative editor. The exact test uses the starting edition as the answer key. It penalizes other good choices and rewards leaving pre-existing problems intact.

**Natural changes.** We inspected all nine changed paragraphs in the seven unaltered passages. Three passages contained clear damage, a truncated compound, a verb substituted for a plural noun, and an unrelated noun substituted inside the name of a material. Other changes included punctuation within a recurring technique name and a possessive added to an established title. Across chapters 1–560 the supplied title occurred 67 times and the possessive variant zero times. This count was checked after generation. The preservation alerts overlap the editor's safeguards and miss lowercase terminology. There was no blinded human review of these changes.

### Did the method meet the registered thresholds?

Yes, on both English splits. The gates test mechanical restoration and cost. They do not authorize automatic acceptance.

| English checks | Validation | Held out | Rule |
| --- | ---: | ---: | --- |
| Exact passage gain, percentage points | +74.3 | +68.6 | At least +20 |
| Lower 95% bound, points | +64.3 | +60.7 | Above 0 |
| Local recovery gain, points | +2.9 | +5.0 | At least −10 |
| Collateral cases, direct → proofread | 70 → 1 | 140 → 7 | No increase |
| Natural alerts, direct → proofread | 62 → 0 | 119 → 0 | No increase |
| Proofread unaligned / final invalid across both arms | 0 / 0 | 0 / 0 | Zero unaligned, at most 10% invalid per arm |
| Total token ratio | 1.251× | 1.227× | At most 1.5× |

On the final English runs, 76 of 280 first replies used the accepted numeric variant. Four first replies required a retry. The proofreader left 122 natural passages unchanged by choice and withheld all changes on 11 more. Validation gave 52/70 exact recoveries against zero and 53/70 local recoveries against 51. Neither validation nor final results were used to change the candidate.

| Both natural and seeded runs | Direct tokens | Proofread tokens | Direct seconds | Proofread seconds |
| --- | ---: | ---: | ---: | ---: |
| English validation | 99,266 | 124,178 | 1,017 | 1,156 |
| English held out | 198,129 | 243,182 | 2,021 | 2,286 |
| Bilingual validation | 105,734 | 139,855 | 437 | 571 |
| Bilingual held out | 130,654 | 191,680 | 556 | 789 |

Totals include input and output. Times sum individual cells on the same shared machine. Larger evidence blocks and reuse of the server's prompt cache affect throughput. Local inference incurred no metered API calls. Hardware and electricity were unpriced.

## What happened across complete chapters?

We checked that the ordered input paragraphs matched the imported chapters and inspected the accepted changes and the boundaries they touched. The 15 final chapters overlap the preceding sample. They do not increase its denominator.

| Final chapters | Windows | Paragraphs | Direct unaligned windows | Proofread changed paragraphs | Proofread changed boundaries |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reverend Insanity 561–566, 695–700 | 100 | 910 | 11 | 3 | 2 of 88 |
| Mirror Legacy 1643–1645 | 64 | 466 | 4 | 0 | 0 of 61 |

Direct editing returned 11 fewer paragraphs in the English chapters. In the bilingual chapters it returned one fewer in one window and three extra across other windows. Merging or splitting text can account for differences, so these counts do not prove loss of content. Proofreading preserved all 1,376 paragraph positions, retried 17 windows and had no final invalid reply. One comma clarified a conditional at a boundary. The other boundary edit changed the established title. A comma in a creature description left its syntax awkward. The remaining 1,373 paragraphs stayed untouched. Windows were generated independently. This checks coverage and visible seams, with no guarantee of long-range consistency.

The separate development run covered 12 English and four bilingual chapters totaling 35,912 words. Proofreading left all 1,311 paragraphs unchanged. Its 161 windows included 15 where changes were withheld. A polished book offers limited opportunities to distinguish restraint from under-editing. [Chapter aggregates](results/chapters.json) keep this comparison separate.

### A broader line edit on development chapters

After the final test, we ran the optional `sparse-guarded` editor on those same 16 development chapters. It changed **369 of 942** English-only paragraphs and **65 of 369** bilingual paragraphs. All paragraph counts matched, with one invalid reply falling back to the original. These 434 changes measure the size of a review queue. They have no independent acceptance rate.

Close reading found useful idiomatic reordering and a correct punctuation repair. The same pass introduced an inflected verb after an infinitive marker. In a bilingual exchange it changed a habit of retaliation into a tendency to take offense. It also revised two lines of a three-turn verbal echo while leaving the middle line untouched. The control and optional pass are separate in the [chapter reader](reader/README.md). No result from this supplementary pass informed the frozen comparison.

## Did the Chinese help?

In the held-out *Mirror Legacy* mechanical test, proofreading restored 4/12 passages exactly against zero, but recovered 4/12 local phrases against six. None of the six auxiliary errors was recovered by proofreading. Two probe replies were invalid even after retry. Direct editing had two count errors and one incomplete generation on each arm. The proofreader kept all 12 unaltered windows. Validation had favored proofreading, 8/12 versus 1/12 exact and 8/12 versus 7/12 local. These small sets are descriptive. Chapter 1646 has an [edition ambiguity](corpus/README.md) and contributes to no source-fidelity claim.

The more informative development test used [36 aligned passages](grounding/README.md). We altered one fact in each, such as direction, number, kinship or who acted on whom. We ran the clean and altered drafts with and without the corresponding Chinese excerpt.

- Two blinded agent sessions agreed on all 142 distinct renderings from 144 direct outputs across four conditions. Each assessed only which version of the nominated fact appeared. Direct editing restored **25/36** altered facts with Chinese and **0/36** without. All 36 original facts survived under both conditions. The agents can share biases. This exploratory audit has no independent professional sign-off.
- Automatic matching recognized just one of those direct repairs and left 35 unresolved. Proofreading restored six altered passages exactly with Chinese and zero without. On clean bilingual inputs, strict matching confirmed 35 facts and left one unresolved. Do not treat six and 25 as a head-to-head comparison on the same scoring rule.
- Requiring verbatim evidence in a four-field response failed response validation on 33/36 altered cases. Simpler paragraph citations recovered eight facts under strict scoring, with 16 invalid replies. A matching reference can still point to an unrelated line.

The result supports a separate factual review with targeted Chinese evidence. A monolingual proofreader can confidently preserve a fluent mistranslation. [Diagnostic counts](results/diagnostics.json) distinguish reviewer outcomes from automatic matching.

## How the method changed

On 490 English development chapters, direct edits recovered 368 local phrases but only two whole windows. Filtering entire risky windows reduced local recoveries to 67. Filtering smaller spans raised exact windows to 47 while recovering 287 phrases. This motivated a stricter editing request. The [development log](EXPERIMENTS.md) and [ablation counts](results/development.json) show the sequence, including rejected methods.

| First 60 English probes | Local | Exact passage | Final invalid |
| --- | ---: | ---: | ---: |
| Direct | 46 | 0 | 0 |
| Sparse paragraphs | 54 | 0 | 0 |
| Unique fragment replacement | 23 | 23 | 14 |
| Focused edit with paragraph checks | 33 | 33 | 3 |
| All paragraphs with strict IDs and checks | 44 | 42 | 10 |
| Also accept exact numeric IDs | 50 | 48 | 2 |
| Add one format retry | 50 | 48 | 0 |
| Limit the size of each change | 50 | 50 | 0 |
| Also queue risky tense and word changes | 48 | 48 | 0 |

The last step sacrificed two pilot repairs. On 95 different development chapters it reduced changed paragraphs on natural text from six to one and gave 64 exact restorations versus 63 before that step. Direct editing gave zero. Local recovery was 65 versus 67 direct. Repeating the 60 focused probe calls after an overlapping development code edit yielded identical raw and rendered responses. Some filters were evaluated by replaying recorded outputs. Their costs include the original generation.

## External checks

**Professional post-editing.** On a [120-document derivative](transfer/README.md) of the [WMT collaborative translation collection](https://aclanthology.org/2024.wmt-1.110/), we scored one segment per document. The proofreader kept 49 of 60 professionally retained drafts. Neither editor exactly matched any of the 60 professional revisions. Against professional text, total word-and-punctuation edit distance was 293 for the original, 307 for proofreading and 827 for direct editing. Proofreading moved zero rows closer and 14 farther. This offers no evidence of transfer on that measure. The balanced sample covers reviews, news and manuals. Alternative wordings can be valid.

**Automated preference.** We tested a local Gemma reviewer using [48 pairs](calibration/README.md) drawn from six source groups in the [public DITING sample](https://huggingface.co/datasets/NextGenWhu/DITING). The comparison uses individual human fluency ratings to define the preferred translation. The reviewer selected the higher-rated version in both orders on 1/48 pairs with a plain rubric, 23/48 with explicit contrasts and 19/48 after requesting evidence. On natural development prose the contrast reviewer chose the second position in 105 of 110 presentations of unchanged versus guarded text. We excluded automated preference from selection. There is no human preference result here.

## Next experiment

1. Collect fresh chapters from different novels with naturally occurring errors, independently aligned Chinese and a translator's assessment. Separate repair, damage, voice and willingness to keep reading. Include unchanged options and reverse presentation order.
2. Test an earlier-chapter glossary that also covers lowercase compounds and ranks. Ask for a source check when an edit changes agency, timing, quantity or certainty. Compare optional evidence against no evidence on the same tasks.
3. Keep direct revision and untouched prose as controls. Compare a stronger model at a fixed review budget. Track accepted corrections per hour and consequential errors per chapter. The current data cannot tell us which model or workflow is best.

The [research review](LITERATURE.md) covers Chinese, Japanese and Korean translation resources. The [harness review](HARNESSES.md) links specific Codex mechanisms, translation systems and professional editing practice to testable changes. The measured novel results concern Chinese fiction in English only.
