# Review a complete translation against published criteria

[D4d](DESIGN.md#d4a-external-inputs-before-independent-grading) implements the [external control](PROTOCOL.md#external-controls) on five independently drafted documents. It uses the numbered requirements from Zhao et al. and ByteDance-Seed’s [DiscoX release](EVIDENCE.md#can-an-edit-meet-an-experts-requirements-for-a-literary-passage). The result is a model assessment of specific requirements. It provides no human rating of the new writing or official benchmark score.

## Grade each version separately

Freeze the editing methods and all five [first drafts](DISCOURSE.md) before accessing the criteria. Set `DATA` to the pinned JSON file, `DRAFT` to the directory from `discourse.py`, `PROPOSALS` to one complete proposal JSONL and `RESULT` to a separate owner-only output directory for that version. Keep all paths outside Git. Run from this directory.

```sh
umask 077
python3.11 -B criteria.py --data "$DATA" --chapters "$DRAFT/chapters.jsonl" \
  --cases "$DRAFT/cases.jsonl" --proposals "$PROPOSALS" --method "$METHOD" \
  --out "$RESULT" --workers 3 --model gpt-6.3-astra --effort high
```

Repeat for `original`, `fourth` and the frozen challenger, keeping the reviewer settings fixed. Pass the expected method to catch a wrong file. When omitted, the single consistent method comes from the proposals. The `original` version must reproduce the draft exactly.

The checker verifies the release digest, registered documents, genre, language direction, numbered criteria and full Chinese line arrays. It regenerates the canonical windows and checks their content, positions and case digests. Every window needs one matching complete proposal with the right layout and change count. The checker rejoins the English windows in order before requesting five separate readings, one per complete document. Each reviewer receives only the Chinese text, one English version, the criteria and opaque IDs.

A missing, duplicate or foreign document or criterion ID stops publication. For each point the reviewer gives `met`, `missed` or `uncertain`, quotes both texts and explains its decision. For omissions the English quote should locate nearby wording. Each quote must include a letter or digit and occur within a single paragraph on its own side. The English excerpt must have word boundaries. We require at least three English words in the explanation. A failed check makes that point uncertain and adds it to `unsupported`, which is a subset of `uncertain`. These checks verify location and minimum explanation length. A reviewer can still misinterpret a passage or mistake an illustration for mandatory wording.

## Inspect and compare

`checks.jsonl` contains private document cards, input digests, complete replies and verified classifications. Keep it with `summary.json`, the immutable plan, usage and [receipts](../literary-revision/INFERENCE.md). Repeat the same grading command to verify exact request replay. An absent receipt after completion fails replay. Recorded execution failures allow up to four retries under the protocol.

Compare two completed directories offline, or pass the two `checks.jsonl` paths with their adjacent summaries. The command checks record hashes, classification evidence, summary counts, complete coverage, distinct methods and identical draft, source and rubric across versions. It never invokes a model. It cannot authenticate a rewritten set of records. Keep the input freeze and receipts for independent verification.

```sh
python3.11 -B criteria.py compare --left "$INCUMBENT" --right "$CHALLENGER"
python3.11 -B -m unittest test_criteria
```

Both reports give numeric results for `fiction` and `essays`. Each group has a `total` and a `documents` array in the [registered order](EVIDENCE.md#can-an-edit-meet-an-experts-requirements-for-a-literary-passage). Fiction has 9 and 18 points. Essays have 5, 14 and 7. The matrix uses the left version for rows and the right for columns, each ordered **met, missed, uncertain**.

| Left to right | Met | Missed | Uncertain |
| --- | --- | --- | --- |
| Met | Retained | Loss | Unresolved |
| Missed | Repair | Still missed | Unresolved |
| Uncertain | Unresolved | Unresolved | Unresolved |

Count each point once, including uncertainty on both sides. Compare each editor with the same unchanged draft as well as with the other editor. Keep the individual document results visible. Points within a document can depend on one another, and separate calls can disagree even about identical wording.
