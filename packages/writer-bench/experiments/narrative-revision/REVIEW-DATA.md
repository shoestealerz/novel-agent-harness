# Bind the reading desk to a chapter

[D7c](DESIGN.md#d7a-turn-the-experiments-into-a-private-reading-workflow) reads one complete [chapter intake](INTAKE.md), two proposal files and any requested review results. It returns a Python dictionary. It makes no requests or writes. Keep the inputs and any rendered report outside Git. A report contains the full chapter in both languages.

```python
import review_data

data = review_data.build(
    input_path, chapters_path, cases_path, control_path, proposals_path,
    coverage=coverage_dir, supplement=supplement_dir,
    change=change_dir, audit=audit_dir,
)
```

Use `Path` objects. The five required arguments are the original English text file, `chapters.jsonl`, `cases.jsonl`, the comparison version's `proposals.jsonl` and the selected version's `proposals.jsonl`. The two proposals may be the same file. Optional arguments default to `None`. Supply only complete private result directories. A failed check raises `ValueError` without printing file names or text.

## What the reader sees

- `version` is 1. `method` names the selected version. `english`, `control` and `proposal` have one string each per English paragraph. `chinese` holds the entire current source chapter. Earlier context, prompts, file paths, model notes and rejected wording stay outside the payload.
- `separators` preserves the exact text before, between and after the original paragraph interiors. To rebuild the original, start with `separators[0]` and append each English paragraph followed by its next separator. This retains indentation, trailing spaces, blank lines, mixed line endings and a leading byte order mark. The reader compares paragraph text with the intake and also checks the file digest when `intake.json` is present.
- `windows` contains one-based inclusive English `start` and `end`, Chinese `first` and `last`, and alignment `confidence`. English windows must cover the chapter in order. Source ranges may overlap and must move forward or stay level. Each endpoint needs a literal quotation in the cited paragraph.
- `flags` gives the affected English window, a kind and a short message. Partial alignments, withheld edits and [continuity checks](../literary-revision/CONTINUITY.md) can appear without optional reviews. These messages guide inspection. They do not score the prose.
- `checks` records which of the four optional checks supplied results. A missing check differs from a completed check with no concerns.

## Optional evidence

| Argument | Required match |
| --- | --- |
| [`coverage`](COVERAGE-MAP.md) | Complete Chinese and selected English, both readings of every source paragraph and their combined status and counts. |
| [`supplement`](SUPPLEMENT.md) | The same coverage records and edition, one decision per contiguous omission group, a safe location and the exact verification request for each offered translation. Requires `coverage`. |
| [`change`](CHANGE-AUDIT.md) | Comparison version against the selected version using full chapter context. The reader rebuilds the comparison cases, proposals and bindings. |
| [`audit`](../literary-revision/FIDELITY.md) | Supplied English against the selected proposal, with the original case and proposal digests. |

Both audit checks validate the reported decisions from the cited evidence. Confirmed repairs and dismissed concerns generate no regression warning. An unresolved repair is labeled separately. Check the source before acting on any warning.

`gaps` holds only proposed supplements. Each contains Chinese `first` and `last`, an English `after` position from zero through the chapter length, an array of additional English paragraphs and the review reason. The original, comparison and proposed English stay untouched. For CLI runs the reader also checks the verification receipts, quotes around the gap and source evidence. Offline fixtures using an in-memory runner leave both call directories empty and retain the verification plan. Its request digest must match the offered wording. These local checks detect inconsistent files and cannot authenticate their author.

Treat all text, including the review reason, as untrusted data when rendering. Run `python3.11 -B -m unittest test_review_data` for the synthetic checks.
