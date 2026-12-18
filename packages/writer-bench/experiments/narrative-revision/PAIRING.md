# First confirmation attempt

[D8a](DESIGN.md) · [Frozen protocol](PREREGISTRATION.md#inputs)

Same-number pairing exhausted the range. **Zero of 84 candidate chapters qualified.** This is a correspondence failure before editorial generation.

- The inventory included preceding chapter 111 and all chapters 112–195. It yielded 79 pairs. English markup failed structural checks at 130, 140, 172, 181 and 188. The Chinese chapter at 169 was unavailable.
- Those six missing pairs excluded six further candidates for missing preceding context. The remaining 72 candidates had both deterministic English windows.
- The aligner returned uncertain for **both** windows of every one of the 72 candidates. A literal fragment alone cannot establish a correspondence. The sampler published the exclusion record and stopped without publishing any test cases.
- All 72 calls completed, with 917,735 input tokens and 13,374 output tokens. Retain those costs. No chapter was scored and no English passage was replaced.

No later attempt can count as a successful same-number draw. A revised correspondence method will have to be registered separately before use.

## Correspondence recovery

D8a1, committed before running the locator. Use the same two archive commitments and the [existing match procedure](LOCATE.md) with search radius 18, three English chapters per batch, GPT-6.3 Astra high and an independent request per batch. Require matching events at the start and end in both languages, supported by literal evidence with unique Chinese placement. No alternate attempt for a rejected answer. Search English and Chinese 111–195 separately, including 111 for context. No new English windows for any of these chapters. Do not use a same-number match already rejected by the first alignment.

1. Require one-to-one strictly increasing matches, distinct from the rejected same-number pairs. Limit published pairs to uninterrupted runs of three or more successive chapter numbers in both languages. When two retained runs abut in English but have a gap in Chinese, discard the first pair of the later run before applying the length requirement. Each retained run starts with a context-only chapter. Never present the end of one run as the predecessor of the next.
2. Reapply [the original sampler](SAMPLE.md) in order. Keep the existing English chapter numbers, so the original digest selects exactly the same passages. Preserve every accepted chapter and original exclusion record. Every candidate must have a verified contiguous predecessor. Require both windows to align to their new source with literal endpoints. Stop at 32 accepted chapters. Report what was searched separately from what was aligned.
3. If and only if fewer than 32 qualify, retain all accepted chapters and use the same procedure for English and Chinese 259–378, with 259 context only. These ranges avoid the operational correspondence searches. Keep original numbers, never bridge the intervening gap and take only the shortfall in increasing order. Reconstruct accepted observations from their existing alignment receipts without repeating a completed request. If the combined sample still falls short, stop and document that outcome.
4. Record the resulting chapter mapping, exclusions and alignment quality and commit input digests before any confirmation editing. Never change a sample because of a translation or review. The [frozen comparison](PREREGISTRATION.md) and all thresholds still apply. No new method can enter the contest. Account for the unsuccessful same-number alignment, the locator and the new alignments separately.

The recovered chapters can favor cleanly corresponding English and Chinese editions. This evidence cannot measure accuracy on unpaired text.

### Structural preflight

Before the first location call, the independent extractor yielded 80 English and 84 Chinese chapter bodies. The locator rejected the English file because paragraph one of chapter 146 still began with a numbered heading. The sampler excludes invalid headings. Retain the original files, emit a separate search inventory with that row represented as a heading failure, and change no other row. Apply the same check to both languages on any continuation range. Specifically, for an otherwise successful row with any paragraph matching the locator's HEADING expression, use only the original chapter number and status heading. Do not strip a line or change a window to keep a chapter. Verify the entire inventory before the first inference request.

## Recovered draw

[D8a3 commitments](pairing.json) · [Offline verification](PAIR-RUNS.md)

The search considered 85 English numbers including the initial context. There were 62 unique exact matches, eight partial matches, nine without a match and six structural exclusions. The translation numbering differed from the Chinese by 7, 8, 11 or 12 chapters, depending on location. Six exact matches lacked a sufficient run. [Pair reconstruction](pair_runs.py) retained 56 pairs in six uninterrupted runs. Six were preceding context only, leaving 50 potential candidates.

In the first 45 numbers visited, nine were absent from these runs and four were context only. **All 32 remaining candidates aligned in both windows.** Of the 64 passages, 39 were clear and 25 had partial boundaries. The selected English numbers were 119–129, 132–139, 142–145 and 148–156. Each was individually verified against the Chinese chapter seven numbers earlier. The deterministic selections for all 64 English passages matched the positions and text used in the unsuccessful first attempt. Only the Chinese correspondence changed. No use of the optional continuation.

The locator used 27 calls and the recovered alignments used 32. With the initial 72 attempts, the total was 131 calls before editing. The sampler and search replayed from their receipts. The new pairing file pins both sets of records, the correspondence implementation and the final cases separately from the original [editor and review commitments](freeze.json).
