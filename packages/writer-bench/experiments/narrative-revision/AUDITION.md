# Choosing existing paragraphs

[D6i](DESIGN.md) starts with the complete six-stage translation. A second reading from [cadence](CADENCE.md) can supply a whole paragraph in place of the working one. Run from this directory with authorized private inputs and an owner-only output folder outside Git. The command uses the signed-in model runner.

```sh
umask 077
python3.11 -B audition.py --cases "$d/cases.jsonl" --chapters "$chapters" \
  --upstream fourth --draft "$d/fourth/proposals.jsonl" \
  --alternative "$d/cadence/proposals.jsonl" --out "$d/audition"
```

## How a paragraph qualifies

1. Validate both complete proposal sets against the same cases. Passages with identical English need no calls. Include fixed paragraphs once and place the two options for each differing paragraph together in the passage, with neighboring English on either side.
2. Give separate English readers new opaque passage and paragraph IDs. A private random seed determines the order and sides. The number of times each version appears first differs by at most one within a passage and across all changed paragraphs. Reverse every pair in the second session. Keep the working paragraph unless both readings select the alternative.
3. Show a bilingual editor the numbered working passage, surviving substitutions and Chinese and English context. Leave out names of methods, earlier drafts, judgments and explanations. Skip passages with no surviving substitutions. The editor can veto a substitution or accept it with an exact Chinese focus cue. It cannot supply replacement prose.
4. Check every requested ID and paragraph number. Missing, duplicate, foreign or mismatched responses stop the run. Pass accepted substitutions verbatim through [workshop](WORKSHOP.md). Missing or nonlexical cues, altered quotation boundaries and lost protected expressions still withhold a substitution. The output covers every input case in its original order.

## Private records

Keep `draw.json`, the active `forward/`, `reverse/` and `check/` stage directories, `decisions.jsonl` and `proposals.jsonl` together. Reuse the same inputs, settings and output path to replay the draw and [verified receipts](../literary-revision/INFERENCE.md). Never generate a replacement seed for a missing draw. Empty stages have no directory.

Each decision record binds the case, both inputs and the resulting proposal. Its choices give each changed local number, the alternative's first side and both readings. Only tentative substitutions have `accept` and `cue`. Use `applied` to count actual substitutions. The proposal's `changed` field counts differences from the original translation. The private selections are editing decisions and provide no independent evidence of quality.

Run `python3.11 -B -m unittest test_audition` for offline synthetic checks.

## Relationship to Sift

[Sift](SIFT.md) uses the same selection procedure with a different alternative. Audition still requires `cadence` and retains the original `audition-1` draw binding and `audition` proposal label. Use separate output directories for the two experiments. A fixed synthetic transcript from before the shared implementation checks the original requests and every saved file byte for byte, including receipts, choices and proposals.
