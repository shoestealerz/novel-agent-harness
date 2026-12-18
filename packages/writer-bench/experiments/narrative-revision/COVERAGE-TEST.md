# Can the checker find missing paragraphs?

[D5q](DESIGN.md) · [Test design](PROTOCOL.md#checking-omissions-independently) · [Recorded counts](results/coverage.json)

**The detector located all six deliberate removals, including their exact English insertion points.** Five passed a further check for a possible translation. One suggestion was withheld because the quoted neighbors did not establish a safe insertion. No suggestion entered a proof automatically.

## The intact chapters

Two complete chapters contained 114 English paragraphs and 109 Chinese paragraphs. All 22 English windows had supported endpoints. Empty spaces inside such a window can still go unnoticed. Here are the [independent readings](COVERAGE-MAP.md) of the two supplied drafts and the two proofread versions. Each row accounts for every Chinese paragraph.

| Chapter | Version | Present | Partial | Omitted | Uncertain | Note or divider |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 216 | Supplied | 26 | 24 | 1 | 6 | 2 |
| 216 | Proposed | 55 | 0 | 0 | 2 | 2 |
| 217 | Supplied | 30 | 13 | 0 | 5 | 2 |
| 217 | Proposed | 46 | 0 | 0 | 2 | 2 |

In the first supplied chapter, two readers located a missing speech after English paragraph 12. This was a known design example. The [supplement check](SUPPLEMENT.md) proposed an optional translation. Separately, the normal editor folded the content into paragraph 12. Both readers found it there in the proposed copy. Do not add a second translation to that copy. Neither chapter triggered a supplement for its final proposal. Four source paragraphs remained uncertain.

## Controlled removals

From each supplied draft, remove three interior paragraphs with an unambiguous, independently mapped source counterpart. The [selection rule](PROTOCOL.md#checking-omissions-independently) uses paragraph positions and a digest, excludes multi-paragraph quotation boundaries and separates the gaps. Neither reader receives the answer key.

| Chapter | Deleted | Detected | Exact location | Suggestions for deletions | Other omissions |
| --- | ---: | ---: | ---: | ---: | ---: |
| 216 | 3 | 3 | 3 | 2 | 1 |
| 217 | 3 | 3 | 3 | 3 | 0 |

The additional finding in 216 was the original gap. No other new omissions were flagged. The test cannot estimate a false-positive rate on genuinely complete translations, since neither intact draft is a certified reference. A cue can be exact and its interpretation still wrong.

An early run on chapter 216 used quote parity to exclude possible continuations. This was too restrictive. In a continued speech, a new opening quote can mark another paragraph without closing the earlier paragraph. The corrected filter checks renewed openings and closings. The preliminary run also located three of three removals. It overlaps the final experiment and contributes no additional independent examples. The numeric file labels this preliminary group `planted`, and the registered two-chapter result `controlled`.

These are six deliberately clear mappings. Short interjections, clauses inside paragraphs, paraphrases and overlapping scenes may be harder. Model agreement on coverage gives no assurance about characterization or the continuity of a recurring object.
