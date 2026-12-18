# Compare the same proposed changes across readers

Use the private cases and proposal files that actually produced the ballots. The optional second directory contains the reviews of another model on the same pair. The two directories contain matching `prose-LEFT-RIGHT` and `fidelity-LEFT-RIGHT` subdirectories, where the names come from the proposals.

```sh
python3.11 -B comparison.py --cases "$run/cases.jsonl" \
  --left "$run/fourth/proposals.jsonl" --right "$run/folio/proposals.jsonl" \
  --primary "$run"
```

With a second reviewer, add `--secondary "$other"`. This reconstructs hidden assignments and ballots using [the evidence checks](RECORDS.md). Only aggregate fields are printed. The right version is the candidate. A chapter contributes once to the sign of its net wins, even if every vote in it is inconclusive. In the cross-rubric table the rows are prose and columns fidelity. In the cross-reviewer tables the rows are primary and columns secondary. Stable opposite preferences are counted as opposed. The older three-category table groups all nondecisions together. The six-category tables preserve every outcome.

Lengths count whitespace-delimited tokens, including punctuation. Insertions and removals count unmatched tokens in each paragraph using Python's SequenceMatcher without automatic junk filtering. They are descriptive measures of intervention. A move can count as both a removal and an insertion. The absolute word count difference sums the magnitude of each passage's change in length. A method can change many phrases while barely shifting the overall word count. Alignment groups retain the original mapping confidence. Small subgroups should not decide promotion.
