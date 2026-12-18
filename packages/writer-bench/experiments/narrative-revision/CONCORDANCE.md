# Match an audit finding to independent annotations

[D6e2](DESIGN.md#check-the-reviewers-against-external-annotations) asks whether the bilingual audit found a specific meaning error marked by WMT professionals. A preference for the reference alone cannot establish that match. Run this check after the [MQM inputs](MQM.md) and [source audit](../literary-revision/FIDELITY.md) are complete. Keep every input, request and response in owner-only directories outside Git.

```sh
umask 077
python3.11 -B concordance.py --panel "$ROOT/positive" --out "$OUT" --workers 3
python3.11 -B -m unittest -v test_concordance
```

The default reviewer is GPT-6.2 Astra high. The command sends authorized passages and annotation spans to signed-in Codex. Use a separate output directory. The positive folder must contain the original cases, key, reference and contrast proposal directories, and the primary `audit-contrast/audit.jsonl` and `audit-contrast/summary.json`. The checker binds the 29 ordered cases and proposals, validates the three annotation groups per document, verifies the summary and recomputes the audit verdicts from the stored screening and verification evidence. Reproduce the original panel separately from the pinned files before publishing results.

## One judgment per rater and finding

Every confirmed material or critical introduction is eligible, including those in passages with another unresolved issue. Preserve panel order and issue order. Each request covers up to four findings with at most one per document. For each finding show only its anonymous ID, the Chinese text, the two English readings by role, the audit category and verbatim screening excerpts, and three arrays of major accuracy annotations. The reviewer sees no audit explanation, verifier response, preference, fluency flag, system identity or earlier concordance decision.

The reviewer considers each rater separately. A match requires the same meaning error. Marking a broader span, using a different label or indicating an omission without a highlighted word can be compatible with a match. Word overlap alone cannot settle the question. A missing or misordered finding or rater stops publication. Each decision needs an explanation and a verbatim Chinese cue containing at least one letter or number. A blank or punctuation-only explanation also fails this check. Unsupported decisions count as uncertain.

## Private outputs and reporting

- `inputs.json` binds the panel, audit, batch size and reviewer settings. Retain the plans, receipts and usage alongside it. Exact replay uses the same inputs and output directory. Follow [the retry protocol](PROTOCOL.md#measurement) for execution failures.
- `checks.jsonl` stores each case ID and zero-based audit issue index with the three raw decisions, explanations, cues, effective decisions and match count. An empty file means no finding qualified. No model calls are needed in that case.
- `summary.json` reports numeric counts for all 29 positive documents and the 16 without fluency or style warnings. Each section counts flagged documents, eligible findings, effective rater decisions and downgrades. The primary `at_least_2.documents` counts each document once if **one finding** matches at least two raters. Never add votes across separate findings. The corresponding issue count and one- and three-rater thresholds show how that choice affects the result.

Keep the original judgments intact. Before reporting, read every flagged case separately against its annotations and record any disagreements without overwriting model counts or tuning editors. This estimates agreement on a deliberately selected news panel. It cannot establish literary editing accuracy.
