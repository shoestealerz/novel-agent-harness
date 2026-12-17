# Check what a reader would infer

[P7s](DESIGN.md#p7r-follow-up-to-a-successful-final-edit) tests whether a fresh bilingual reader can catch consequential shifts in meaning after the [finishing pass](FINISH.md) while keeping the prose intact. The reader checks what each language establishes, what the characters only suspect and what the author leaves open. A repair needs a specific discrepancy. An empty list of corrections leaves the finished passage intact.

## Run

Use the same cases as the completed finishing pass and a new private directory outside Git.

```sh
umask 077
python3.11 -B proof.py --cases "$d/cases.jsonl" \
  --finish "$d/finish/proposals.jsonl" --out "$d/proof" --batch 4 --workers 3
```

The shared model, effort and [retry options](INFERENCE.md) apply. Python callers can use `process(cases, args, runner=None)`. Run `python3.11 -B -m unittest test_proof` for synthetic tests.

## Scope and safeguards

The loader requires complete `finish` proposals with the correct case digests, structure and change counts. Each batch gets a fresh call with opaque IDs, numbered working paragraphs, original English, Chinese focus, nearby context and protected expressions. Earlier notes, rejected suggestions and reviewer judgments stay outside the request.

The [finishing renderer](FINISH.md#review-decisions) checks proposed paragraphs. A lost expression, changed sequence of double quotation marks or cue missing from the Chinese focus leaves the working paragraph intact and the suggestion in `withheld`. Valid repairs elsewhere survive. Invalid addresses, duplicate corrections or broken line layouts invalidate the passage. The renderer then returns the original English and marks the result invalid.

Read the private `proposals.jsonl` against the finished text. The `proof` status and changed count refer to the original input. Evidence and withheld suggestions cover this pass alone. A literal cue identifies a passage but cannot establish whether the proposed reading is correct. Check uncertainties manually, especially implied subjects and titles. For total cost include the economy, anchored and finishing stages alongside this pass.
