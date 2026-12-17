# Joint prose and fidelity preferences

[P7ac](DESIGN.md) counts how often the **same passage** wins on both measures or trades English preference for a stable loss on source fidelity. It runs offline on two completed [paired reviews](BLIND.md).

```sh
python3.11 -B joint.py --prose "$prose_dir" --fidelity "$fidelity_dir" --denominator 12
```

Use the same left and right methods in the same order on the same passages. The optional `--denominator` asserts the expected passage count. A mismatch stops the report. The Python equivalent is `joint.report(prose, fidelity, denominator=None)` with both arguments pointing to comparison directories.

## Read the table

Every cell gives a count from the **right-hand method's perspective**. Rows are prose outcomes and columns are fidelity outcomes. All nine cells are present, including zero counts.

| Outcome | Meaning on that axis |
| --- | --- |
| `win` | Both presentation orders favored the right method. |
| `loss` | Both orders favored the left method. |
| `other` | Identical text, a stable tie, disagreement or any abstention. |

`both_wins` repeats `table.win.win`. `prose_wins_fidelity_losses` repeats `table.win.loss`. The latter requires stable opposition from the source reviewer. A source tie, reversal or missing judgment contributes to `table.win.other`. The nine cells sum to `n`. The two marginal breakdowns retain counts for each nondecisive category, including one-sided and two-sided abstentions. The cross-tabulation cannot establish that a candidate is free of material errors.

## Validation and privacy

For each rubric, the command independently rescores both orientations from `private-keys.jsonl` and `ballots.jsonl`, then checks the saved case outcomes in `decisions.json` and counts in `summary.json`. It rejects incomplete coverage, mismatched method direction or status totals, and inconsistent chapter assignments or automatic ties. It joins by original case ID and verifies the chapter for each case. Public card IDs and keyed digests may differ between rubrics because the evidence and private seeds can differ.

The caller must select comparisons of the same underlying drafts. The saved method names, case coverage and aggregate statuses alone cannot prove byte-identical inputs across separate review runs. Verify those inputs when preparing the reviews. Keep each review directory private. Only fixed field names and numeric counts appear in the report.

Run `python3.11 -B -m unittest test_joint` for synthetic checks.
