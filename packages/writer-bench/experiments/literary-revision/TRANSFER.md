# Earlier-chapter transfer sample

[P6c](DESIGN.md) sets aside 12 passages from 12 separate chapters of the same novel. Use this file for an independent transfer check after freezing the methods. Keep it separate from development, qualification and final confirmation.

## Selection and limits

The sample spans chapters 1–40 at intervals of three or four chapters. To vary scene position, the starting offsets cycle through the start, one quarter, halfway and two thirds of each chapter's English paragraph count, rounded down. Each window grows by complete paragraphs toward 135 words. The 12 windows contain 1,772 whitespace-delimited words, ranging from 135 to 155. They include dialogue, exposition, action and interior narration. Selection used chapter and paragraph position without reference to proposed edits, errors or reviewer preferences.

A Codex agent read each English passage and the corresponding Chinese, checked the opening, intervening content and closing against the source and recorded inclusive paragraph ranges. All 12 original windows were retained. Three share a Chinese boundary paragraph with neighboring English and carry a partial flag with a boundary note. The other nine have clear boundaries. These labels describe correspondence only. No human adjudication was performed.

This is a small systematic sample of an earlier story period and a different English edition. It cannot separate edition effects from changes in narrative material, establish translator identity or predict performance on other novels. Opening scenes and short windows may be overrepresented.

## Private replay

Use the paired full English and raw Chinese EPUBs and the owner-only annotation key stored alongside the original transfer file. Set `ENGLISH`, `CHINESE`, `KEY` and `OUT` to their respective paths, with the output directory outside Git. Python 3.11 or newer suffices. No model call is made.

```sh
python3.11 -B transfer.py --english "$ENGLISH" --chinese "$CHINESE" --annotations "$KEY" --out "$OUT"
python3.11 -B -m unittest -v test_transfer
```

The program checks the digest of the ordered annotations and each selected XHTML member. It opens only the annotated chapter members. The English edition numbers files from one, while the Chinese files use zero-based slots. English paragraphs preserve inline text. Chinese paragraphs use nonempty text following line breaks, excluding the repeated title and end marker. All ranges are one-based. The key binds the chapter, paragraph ranges, member digests and any boundary note. Keep it private.

The resulting `cases.jsonl` follows P5 with up to two paragraphs of context on each side in each language and no glossary terms. Literal cues come from the verified endpoints. They allow downstream checks but do not independently establish the alignment.
