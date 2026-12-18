# Replaying source audits offline

[D5g](DESIGN.md) rebuilds a completed audit from its original inputs and private receipts. Run from this directory with owner-only files outside Git. Supply the audit folder itself as `--review`. The commands return only reconstructed numeric summaries.

```sh
python3.11 -B audit_proof.py original --cases "$cases" \
  --proposals "$proposals" --review "$regular_audit"

python3.11 -B audit_proof.py delta --cases "$cases" --chapters "$chapters" \
  --left "$incumbent" --right "$candidate" --review "$change_audit"
```

- `original(cases, proposals, review)` uses the [regular source audit](../literary-revision/FIDELITY.md) with five passages per batch. It checks one proposal set against the original case text. Unchanged passages still go through screening.
- `delta(cases, chapters, left, right, review)` repeats the [change audit](CHANGE-AUDIT.md) with complete Chinese chapters and a batch size of one. Supply the original cases and proposals in the original roles. Exact identities skip screening. An entirely identical pair needs neither model stage.

Both modes use the frozen GPT-6.3 Astra high request settings. A receipt-only callback can read a saved attempt or fail. It has no model execution path. Replay takes place in a temporary owner-only directory, including private snapshots for the path-based change audit. The directory is removed on exit. The supplied inputs and review stay unchanged.

The check verifies [attempt histories](RECORDS.md), invocation digests, schema-conforming answers and up to four recorded retries per job. It accounts for known and unknown usage on prior failures. The original audit code reconstructs the screens, independent decisions and issue counts. Stage coverage, plans, usage, ordered audit records and summaries must match. Change audits also require exact reconstructed bindings, cases and proposals. A missing or altered record stops the check with a generic error.

A match establishes consistency with the supplied evidence. It cannot authenticate the writer of the records or decide whether a reviewer understood the passage. Keep the independent input freeze and raw receipts. Run `python3.11 -B -m unittest test_audit_proof` for synthetic verification.
