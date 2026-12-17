# Private bilingual corpus

[P2 of the literary revision design](DESIGN.md) uses the polished English and Chinese raw editions of *Mirror Legacy* spanning 1567–1652. Only the first 28 chapters enter this study. Set `ENGLISH` and `CHINESE` to the two EPUB paths and `PRIVATE` to an existing private directory outside Git. Run from this directory with Python 3.11 or newer.

```sh
python3.11 -B corpus.py --english "$ENGLISH" --chinese "$CHINESE" --out "$PRIVATE/corpus"
```

The destination must be new. The importer stages all four files together and renames the completed directory into place. On POSIX, directory permissions are 0700 and files are 0600. Keep the entire directory private. The CLI reports only split names, chapter counts and SHA-256 digests on success.

| File | Chapters | English paragraphs | Chinese paragraphs |
| --- | --- | ---: | ---: |
| development.jsonl | 1567–1576 | 1,049 | 1,408 |
| qualification.jsonl | 1577–1582 | 738 | 927 |
| final.jsonl | 1583–1594 | 1,144 | 1,556 |

Only open the split authorized for the current phase. Each UTF-8 line contains an integer `chapter`, its `split` and ordered arrays of paragraph strings named `english` and `chinese`. Paragraph IDs start at one within each language and chapter. Verify passage correspondence separately. A paragraph may map to several paragraphs in the other edition.

## Provenance and integrity

The importer checks the container, package manifest and reading order. It reads only the selected XHTML members and checks their combined digest before parsing the text. The edition digest is SHA-256 over the concatenated binary SHA-256 digests of selected members in chapter order. The English member names use sequential slots starting at one, while the Chinese filenames use chapter numbers. Each language must also have a matching numbered chapter heading.

The importer omits headings, keeps paragraph text inside block quotes and emphasis, removes outer whitespace and represents hard line breaks with a single newline inside the paragraph. The plain text omits styling. In `manifest.json`, each source chapter records its member digest, paragraph count and `breaksAfter` list of paragraph IDs preceding horizontal rules. The manifest also records edition digests and each split's filename, range, row count and SHA-256.

Run the synthetic tests without either book using `python3.11 -B -m unittest -v test_corpus`.
