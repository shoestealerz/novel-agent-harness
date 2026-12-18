# Audit changes against the incumbent

[D6k](DESIGN.md) measures what changes when a candidate replaces a completed draft. Give `--left` the incumbent proposals and `--right` the candidate proposals. Both files must contain complete readings of the same original cases. Run after editing and keep these findings separate from the blind preference ballots. Never use an audit result to revise a test passage.

The command sends authorized text to signed-in Codex. Keep the source files, proposals and outputs in private folders outside Git. Choose a dedicated output folder.

```sh
umask 077
python3.11 -B change_audit.py --cases "$CASES" --chapters "$CHAPTERS" \
  --left "$CONTROL/fourth/proposals.jsonl" --right "$CANDIDATE/proposals.jsonl" \
  --out "$OUT" --workers 3
python3.11 -B -m unittest -v test_change_audit
```

## What the reviewers see

The command verifies both proposal sets against case IDs, original input digests, status, paragraph structure and change counts. It treats the left text as the original for the [existing two-stage source audit](../literary-revision/FIDELITY.md). It recalculates the right proposal's status and change count relative to that text. A passage that restores the initial English can therefore count as changed.

With `--chapters`, the command verifies the original passage and its evidence against the paired chapter. The complete Chinese chapter supplies the lead-in and aftermath. The Chinese focus interval and the original English neighbors stay fixed. Omitting `--chapters` preserves the case's local Chinese context. The default batch is one with complete chapters and five with local context. The shared model default is GPT-6.3 Astra high.

Exact identities receive an automatic `identical` record and no calls. Every changed passage goes through the original screen. The verifier independently checks supported material or critical introductions and supported repairs in anonymous order. Common errors and minor introductions receive only a screen. Original method labels, prior editor comments and other review results never appear on the cards.

## Records and interpretation

- `bindings.jsonl` maps each original case, left and right proposal and optional chapter digest to the reconstructed case and proposal. The latter are stored in `cases.jsonl` and `proposals.jsonl`. The source files stay unchanged.
- `audit.jsonl` covers the full sample in case order. `summary.json` includes the original audit counts plus `identical`, `changed` and `changed_paragraphs`. The passage denominator includes identities. Among changed passages, `complete` and `unresolved` describe audit coverage. Confirmed issues still count when another concern on the same passage remains unresolved.
- `confirmed_material_introduced` and `confirmed_material_repaired` include critical findings. The corresponding `passages_material_*` counts give distinct affected passages. The severity tables count screen allegations. An automatic identity establishes that the candidate made no change. It says nothing about errors common to the two readings.
- Keep the immutable plans, receipts and usage under `screen/` and `verify/` whenever those stages run. Resume with the same files and options. A missing response stops final publication. Follow the [retry protocol](PROTOCOL.md#measurement) for recorded execution failures.
