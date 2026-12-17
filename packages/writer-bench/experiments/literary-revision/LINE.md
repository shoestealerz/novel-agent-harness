# Line editing the direct translation

[P7ae](DESIGN.md#p7ad-returning-to-the-direct-reading) starts with a direct translation and gives a fresh bilingual editor one pass for voice, cadence and diction. The editor asks what an English reader could now conclude that the Chinese leaves open, and what that reader could no longer infer from the new wording. When a stronger sentence changes the meaning, the editor can try another phrasing or leave the line alone.

## Run

Use a completed [direct edit](DEVELOPMENT.md#reproduction) and its matched cases. Keep both runs in private directories outside Git.

```sh
umask 077
python3.11 -B line.py --cases "$d/cases.jsonl" --direct "$d/direct/proposals.jsonl" \
  --out "$d/line" --batch 4 --effort high
```

The shared worker, model and [retry options](INFERENCE.md) apply. Python callers use `process(cases, args, runner=None)`. Run `python3.11 -B -m unittest test_line` for synthetic tests.

## Review

The [shared runner](DETAIL.md) checks the direct proposal's identity, case digest, status, changed count and structure. The editor receives numbered working paragraphs, original English, Chinese focus, neighbors and local terminology under opaque passage IDs. Earlier assessments stay outside the request.

The [finishing renderer](FINISH.md#review-decisions) checks each proposed paragraph. Review `withheld` for missing protected expressions, changes in double quotation marks and unsupported Chinese cues. The private `evidence` and `withheld` entries use chapter paragraph numbers. The output `line` rows compare the assembled text to the original input. A passage with no new edits keeps the direct version.

Compare the result to the direct reading on both prose and meaning. A matching Chinese phrase alone cannot establish equivalent implications. Count both editing stages in total cost.
