# Private EPUB import

This is the D4 importer for the [translation improvement study](../DESIGN.md). Its only dependencies are Python 3.9+ and the three registered local EPUBs. The books and their extracted contents remain outside this repository.

## Run

From this directory, set `RI` to the polished English edition, `ML_EN` to the edited English edition and `ML_ZH` to the corresponding Chinese raw edition. Set `PRIVATE` to an existing private directory outside Git. The importer creates a fresh `corpus` directory there and refuses to overwrite an existing one.

```sh
python3 -B import_epubs.py \
  --ri "$RI" --ml-en "$ML_EN" --ml-zh "$ML_ZH" \
  --out "$PRIVATE/corpus"
```

On POSIX systems the output directory has mode 0700 and its files have mode 0600. Standard output reports only the split names, record counts and file digests. Keep the manifest private too. It records absolute input paths, edition fingerprints, chapter and paragraph counts, split ranges and output SHA-256 digests. Input books are opened read-only.

The synthetic tests work without any books.

```sh
python3 -B -m unittest -v
```

## What each split contains

Each UTF-8 JSON line holds one chapter with `corpus`, integer `chapter`, `split` and `english`. Only `ml` rows add `chinese`. Both text fields contain ordered arrays of nonempty paragraphs. Rows are ordered by corpus as shown below, then by chapter. Read only the split authorized for the current phase.

| File | English revision (`ri`) | Chinese-grounded revision (`ml`) | Rows |
| --- | --- | --- | ---: |
| development.jsonl | 1–490 | 1595–1630 | 526 |
| validation.jsonl | 491–560 | 1631–1642 | 82 |
| sealed.jsonl | 561–700 | 1643–1654 | 152 |

The importer selects members from ZIP directory metadata before reading chapter data. It never opens the body of an out-of-range chapter. It checks the registered edition by hashing each selected XHTML member with SHA-256, concatenating the 32-byte hashes in chapter order and hashing the result with SHA-256. This fingerprint covers all selected content, independent of ZIP timestamps, compression and excluded files. Changing editions requires a new study decision and a new fingerprint.

The parser keeps body paragraphs in order, preserves inline text and punctuation, and represents an internal line break as an escaped newline within the paragraph. It excludes headings, navigation and notes. The English-only edition sometimes omits the chapter number in the heading, so both number fields in its member name must agree. Missing or duplicate IDs, incompatible numbered headings, unexpected markup and empty paragraphs stop the import before publication.

## Alignment exception

The raw edition has an extra text at archive slot 0048 with an Arabic-digit heading for chapter 1646. Its body differs from the Chinese-numeral chapter 1646 at slot 0053. The importer excludes slot 0048 and follows the uninterrupted Chinese-numeral headings from 1595 through 1654, checking every selected heading. This maps 0049 to 1642 and 0061 to 1654. Using a constant offset would shift the validation boundary and the remaining chapters.

The manifest flags 1646 for bilingual verification after the final freeze. Exclude it from source-fidelity claims unless that check succeeds. Chapter numbers establish candidate pairs only. Verify the source passage for any localized judgment. English and Chinese paragraphs can be split or combined differently, so do not pair them by array position.
