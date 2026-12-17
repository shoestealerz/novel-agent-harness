# Which benchmarks support the literary results?

**The main fiction results come from our own test on real bilingual passages.** Two public resources provide narrower checks. DITING tests whether the English reviewer follows published human fluency ratings. The WMT Collaborative Translation Collection lets us compare editing decisions with professional revisions in other genres. Neither provides a public leaderboard score for this editor or a human verdict on its literary quality.

## What we measured

| Evidence | How we used it | What the result can support |
| --- | --- | --- |
| [Private *Mirror Legacy* passages](DESIGN.md#problem-and-goals) | Compare unchanged English, a same-model direct edit and competing revisions. Separate model reviewers assess English prose and fidelity to Chinese. Each pair appears in both orders. | A stable preference on the sampled passages. The [earlier-edition check](TRANSFER.md) still uses the same novel. |
| [Local meaning controls](../translation-improvement/grounding/README.md) | Change one fact per passage. The bilingual reviewer preferred the intended reading in both orders on [36 of 36 contrasts](DEVELOPMENT.md#first-development-comparison). | Ability to distinguish these planted errors. Finding subtle errors in natural prose is a different task. |
| [DITING public sample](../translation-improvement/calibration/README.md) | Reuse 48 sentence pairs with distinct human fluency ratings to test the English reviewer. | Agreement with a narrow human signal on existing translations. |
| [WMT professional edits](../translation-improvement/transfer/README.md) | Reuse 120 documents from a prior study to compare actual proposals with one professional post-edit per segment. | Preservation and textual agreement in reviews, news and manuals. This diagnostic stays outside fiction method selection. |

For the novel, the [blind scorer](BLIND.md) counts each passage once. Ties, identicals, abstentions and order disagreements contribute zero to net preference and stay in the denominator. Resampling whole chapters addresses repeated passages within a chapter. It cannot remove shared model preferences, prior exposure or selection effects from trying many editors. The [joint table](JOINT.md) shows where an English win coincides with a source loss. A separate [source audit](FIDELITY.md) checks suspected errors.

## DITING checks the reviewer

The [published DITING study](https://aclanthology.org/2026.emnlp-main.1959/) covers Chinese web fiction. The [release inspection](../translation-improvement/LITERATURE.md#closest-matches-for-chinese-web-fiction) found 129 records in the pinned public export, grouped around just six distinct reference sentences. The paper withholds the original novel text. The [preparation record](../translation-improvement/calibration/README.md#how-the-comparisons-were-constructed) pins the revision and checksums and explains how separate ratings were turned into a local preference test.

The [current English reviewer](DEVELOPMENT.md#first-development-comparison) preferred the higher-rated translation in both orders on **32/48 pairs (66.7%)**, chose the lower-rated translation in both orders on **8/48**, and reversed its choice on **8/48**. The denominator is 48 pairs across 96 presentations. Human annotators rated individual outputs. We inferred the preferred direction from those ratings.

The pairs reuse 79 outputs, with 17 appearing twice. Every comparison puts a unanimous zero against a unanimous one or two. This leaves little evidence about choosing between two already fluent alternatives. The sample is too small and dependent to estimate chapter-level reliability. The [earlier study](../translation-improvement/RESULTS.md#external-checks) tested a different reviewer on these same pairs. Neither run reproduces the full DITING evaluation.

## WMT checks the editor on a reused sample

The [Collaborative Translation Collection](https://aclanthology.org/2024.wmt-1.110/) includes Chinese sources, English drafts and professional post-edits. Our [frozen selection](../translation-improvement/transfer/README.md#selection-frozen-before-model-generation) draws one segment per document from the top WMT system's drafts. A professional kept 60 drafts and changed 60. Each group contains 40 user reviews, 16 news segments and four manual segments. This deliberate balance cannot estimate how often a professional would edit a typical draft.

The [previous study already used all 120 examples](../translation-improvement/RESULTS.md#external-checks). Its proofreader preserved 49 of the 60 retained drafts. Neither that proofreader nor its direct control matched any of the 60 professional changes exactly. Those results belong to the earlier editors.

The [registered comparison for this study](DESIGN.md#external-validity-check-separate-from-novel-selection) reuses them for unchanged, direct, line and refine. Editors receive a single English segment and its Chinese source. Professional versions and annotations stay hidden. Scoring uses the [original analyzer](../translation-improvement/transfer/wmt.py) without a model vote.

Read the two groups separately. For retained drafts, check how often the editor left them intact. For changed drafts, check exact agreement and how often the proposal moved closer to, farther from or stayed equally distant from the professional text. Distance counts case-sensitive word and punctuation edits. A good idiomatic alternative can move farther away. An unchanged draft can still contain an error. The released error annotations describe the published drafts and cannot grade newly generated prose.

## Stronger literary checks still to run

These access notes come from the [existing research review](../translation-improvement/LITERATURE.md#where-existing-benchmarks-help). We have no editor scores on either resource.

- **[GuoFeng v1](https://www2.statmt.org/wmt24/literary-translation-task.html)** offers professional Chinese-to-English fiction translations. Its WMT literary task distinguishes unseen chapters of familiar novels from entirely different books. The task specifies registration and noncommercial research use. Its translation task would need a fixed starting draft and a separate editing protocol for this comparison.
- **[BWB](https://aclanthology.org/2023.acl-long.435/)** has 80 annotated test chapters, with books separated across splits. Its discourse annotations could test speaker attribution, pronoun reference and entity continuity across paragraphs. The [corpus terms](https://github.com/EleanorJiang/BlonDe/blob/main/TERMS_OF_USE) specify educational and research use. The [BlonDe code](https://github.com/EleanorJiang/BlonDe) has a separate MIT license.

A stronger next test would reserve previously unseen books, hide professional translations from the editor and ask independent bilingual readers to compare the same drafts before and after revision. Report prose preference and source errors separately. That would give us human judgments of literary quality and a direct test of transfer across books.
