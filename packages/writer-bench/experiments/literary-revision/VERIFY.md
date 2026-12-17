# Verify the readings behind a preference table

[P7ap](DESIGN.md#p7am-qualification-exception-for-a-successful-third-step) checks that two completed comparisons used the supplied readings. Two drafts can have the same method name, status totals and case IDs while differing in a single sentence. Use this offline check before interpreting their [joint results](JOINT.md).

```sh
python3.11 -B verify.py --cases "$d/cases.jsonl" \
  --left "$d/direct/proposals.jsonl" --right "$d/line/proposals.jsonl" \
  --prose "$d/prose-direct-line" --fidelity "$d/fidelity-direct-line"
```

The Python equivalent is `verify.verify(cases, left, right, prose, fidelity)`. The first three paths are files and the last two are comparison directories. Preserve left and right order. Each directory needs its own saved `seed.json`, `private-keys.jsonl`, `ballots.jsonl`, `decisions.json` and `summary.json`. Keep these files private. Verification reads them without creating missing seeds, making model calls or modifying results.

## Checks

1. Match proposals to cases by ID and validate input digests, paragraph structure, status and change counts. Check the methods on each side and compare status totals with each saved summary.
2. Recreate the pairs with the original evaluation code. English preference uses no Chinese. Fidelity uses the Chinese focus. Use each saved seed to rebuild both presentation keys and compare every mapping, including identical passages.
3. Run the [joint report](JOINT.md) to rescore the ballots, reconcile decisions and counts, and cross-tabulate stable outcomes. Only the fixed numeric report goes to standard output. A mismatch stops the command with a generic error.

This checks consistency among the supplied files. A matching key binds the passages and Chinese evidence shown in a comparison. It cannot authenticate who made a judgment, validate the reviewer's reasoning or detect coordinated replacement of a whole run. Preserve the independent input freeze and receipts.

Run `python3.11 -B -m unittest test_verify` for synthetic offline checks.
