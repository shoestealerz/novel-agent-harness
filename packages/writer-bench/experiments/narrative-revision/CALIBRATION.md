# Reconstructing reviewer calibration

[D6e1](DESIGN.md) checks the two fidelity reviews and the primary source audit of the [WMT20 panels](MQM.md). Run from this directory with a private root outside Git.

```sh
python3.11 -B calibration.py --root "$panels"
python3.11 -B -m unittest test_calibration
```

The CLI and `calibration.report(root)` read saved records offline and return aggregate counts. Before publishing, separately regenerate both panels from the pinned [MQM inputs](MQM.md) in a fresh directory. Compare each `cases.jsonl`, `key.jsonl`, `contrast/proposals.jsonl` and `reference/proposals.jsonl` byte for byte against the primary files. Reconstruction alone cannot authenticate the original annotations.

## Inputs and checks

- `positive` and `negative` each contain the four shared input files, `fidelity-contrast-reference` and `audit-contrast`. The matching `positive-reviewer` and `negative-reviewer` directories contain the secondary `fidelity-contrast-reference` results. Keep the source data, ballots, labels, reasons and receipts private.
- Check the original IDs, proposals, label coverage and all three raters' major accuracy marks. Empty marked spans are allowed for omissions. Rebuild both presentations and [verify the raw ballots](RECORDS.md) using GPT-6.3 Astra as primary and GPT-6.2 Astra as secondary. Both used high effort and batches of five.
- Reconcile the [source audit](../literary-revision/FIDELITY.md) with the primary screen and verification receipts. Check the case and proposal digests, screen and verification prompts against their plans, blinded sides, verdicts and totals. The audit treats reference as the original and contrast as the proposed change.

## Reading the counts

`positive` contains 29 contrasts with professional accuracy objections. `positive_unflagged` is the overlapping subset of 16 without fluency or style warnings. The 29 `negative` pairs each have two professionally accepted alternatives.

`primary` and `reviewer` count stable preferences for reference or contrast, ties, disagreements and abstentions. `both_reference` requires a stable reference preference from each reviewer. All passages remain in `n`.

`audit` counts confirmed material or critical introductions by issue and by affected passage, plus unresolved passages. One passage can have both a confirmed issue and an unresolved concern. An issue can differ from the one a human marked. Establishing agreement on the specific error requires a separate comparison.
