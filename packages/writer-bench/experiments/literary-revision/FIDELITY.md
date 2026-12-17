# Source accuracy audit

[Design P6a](DESIGN.md#parallel-evaluation-and-review-modules-after-p5) · [Prepare cases and proposals](DEVELOPMENT.md#reproduction)

Run once per method in a fresh private directory outside Git. The English preference ballots are independent of these checks.

```sh
umask 077
python3.11 -B fidelity.py --cases "$study/development/cases.jsonl" \
  --proposals "$study/development/direct/proposals.jsonl" \
  --out "$study/development/direct-audit" --batch 5 --workers 3
```

The shared `--model` and `--effort` options apply to both stages. Run `python3.11 -B -m unittest test_fidelity` for synthetic checks without model calls. Python callers may use `process(cases, proposals, args, runner=None)` to obtain `(rows, summary)`. The CLI saves both.

## Review method

1. Match case IDs exactly, check each proposal's case digest, English paragraph structure and edit status. Keep explicit invalid and withheld fallbacks as separate rows. Screen all other cases including unchanged versions. Neither alignment notes nor method identities enter the prompts.
2. Compare the original and revision against the same Chinese focus, neighboring context and local terminology used for editing. Screen at most one passage per chapter in each call. Allow literary variation and plausible readings. Separate factual errors introduced by editing, errors present in both versions and errors repaired. Require a literal quotation from the Chinese focus and the English version in error. For an omission use nearby surviving English.
3. Recheck supported material and critical introductions and every supported repair. Use a fresh session with new opaque IDs and deterministically varied A/B assignment. Provide the disputed Chinese cue and category. Withhold the screen's conclusion, severity, explanation, English quotation and side assignment. Different passages can share a call, with the same batch cap as screening. Multiple checks of one passage always use separate calls.
4. Confirm only when the verifier identifies the same faulty side, explains the judgment, quotes a Chinese focus span containing the disputed cue and quotes the faulty English. Material and critical findings must have at least material severity in both reviews. Record both raw assessments privately. Minor introductions and pre-existing issues receive only a screen.

## Read the outputs

- `audit.jsonl` has one row per original ID in case order. Inspect `issues`, their `verdict`, the original screen notes and any `verification` alongside the private case and proposal. The `revision_side` field decodes A/B. Keep all these records private.
- `summary.json` partitions passages into `complete`, `invalid`, `withheld` and `unresolved`. A complete audit can include confirmed errors. An uncertain screen or any unsupported, inconsistent, disputed, downgraded, uncertain or dismissed finding keeps the passage unresolved. Check these passages before drawing conclusions. Confirmed findings still count if another issue on the same passage remains unresolved.
- The `introduced`, `repaired` and `pre_existing` groups count screen allegations by severity, including unconfirmed ones. `confirmed_material_introduced` and `confirmed_material_repaired` count issues of at least material severity in both stages. The corresponding `passages_material_*` counts give distinct affected passages. Keep repairs and damage separate.
- Each active stage has its own `screen/` or `verify/` directory with the request plan, individual receipts and usage on successful completion. No verification directory is needed if no check qualifies. Inference failures or incomplete, duplicate or foreign response IDs abort publication. Preserve the failing run for diagnosis. Only exact validated receipts can be reused.

The verifier sees the selected concern, which can prime it, and shares the screening model's biases. A literal cue checks the location of evidence. Its meaning and completeness still require judgment. Neither reviewer can establish safety for issues the screen missed.
