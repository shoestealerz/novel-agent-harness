# Frozen comparison with the six-stage editor

18 December 2026 UTC · [D8](DESIGN.md) · [Method and input commitments](freeze.json)

## Primary question

Does **[proofread](PROOFREAD.md)** improve the English over **[fourth](BASELINE.md)** on new chapters of *Mirror Legacy* while protecting the Chinese meaning? This is a revision of an existing English translation. The [development](DEVELOPMENT.md) and [qualification](QUALIFICATION.md) chapters were used in the search. Use neither to estimate confirmation performance. One method advances. There is no substitution, reranking or tuning on confirmation outcomes.

## Inputs

Commit the complete EPUB byte hashes before extracting any confirmation chapters for this study. Use inclusive numbers 111–195, with 111 for predecessor context only. Visit [eligible chapters in order](SAMPLE.md) and select the first 32 with a predecessor, two deterministic English windows and verifiable Chinese alignments. Both endpoints need literal evidence. Keep partial overlaps. Count every exclusion. Empty glossary. Preserve previous chapter information only as implemented in [the context module](context_window.py). Never carry over a test prediction or any reviewer feedback as evidence.

The operational checks found an edition offset elsewhere. Run pairing by number first. If the sample is insufficient, stop before editing, report the counts and record any correspondence amendment in Git before another attempt. Keep matched chapters, sampled English positions, method, target size, scoring and decision rule fixed. Never infer identity solely from a nearby chapter's offset. Never substitute a chapter based on a score. See the [registered contingency](PROTOCOL.md#extension-after-original-operational-preflight).

## Shared editing and scoring

Use Python 3.11 and the signed-in no-tools CLI in the lock, with new sessions for each call. The lock gives SHA-256 for both editions, the five external drafts and upstream release, source programs and prompts relative to this directory. Only the hashes and aggregate evidence are public.

1. Generate direct → line → refine → repeat → third → fourth once with GPT-6.3 Astra high and batches of four. The challenger takes those exact proposals through folio, reprise and proofread at xhigh effort, one passage at a time. The [stage graph](PIPELINE.md) fixes dependencies. Use the 3,000-character surrounding context budget where implemented. Complete Chinese chapters are separate inputs to the passes that require them. The final English copy edit and independent bilingual veto are separate calls.
2. Compare proofread against fourth on the same 64 passages. Keep the independent direct vs fourth comparison as a measure of scale. Run blind English-only prose and local Chinese fidelity votes at high effort on GPT-6.3 Astra for both pairs. Repeat both axes for the primary comparison with GPT-6.2 Astra at high effort. Use fresh secret assignments per pair, axis and reader. Shuffle separately, reverse sides and require agreement in both orders. Use up to five cards per call. Only the source evidence, anonymous readings and rubric are available to the judge. Invalid batch coverage or blank reasons lead to abstention.
3. Repeat primary fidelity with the complete current Chinese chapter on GPT-6.3 Astra high, one card per call, both orders. Compare [transitions](CHAPTER-VOTE.md) with the local decision. Keep each verdict in its own series even when a later reading disagrees.
4. Run the [source audit](../literary-revision/FIDELITY.md) separately for fourth and proofread against the supplied English with batches of five. Also [audit changes](CHANGE-AUDIT.md) from fourth to proofread with full Chinese context, one card per call. Use GPT-6.3 Astra high. Screening knows revision roles. Independent verification sees anonymous readings. Keep unresolved screens, repairs, earlier problems and introductions separate. For confirmed material introductions count issues as defined by the frozen audit, including critical issues. Flag a confirmed introduction as critical if either its screen or verifier rated it critical.
5. Preserve all attempts. After inspecting a recorded execution failure allow up to four identical retries. Never repeat a completed outcome for quality. Verify exact replay before reporting. Count identical cases, disputed judgments, withdrawals and incomplete work. Do not shrink the sample to fit a successful run.

## Decision

Count wins and losses from the challenger's perspective. Net preference is 100 × (stable wins − stable losses) / 64. Every other outcome contributes zero to the numerator. Report explicit ties, identical outputs, order disagreements and abstentions, chapter signs, changes in length, agreement between readers, English wins paired with fidelity losses and known usage, including failed attempts with missing usage. For descriptive 95% intervals resample 32 whole chapters with replacement 10,000 times with seed zero. State when the interval includes zero. Shared readers, neighboring chapters and batched requests limit independence.

Promotion to the recommended **review workflow** requires all of the following.

- Complete, replayed proposals and comparisons.
- Primary English net at least +5 percentage points, primary local fidelity net at least zero.
- Second reader English net strictly positive and local fidelity net at least zero.
- Primary whole-chapter fidelity net at least zero.
- Zero confirmed material or critical introductions in the direct change audit. No increase over fourth in confirmed material introductions relative to the supplied translation. No confirmed critical introduction by the challenger.

A miss preserves the six-stage workflow as the recommendation. Passing does not certify a safe automatic replacement or human preference. Examine adverse cases and unresolved risks even if the point estimates pass. Keep costs explicit and preserve reader control.

## Separate evidence

Run the same editors on the five [DiscoX drafts](DISCOURSE.md) generated before qualification. Grade all three versions separately, only after editing, against the [published requirements](CRITERIA.md). Report per-document and genre counts and transitions. No official benchmark score. Two full operating chapters test layout, gaps and continuity. Additional diagnostic readings are registered separately. These checks cannot overturn or rescue the primary result. Keep all private texts, explanations, identifiers and anonymous assignments outside Git.
