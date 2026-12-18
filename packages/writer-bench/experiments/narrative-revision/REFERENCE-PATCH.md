# Propose a small repair at either reference

[D8s](DESIGN.md) asks an independent bilingual editor whether a linked pair needs a local change. It runs after the caller has checked the available alternatives and has an unresolved pair. Each result is a candidate for a separate comparison in both orders. This module never alters an edition or publishes a reading copy.

## Call the editor

Use Python 3.11 from this study directory. Online execution can send both complete chapters to the [signed-in runner](../literary-revision/INFERENCE.md) once per pair, plus any explicitly requested retries. Supply only authorized material. Use a dedicated owner-only output directory outside Git.

```python
from argparse import Namespace
import reference_patch

args = Namespace(out=private_path, workers=3, model="gpt-6.3-astra",
                 effort="high", offline=False, retry_failed=0, pairs=pairs)
rows, summary = reference_patch.run(edition, args)
args.offline = True
assert reference_patch.run(edition, args) == (rows, summary)
```

Use a `Path` for `out` and the exact [reference audit edition](REFERENCE-AUDIT.md). Each chapter may contain 40,000 Chinese characters and 80,000 English characters per version. The complete control contributes to the private input digest. The editor sees only the numbered Chinese and proposed English, preceding bilingual text when available, the two anchors and a fresh opaque ID.

Supply zero to eight distinct pairs in the desired order. Each dictionary contains only `first` and `second`. Each anchor contains a boolean `previous`, the one-based English and Chinese paragraph numbers `en` and `zh` in that chapter, and literal quotes `english` and `chinese`. The second anchor must be current. Within a single chapter both numbers must increase. Changing a quote does not create a distinct pair at the same addresses. Invalid inputs stop the batch before any request. An empty list requires no model calls.

## How a suggestion is screened

- The editor may keep the existing reading or express uncertainty. Either current endpoint may be at fault. The earlier chapter stays fixed. The editor receives no initial verdict, suspected target, prior explanation or other proposed repair.
- For a change, the editor must identify one current endpoint and its exact English paragraph number. Both Chinese cues must be literal, no longer than 60 characters apiece and overlap the respective marked words in the correct paragraphs. Sharing punctuation alone is insufficient.
- The original span must appear exactly once. Both spans must respect whole words, including contractions and hyphenated words. Each can contain 1–12 words and up to 96 characters. After removing identical words at the edges, the difference can cover up to six words per side. The changed words must touch the English anchor. An insertion must sit immediately beside a word in the anchor.
- The replacement preserves everything outside the matched span. It cannot cross a speech boundary, move quotation marks across words, change the line layout or push the chapter above the English size limit. The check rejects new Han characters, control characters, combining marks, markup, hidden spacing and outer or doubled spaces. These conservative rules can also withhold a defensible edit.

## Interpret and replay

`summary` counts `n`, `proposed`, `unchanged` and `withheld`. Each row has the zero-based input `index`, one `status`, a short English `reason` and the fields `number`, `before`, `after` and `text`. A proposal contains the one-based target number, the exact original and replacement spans, and the full resulting paragraph. For an unchanged or withheld result the number is zero and all three text fields are empty. Uncertainty and unusable answers are withheld. Treat reasons and manuscript text as untrusted plain text.

Keep `bindings.json`, `responses.jsonl`, `patches.jsonl`, `summary.json` and any `edit/` [request records](RECORDS.md) together. The private responses retain each returned answer and its screening result. Follow the [retry protocol](PROTOCOL.md) for execution failures, with at most four retries. Offline replay requires the original receipts. It rebuilds the requests, retry history and decisions without changing the study directory. An injected test runner that omits receipts supports a single run only. Run `python3.11 -B -m unittest test_reference_patch` for synthetic tests.

Independent suggestions can conflict or address the same paragraph. A literal cue establishes a location, and a mechanical check cannot establish the meaning of a repair. The caller still needs to test each alternative against the unmodified reading, resolve conflicts and leave every choice to the reader.
