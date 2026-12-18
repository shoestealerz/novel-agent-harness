# Read two versions of a complete chapter

[D8c](DESIGN.md) asks whether decisions made in individual passages hold together across a chapter. It produces a separate reading on each of two axes. Neither reading selects edits or changes the qualification outcome.

## Run one comparison

Use the complete current chapter from [intake](INTAKE.md) and two sets of finished proposals for those same cases. Keep all files in owner-only directories outside Git. Choose a separate output directory for each chapter, pair and reviewer configuration. The first command sends whole chapters to the [signed-in remote runner](../literary-revision/INFERENCE.md) and can incur charges. The second verifies existing results without any model calls.

```sh
umask 077
python3.11 -B chapter_scene.py --cases "$d/cases.jsonl" --chapters "$d/chapters.jsonl" \
  --left "$d/fourth/proposals.jsonl" --right "$d/reprise/proposals.jsonl" --out "$study"
python3.11 -B chapter_scene.py --cases "$d/cases.jsonl" --chapters "$d/chapters.jsonl" \
  --left "$d/fourth/proposals.jsonl" --right "$d/reprise/proposals.jsonl" --out "$study" --offline
```

The defaults are `--model gpt-6.3-astra`, `--effort high`, `--workers 3` and `--retry-failed 0`. For an interrupted run, keep the same settings and records. The [retry protocol](PROTOCOL.md) allows up to four explicit retries of a recorded failure. A completed judgment, including an abstention, stays fixed.

The inputs must cover the current English chapter in order, with contiguous windows, unchanged neighbors, matching Chinese slices and literal boundary cues. The two drafts must have distinct method labels. Each proposal is matched by ID and checked against its case digest, paragraph count, layout and changed count. An optional preceding chapter is checked and bound to the run. Only the current chapter reaches a reader.

## What the readers see

- **Prose** presents two complete English versions. The reader follows rhythm between paragraphs, register, speakers' voices and scene pacing. Embedded Han text is masked.
- **Fidelity** presents the complete Chinese chapter and both English versions. The reader follows who speaks, what happens when, recurring names and terms, what characters know and where the source leaves room for doubt.

The [blind comparison](../literary-revision/BLIND.md) gives each axis its own random order and then reverses it. Each presentation has a fresh opaque ID and an isolated request. The prompts show the original paragraph sequence without editing boundaries, paths, methods or previous judgments. If the two displayed versions are identical, that axis skips both requests. A difference confined to masked characters can therefore be invisible on the prose axis.

Each reader returns A, B, tie or uncertain with a rationale and up to three English anchors per side. A preference needs at least one anchor on the selected side. Each quote must contain an English letter, match complete words with the exact case and punctuation in one displayed paragraph and also match the same unmasked paragraph. Redaction marks cannot serve as evidence. The private record lists every matching paragraph number, counting from one. A wrong ID, missing rationale, unsupported preference, excess anchors or any bad quote on either side turns the vote into an abstention. An uncertain answer also abstains. A literal match shows where to inspect a claim. It cannot prove the reader interpreted the line correctly.

## Interpret and replay

The last output line and `summary.json` give numeric counts under `prose` and `fidelity`. Each axis contributes one chapter to exactly one of `left`, `right`, `tie`, `identical`, `disagreement` or `abstain`. A win requires both orders to favor the same underlying version. Two ties make a tie. Opposing preferences or a tie paired with a preference count as disagreement. Either abstention takes precedence. Subcounts distinguish the splits and whether one or both readings abstained. Invalid votes and uncertain votes are counted separately and may overlap. Error counts are per affected reading.

Keep `bindings.json`, `private-keys.jsonl`, `judgments.jsonl`, `summary.json` and any `reading/` plan, attempts and usage together. Replay reconstructs the exact cards, request hashes, retry history, evidence checks and outcomes. Changed inputs or inconsistent records stop the comparison. Python callers use `chapter_scene.run(chapter_scene.parser().parse_args([...]), runner=None)`. A synthetic runner without standard receipts supports a single test run. Verify with `python3.11 -B -m unittest test_chapter_scene`.

Run each of the two diagnostic chapters separately. Keep both outcomes visible. Two orders of one chapter are repeated measurements of that chapter. The two chapters do not support an inferential interval or a claim of human preference.
