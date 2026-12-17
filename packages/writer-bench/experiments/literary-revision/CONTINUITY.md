# Continuity review

[P7c design](DESIGN.md) · Offline · Python 3.11+

Run on one method's proposed reading. Supply the exact aligned cases used for the edit. Use a private output directory outside Git.

```sh
umask 077
python3.11 -B continuity.py \
  --cases "$study/development/cases.jsonl" \
  --proposals "$study/development/voice/proposals.jsonl" \
  --out "$study/development/voice/continuity"
```

The command makes no model calls and never edits the text. It writes one private record per case to `continuity.jsonl` and aggregate counts to `summary.json`. Only counts go to the console. Use the chapter and one-based English paragraph number to locate a warning in the [comparison reader](READER.md).

## Reading the flags

| Kind | What to check |
| --- | --- |
| `quote_balance` | A newly unmatched double quotation mark. `paragraph` points to a changed paragraph. `unpaired` locates the unmatched partner, sometimes in neighboring text. `side` is the mark still present. |
| `term_count` | A supplied English term changed frequency across the focus. Check its Chinese cue, old count and new count. A pronoun replaced by a name can be a good clarification. |
| `number_change` | Both versions have the same positive count of standalone digit expressions but their values differ. Check dates, quantities and ranks. |
| `duplicate_boundary` | New repetition across adjacent paragraphs. The prior ending and next opening share at least seven words. Check whether a passage borrowed text from its neighbor or a refrain was deliberate. |
| `layout` | A changed paragraph count, absent text, invalid control character or change to embedded line count or blank line placement. |
| `unavailable` | Invalid or withheld input. A fallback cannot clear review. |
| `proposal_status` | The proposal already carries a review or partial status. |

**Clear** means these checks found no new warning. **Review** means inspect the passage, and **invalid** means the proposal is unavailable or structurally unsuitable. No status establishes fidelity, literary value or readiness for publication.

## Boundaries

The scan uses supplied English neighbors and both proposed readings at an edited boundary. Missing positions, invalid passages and chapter changes interrupt the scan. The Chinese and English paragraph numbers remain independent. Mismatched IDs, stale digests, mixed methods, conflicting context or overlapping English focus ranges stop the inspection.

- Dialogue checks compare unpaired marks before and after editing. Moving an attribution or splitting one quotation into two balanced quotations is allowed. A speaker may repeat an opening mark at the start of the next paragraph or verse line. This can mask a missing closing mark before a new speaker. The scan handles curly and straight double quotes heuristically. It ignores single quotes and likely inch marks. It cannot infer speakers, detect every missing pair or resolve incomplete excerpts.
- Term counts use whole expressions with normalized case, whitespace, apostrophes and hyphens. They require a supplied pair, Chinese evidence in the focus and a matching original English form. Equal counts can conceal swapped referents. A spelling change can be intentional.
- The number check ignores order and thousands separators. It skips written-out numbers, insertions and deletions that change the number count. Repetition compares word sequences across the boundary, up to 60 words or a whole duplicated paragraph. It ignores case and punctuation and skips boundaries already showing substantial repetition.

## Python interface

`inspect_versions(cases, proposals)` accepts two loaded lists and returns records in input case order. Each has `id`, `chapter`, `input` (case digest), `proposal` (proposal digest), `status` (`clear`, `review` or `invalid`) and `flags`. Each flag has `kind`, `paragraph` and supporting evidence. Passage-level flags use the first paragraph. Term counts point to the first affected paragraph. A shared repetition is reported once, on the later paragraph when both changed.

`summarize(records)` returns `passages`, counts for each status and a `flags` mapping from observed kinds to occurrences. Run `python3.11 -B -m unittest test_continuity` for synthetic checks.
