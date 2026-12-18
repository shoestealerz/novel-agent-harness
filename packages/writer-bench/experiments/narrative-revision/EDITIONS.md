# Extract each edition independently

[D5k](DESIGN.md#d5j-detect-chapter-drift-before-editing) reads two local EPUBs for the [registered chapter search](PROTOCOL.md#extension-after-original-operational-preflight). Use explicit inclusive ranges of 1–120 chapters per edition and a dedicated owner-only output directory outside Git. This step makes no network or model calls.

```sh
umask 077
python3.11 -B editions.py --english "$EN" --chinese "$ZH" \
  --en-start 205 --en-end 240 --zh-start 196 --zh-end 258 --out "$OUT"
python3.11 -B -m unittest -v test_editions
```

The reader uses the [paired extractor's](PAIRED.md) member lookup, heading, size, XML and paragraph checks on each edition separately. It reads selected members in memory and never unpacks archive paths. It also rejects links, special file types, encrypted entries and backslashes in selected filenames. A damaged archive that cannot be indexed stops the command before publication.

## Read the private records

`english.jsonl` and `chinese.jsonl` each contain one row per requested number in ascending order. Success retains `chapter`, `status` set to `ok`, `sha256` of the original uncompressed XHTML bytes and the `paragraphs` array, including embedded English hard breaks. Failure retains only `chapter` and a fixed `status` code.

| Status | Meaning |
| --- | --- |
| `missing`, `ambiguous`, `misnumbered` | No unique eligible member or a mismatched English filename slot |
| `oversized`, `unsupported`, `unreadable` | Member size, format, file type or integrity prevented a safe read |
| `xml`, `heading`, `markup`, `boundaries`, `empty` | The chapter failed a document, numbering or prose check |

Only success and failure counts are printed. A failure on one side leaves the other edition intact. Matching numbers alone cannot establish that two chapters cover the same events. Use separate correspondence and full alignment checks before editing.

Exact replays reuse the saved records. A different successful member digest, changed status or new range requires a new output directory. Failed members have no content digest, so an unchanged failure code cannot establish that the underlying bytes stayed the same.
