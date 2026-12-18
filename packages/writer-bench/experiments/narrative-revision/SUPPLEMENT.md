# Review optional translations for complete omissions

[D5p](DESIGN.md#d5n-find-missing-material-inside-a-well-aligned-passage) uses the private `edition.json` and `coverage.jsonl` from one D5o chapter check. Choose the original or proposed edition that the reviewer will read. The [coverage study](PROTOCOL.md#checking-omissions-independently) evaluates these separately. Each request sends the full current chapter in both languages to signed-in Codex. Use authorized texts and separate owner-only directories outside Git.

```sh
umask 077
python3.11 -B supplement.py --coverage "$coverage" --out "$suggestions" --workers 3
python3.11 -B -m unittest test_supplement
```

## When a suggestion appears

1. Check paragraph layout, source order, the edition digest, both readings and their literal evidence for **every** Chinese paragraph. Recompute the combined status and location. A broken input stops the run before any generation.
2. Group consecutive whole omissions with the same English insertion point. The number `after` counts English paragraphs before the gap. Zero means the opening and the chapter length means the end. Withhold locations that cross attested English ranges or compete with other groups.
3. Ask a translator for the missing range in the local voice, preserving names, register and paragraph breaks. The translator can decline. Require one numbered line of English per Chinese paragraph, in order.
4. Ask a separate reader to search the entire existing English for the missing meaning, including compressed and reordered material. The reader sees the candidate text and source range. The suggested location and earlier judgments stay hidden. Require agreement that the whole passage is absent, the location matches and the candidate is complete and faithful.
5. Check an exact Chinese cue in each missing paragraph. Require whole-word English quotations in both immediately adjacent paragraphs that together identify exactly one gap. At a chapter boundary the absent side must be empty. A disputed claim, ambiguous quotation or malformed suggestion leaves the group withheld.

Read the evidence before making any change. These checks cannot establish literary quality or exclude shared model errors. The program never inserts text or alters the manuscript.

## Results and replay

- `suggestions.jsonl` has one row per group in source order. Each records one-based Chinese `first` and `last`, English `after`, the edition digest in `input`, `status`, `english` and `reason`. A `proposed` group includes the translation and review explanation. A `withheld` group has an empty list and a reason code. Declined drafts and raw checks remain in private receipts.
- `summary.json` counts groups, omitted paragraphs, translation requests, checks, proposed groups and withheld groups. With no omissions, the suggestions file is empty, all counts are zero and neither stage runs. Only counts and execution summaries go to standard output.
- Keep `inputs.json`, the unaltered `edition.json` copy, and the `translate/` and `verify/` stages with the results. Reuse the same command and folder for [receipt replay](../literary-revision/INFERENCE.md). The default is GPT-6.3 Astra at high effort. Use `--retry-failed` up to four for recorded execution failures. A failed request or damaged receipt stops publication. Changed inputs or model settings need a fresh directory.
