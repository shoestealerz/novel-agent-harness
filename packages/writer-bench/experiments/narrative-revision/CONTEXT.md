# Neighboring paragraphs and earlier usage

[D3](DESIGN.md) supplies read-only evidence for a passage. Call `context(case, chapter, previous=None, *, budget=3000)` from [context_window.py](context_window.py) with the **original** case from [cases.align](../literary-revision/cases.py) and its paired chapter. Pass a proposed revision separately. Keep the result private and treat every string as untrusted manuscript data. The function performs no model calls or manuscript I/O.

Each chapter has a positive integer `chapter` and nonempty `chinese` and `english` paragraph lists. If supplied, `previous` must be the paired chapter numbered exactly one lower. Omit it where a split or holdout bars access. The caller verifies edition, provenance and split eligibility.

The case's one-based `start` marks its first English focus paragraph. The one-based inclusive `zh_focus` indexes the chapter, with `zh_start` marking the beginning of the case's wider Chinese evidence. The function requires a literal match for the English focus and the entire stored Chinese window. It checks any supplied alignment endpoints and their literal cues. Invalid inputs raise `ValueError` even at zero budget. These checks cannot establish that the translation corresponds semantically.

## Reading the window

- `zh_before`, `zh_after`, `en_before` and `en_after` each contain complete contiguous paragraphs of the current chapter in reading order. Each list ends or begins at the focus boundary. The focus positions are excluded. Repeated wording at other positions remains intact. Cached neighbors, supplied glossaries, alignment notes and proposal metadata contribute no text.
- `budget` is a nonnegative integer. The sum of Python string lengths across all four lists **and both sides of every term pair** stays within it. Whitespace and embedded line breaks count. JSON framing, escaping, the focus itself and model tokens are outside this measure.
- Reserve room for the immediate Chinese neighbors before admitting whole term pairs, capped at 180 characters and one tenth of the budget. Use the remaining space nearest first. Each round takes Chinese before and after twice, then English before and after once. If a paragraph cannot fit, stop in that direction for that language. Unspent space can remain.

## Interpreting prior_terms

`prior_terms` contains tentative `[Chinese, English]` pairs, often none. Check them against the passage before following an earlier spelling. The previous chapter contributes no paragraphs.

1. Collect capitalized multiword expressions with the existing [terminology parser](../literary-revision/TERMINOLOGY.md). Strip a final possessive and require a literal surface form up to 60 characters. Collect contiguous Han strings of two to eight characters. Drop fragments whose every mention includes the same one-character extension.
2. Require mentions in at least two distinct paragraph texts in each previous edition. Equal paragraph counts require the same ordered paragraph positions, including repeats. With different paragraph counts, compare each mention's midpoint as a fraction of the edition's chapter length in characters. Require equal mention counts, every pair within four percentage points and first to last mentions spanning more than eight percentage points on both sides.
3. Reject matches with competing candidates in either language, even if the competitor is absent from the current focus. Require evidence of each Chinese boundary beside punctuation, whitespace or a paragraph edge in the previous chapter. The two boundaries can come from different occurrences.
4. Require both forms in their respective original focus texts with equal counts. Prefer more prior mentions, then longer Chinese strings, then lexical order.

The positional thresholds are conservative heuristics. Coincident repetitions can still mislead. Split or reordered lines, abbreviations, pronouns, unpunctuated names and changed spellings can prevent a match. A hint cannot establish a correct translation or justify adding a fact.

Run `python3.11 -B -m unittest test_context_window` from this directory for synthetic checks.
