# Check a paragraph against the existing alternative

[D8n](DESIGN.md#continuity-across-separate-editing-windows) asks whether one paragraph from the six-stage reading can repair a broken connection elsewhere in the chapter. The check follows the continuity review. It changes no text, makes no new translation and contributes no promotion score.

## Call the reader

Use [reference_choice.py](reference_choice.py) as a Python 3.11 module from this directory. Supply a dedicated owner-only directory outside Git. An online run sends both full chapters, when available, to the signed-in model. Use only authorized text.

```python
from argparse import Namespace
import reference_choice

args = Namespace(out=private_directory, targets=confirmed_numbers, workers=2,
                 model="gpt-6.3-astra", effort="high", retry_failed=0, offline=False)
rows, summary = reference_choice.run(edition, args)
args.offline = True
assert reference_choice.run(edition, args) == (rows, summary)
```

The edition has exactly four fields. `chinese` and `english` contain the current source and proposed reading. `control` contains the complete alternative English with the same paragraph count. `previous` is either `None` or an object containing just the preceding `chinese` and `english` lists. Use nonempty lists of trimmed, nonblank single-line paragraphs. Each chapter allows up to 40,000 Chinese characters and 80,000 English characters per reading, including after the single substitution. The languages can have different paragraph counts.

Pass the sorted, unique, one-based current English paragraph numbers from confirmed findings in `args.targets`. The caller is responsible for their provenance. An empty list produces no calls. Identical wordings are recorded automatically.

## What each reader sees

For each changed target, make two independent requests. Both contain the complete Chinese, any preceding bilingual chapter and the current English with one empty slot. Only that slot has two alternatives. The first request assigns A and B randomly. The second reverses them under a fresh opaque ID. Neither receives method names, other control paragraphs, earlier conclusions, detector evidence or scores.

A preference requires a material continuity repair that preserves source meaning and English quality. Both responses must cite the following evidence.

- The target needs a literal Chinese cue and a whole-word English quotation distinctive to the preferred wording. A phrase shared by both versions cannot distinguish them.
- A separate English paragraph needs its own English and Chinese quotations. A later mention can clarify an earlier one. The linked paragraph can also be in the preceding chapter. If one Chinese paragraph spans both English references, its quotations must have two nonoverlapping occurrences.
- Each excerpt must be contiguous in its cited paragraph, include a letter or digit and contain at most 160 characters.

## Interpret the results

Each row contains `number`, `outcome` and a short `reason`. When both decisive readings cite the same linked paragraph numbers, the reason includes those locations.

| Outcome | Interpretation |
| --- | --- |
| `control` | Both supported readings prefer the single substitution. Offer it for inspection only. |
| `proposal` | Both supported readings prefer the current wording. |
| `tie` | Neither order identifies a safe improvement. The wordings could be equivalent, both flawed, or a repair could cause other damage. |
| `disagreement` | Supported choices differ across orders, including a preference in only one order. |
| `abstain` | At least one reading is uncertain or lacks valid support. |
| `identical` | No wording differs at this target. |

The six outcome counts sum to `n`, the number of targets. `compared` counts changed targets. `requests` is twice that count before retries. `unsupported` and `uncertain` count individual readings, so either can exceed the number of abstaining targets.

## Records and limitations

Keep `bindings.json`, the `compare/` request plan, receipts and usage when applicable, `readings.jsonl`, `choices.jsonl`, `summary.json` and `seal.json` private and together. The seal covers the file contents. Reuse the same inputs, options and folder for a read-only replay with `offline=True`. On a recorded execution failure, preserve the failed attempt and allow at most four identical retries. Invalid response structure stops publication. The optional `runner` argument supports synthetic tests with separate local records.

Literal matches establish where a reviewer looked. They cannot prove that a reference is correct or that both readers found the same issue as the detector. Two valid readings can cite different linked passages. The distinctive quotation rule can miss a useful deletion when all remaining words occur in both versions. Check the full scene before accepting any suggestion. Local digests detect inconsistent files and cannot authenticate the writer.

Run `python3.11 -B -m unittest test_reference_choice` to exercise the [synthetic checks](test_reference_choice.py).
