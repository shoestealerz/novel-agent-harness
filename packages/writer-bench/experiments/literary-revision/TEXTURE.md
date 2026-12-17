# Recover the writer’s imagery and voice

[P7x](DESIGN.md#p7v-source-distinctions-and-human-inspection) tests whether a fresh translator can recover something particular that fluent English has smoothed away. The prompt asks where an image has become an abstraction, an exchange has lost its echo or a change of register has disappeared. It also asks whether an idiom still evokes a physical image in context. A passage that already carries the effect can stand.

## Run

Use the same cases and completed [finishing pass](FINISH.md) in private directories outside Git.

```sh
umask 077
python3.11 -B texture.py --cases "$d/cases.jsonl" \
  --finish "$d/finish/proposals.jsonl" --out "$d/texture" --batch 4 --workers 3
```

The shared model, effort and [retry options](INFERENCE.md) apply. The Python entry point is `process(cases, args, runner=None)`. Run `python3.11 -B -m unittest test_texture` for synthetic tests.

## Inspect the changes

One fresh call per batch receives numbered working paragraphs, original English, Chinese focus, neighbors, terminology, protected expressions and opaque IDs. The input validator is shared with [proof](PROOF.md). No proofing run, alternative proposal, earlier rationale or reviewer output is required. Include economy, anchored and finishing costs alongside this pass.

The [finishing renderer](FINISH.md#review-decisions) checks the paragraph map, verbatim Chinese cues, protected expressions and double quotation marks. Unsupported changes remain private in `withheld`. The `texture` rows in `proposals.jsonl` measure total changes from the original, while `evidence` and `withheld` describe this pass alone. Compare with the working English and Chinese before accepting a suggestion. Even a literal cue can support an overdrawn interpretation.
