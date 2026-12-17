# Private chapter input and review copy

[P7d](DESIGN.md) adds two local Python functions. They read and write plain text without making model calls. Keep the source files, cases and proposals private.

## Prepare a chapter

Call `chapter.prepare(english_path, chinese_path)` with corresponding UTF-8 text files. Each nonblank physical line is one paragraph, including any headings or scene markers. Remove hard wrapping within paragraphs before preparing the files. The two languages may have different paragraph counts. The caller supplies the matching chapters and verifies their correspondence during alignment.

The result has `chapter=1`, `split="custom"` and ordered `english` and `chinese` lists. Pass it to `cases.pick(row, full=True)` before aligning and editing. Use all returned passages. The model sees trimmed paragraph interiors. Interior tabs, apostrophes and Unicode punctuation are preserved. A leading UTF-8 BOM is optional. Empty inputs, embedded BOMs, unsupported controls and Unicode line or paragraph separators are rejected.

## Write a proposed reading copy

After editing, pass the full aligned case list and the matching proposal list from a single method. The last argument is a **new file path** in an owner-only directory outside Git.

```python
from chapter import write_copy
from protocol import load

write_copy(english_path, load(cases_path), load(proposals_path), run_dir / "proposed.txt")
```

The function checks case and proposal IDs, case digests, paragraph numbers, current English text and change counts. Only standard `edited` or `unchanged` rows are eligible. Missing, duplicated, invalid or withheld passages stop publication. Each proposed paragraph must be nonempty, single-line and free of added outer whitespace.

The writer substitutes each paragraph by position, retaining the current English file's indentation, trailing spaces, blank lines, optional BOM, CRLF, CR or LF endings and presence or absence of a final newline. These layout details are outside the case digest. An unchanged chapter round-trips byte for byte. The writer creates a separate mode-0600 file using a hard link in the destination directory. An existing destination, including a symlink, is never overwritten. This copy is for review. The functions neither approve edits nor verify semantic fidelity.
