# Check recurring references across paragraphs

[D8l](DESIGN.md) looks for contradictions that a line-by-line edit can miss. It compares a proposed English chapter with the Chinese and, when supplied, the preceding bilingual chapter. A finding marks a place for human review. The audit never changes prose or recommends a replacement.

## Python interface

Use Python 3.11 from the study directory. Online execution sends full bilingual chapters to the [signed-in runner](../literary-revision/INFERENCE.md). Each invocation can incur one scan and up to eight independent verification requests, plus any explicitly authorized retries. Use only authorized texts and a dedicated owner-only directory outside Git.

```python
from argparse import Namespace
import reference_audit

args = Namespace(out=private_path, workers=3, model="gpt-6.3-astra",
                 effort="high", offline=False, retry_failed=0)
rows, counts = reference_audit.run(edition, args)
args.offline = True
assert reference_audit.run(edition, args) == (rows, counts)
```

Supply a `Path` for `out`. The edition has exactly four fields.

- `chinese` and `english` contain the current source and proposed translation.
- `control` is the alternative English version with the same number of paragraphs as the proposal. Its digest contributes to the private binding. Neither reader sees it.
- `previous` is `None` or a dictionary with just `chinese` and `english` for the preceding chapter.

Each version is a nonempty, ordered list of nonblank, single-line paragraph strings. Per chapter, Chinese text can total up to 40,000 characters and each English version up to 80,000. The two languages can divide paragraphs differently.

## How a concern becomes a finding

1. A bilingual reader scans the numbered chapters for concrete changes in identity, image, referent, relationship, speaker or fact. Synonyms, purposeful ambiguity and developments in the story are allowed. The reader can flag incomplete coverage.
2. Each candidate needs a short literal quote in both languages at each end. English quotes must match whole words within the indicated paragraph. Quotes can contain up to 120 English or 60 Chinese characters. The second end must be current. Within one chapter both English and Chinese paragraph numbers must increase. The first valid nomination for each pair of bilingual addresses goes forward. The scan log keeps invalid and duplicate nominations.
3. A fresh reader sees the same chapters and the two anchors. The first reader's explanation and suspected end stay private. The verifier independently assesses the Chinese connection, any English contradiction and which end is responsible. Both sets of numbered locations must be supported by literal quotations again. A valid finding can identify a different end from the first reader's suspicion.

Each returned row has `first`, `second`, `status`, `targets` and a short English `reason`. Each anchor has a boolean `previous`, one-based `en` and `zh` numbers within that chapter, and literal `english` and `chinese` quotes.

| Status | Meaning |
| --- | --- |
| `confirmed` | The verifier found a source link and an English contradiction. Only implicated current English paragraph numbers enter `targets`. |
| `dismissed` | The verifier found no corresponding source link or considered the English consistent. |
| `uncertain` | The reading was inconclusive or internally inconsistent, or only the preceding chapter appeared faulty. |
| `unsupported` | The verifier's response failed a check on identity, evidence or explanation. |

Only confirmed findings have targets. Keep reasons and quotes private and handle them as untrusted text.

## Counts and replay

`candidates` partitions into `invalid`, `duplicates` and `verified`. The four status counts partition the verified pairs. `targets` counts distinct current English paragraphs. `disputed` counts the dismissed pairs. `previous_only` and `inconsistent` describe uncertain pairs. `invalid_evidence` and `malformed` track evidence and structure failures across both steps. `invalid_scan` covers an unusable scan envelope, wrong ID or more than eight nominations. `incomplete_scan` records an unfinished scan. The combined `incomplete` flag also includes invalid nominations and uncertain or unsupported verifications. An empty result cannot establish that the chapter is free of contradictions.

Keep `bindings.json`, `scan.json`, `verifications.jsonl`, `findings.jsonl`, `summary.json` and the active `scan/` and `verify/` [request records](RECORDS.md) together. The raw answers and exclusion reasons remain available separately from the findings. A request that fails the runner's schema check is an execution failure. Retain failed attempts and follow the [retry protocol](PROTOCOL.md) with a limit of zero through four.

Offline replay regenerates requests and totals in temporary storage, checks the original receipts and compares the decisions and outputs without writing to the study folder. It stops on changed inputs or inconsistent records. An injected test runner without standard receipts cannot support this replay. Run `python3.11 -B -m unittest test_reference_audit` for synthetic tests.

A scanner can miss a connection, and distinct issues can share a paragraph pair. Literal quotes locate evidence without proving an interpretation. The two readers can share the same blind spots. Review the underlying paragraphs before drawing a conclusion.
