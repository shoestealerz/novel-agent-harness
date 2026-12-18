# Independent literary first drafts

[D4c](DESIGN.md) prepares one fixed draft for each of five Chinese documents in the [external comparison](PROTOCOL.md#external-controls). See the [release audit and attribution](EVIDENCE.md) for Zhao et al. and ByteDance-Seed's [DiscoX](https://huggingface.co/datasets/ByteDance-Seed/DiscoX) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This adaptation removes blank lines and outer whitespace, generates a first English translation and partitions it into editing windows. It yields no official benchmark score.

Set `DATA` to the unmodified [pinned JSON file](https://huggingface.co/datasets/ByteDance-Seed/DiscoX/resolve/f6d3d51d0c37ed9052ff65e78bf6cd55b815c2aa/discox.json). The program reads a local file and sends only the selected Chinese lines and an opaque ID with a fixed translation brief to the signed-in Codex CLI. Run after freezing the editing methods. Keep the input and all results outside Git.

```sh
umask 077
python3.11 -B discourse.py --data "$DATA" --out "$OUT" --workers 3
python3.11 -B -m unittest -v test_discourse
```

## Input and translation

`sources(path)` verifies the audited SHA-256 digest before parsing. It returns a dictionary mapping integer prompt IDs to stripped nonblank `ori_text` lines. Fiction tasks 26 and 79 come first, followed by essays 1, 51 and 86. The five sources have 28, 24, 4, 11 and 12 lines respectively. The IDs are deliberately nonconsecutive so chapter context cannot cross documents.

GPT-6.2 Astra high is the default first translator. Each request covers one complete document with one-based line numbers. The request omits prompt IDs, titles supplied as metadata, genre labels, task instructions, examples, criteria and reference material. The answer must retain the opaque ID and every line number in order, with a single nonempty English paragraph for each. A response that fails the layout or identity checks stops publication. Keep all receipts and report unusable drafts. Never edit or regenerate the initial output to improve its quality.

## Coverage and replay

- `chapters.jsonl` holds each integer prompt ID as `chapter` with parallel `english` and `chinese` arrays. Each English line is kept as returned.
- `aligned(chapter)` reconstructs the corresponding rows in `cases.jsonl`. The existing `cases.windows` rule uses a 165-word budget, retains long paragraphs whole and covers every line once. For each zero-based half-open window `[start, end)`, English and Chinese both cover lines `start + 1` through `end` inclusive. Each has up to two neighboring paragraphs per side. The ID is `digest(["discourse-1", chapter_number, start, end])[:20]`. Cues use up to twelve characters from the first line's beginning and last line's end. Each record has clear structural alignment, an empty note and no glossary. Line numbering alone cannot verify meaning.
- `plan.json`, `calls/` and `usage.json` preserve the translation cost separately from editing and evaluation. Use one dedicated owner-only output directory and retain it for exact replay. Follow the study protocol for recorded execution failures. Evaluate the unchanged draft and edited versions against the same external criteria, reporting fiction and essays separately.
