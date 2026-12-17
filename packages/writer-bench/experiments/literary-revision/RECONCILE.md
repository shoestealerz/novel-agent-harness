# Reconcile two English readings

[P7w](DESIGN.md) tests whether differences between independent readings expose a meaning error in polished English. A bilingual editor sees the numbered working copy, an alternative translation, the earlier English, aligned Chinese, neighboring text, eligible terms and expression locks. The editor receives opaque IDs. It sees no method names, prior explanations, withheld suggestions, reviewer decisions or scores.

The editor checks disagreements against the Chinese, including who acts on whom, the object of a predicate, omitted relationships and the force or certainty of a statement. Either translation can be wrong. Mere differences of style and inconclusive evidence call for leaving the working paragraph alone.

## Run

Supply the exact same cases used for both upstream methods. Use an owner-only directory outside Git. The input proposals come from the [finishing pass](FINISH.md) and an independent direct edit.

```sh
python3.11 -B reconcile.py \
  --cases "$run/cases.jsonl" \
  --finish "$run/finish/proposals.jsonl" \
  --direct "$run/direct/proposals.jsonl" \
  --out "$run/reconcile" --batch 4 --effort high
```

The Python entry point is `process(cases, args, runner=None)`. Both proposal sets must cover the same IDs and match the expected methods, case digests, paragraph layouts, statuses and change counts. Validation precedes inference. The editor makes one pass with one fresh request per batch. The normal [receipt and retry rules](INFERENCE.md) apply. For end-to-end cost, include the direct edit plus the economy, anchored and finish stages once each. A shared alignment step is charged separately.

## Review

The output is a private `proposals.jsonl` with method `reconcile`. The finishing renderer applies changes to the working copy. Missing or duplicate answer IDs fail the trial. An invalid paragraph address, duplicate correction or broken layout invalidates the passage. A missing expression, changed quotation marks or unsupported Chinese cue leaves that working paragraph untouched and records the suggestion under `withheld`. Supported sibling corrections can still be retained. Earlier stages keep their own records.

The `changed` count compares final paragraphs to the original English. The current pass's `evidence` refers to accepted repairs only. A verbatim cue establishes a location in the Chinese. It cannot establish whether the interpretation is correct, and two drafts can share the same error.

Run `python3.11 -B -m unittest test_reconcile` for offline synthetic checks.
