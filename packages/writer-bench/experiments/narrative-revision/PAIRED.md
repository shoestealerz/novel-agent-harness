# Private chapter pairs

[D2](DESIGN.md) reads the same two early editions as the [transfer study](../literary-revision/TRANSFER.md). Run from this directory with Python 3.11 or newer. Point `ENGLISH` and `CHINESE` to the two private EPUB files and `OUT` to a new private directory outside Git. Set `START` and `END` to the authorized inclusive chapter range for one split.

```sh
python3.11 -B paired.py --english "$ENGLISH" --chinese "$CHINESE" \
  --start "$START" --end "$END" --out "$OUT"
python3.11 -B -m unittest -v test_paired
```

Only the chapter and failure counts go to standard output. Check the private inventory even when the command succeeds. No inference or network access is involved.

## Matching and boundaries

The reader indexes filenames under `OEBPS/Text/` and opens only unambiguous members in the requested range. Both filename patterns start with a four-digit slot. The English pattern is `SSSS_Chapter_N_TITLE.xhtml` and requires the slot to equal chapter N. The Chinese pattern is `SSSS_N_.xhtml`. Gaps can shift the Chinese slot, so the reader matches N independently of slot and archive order. Duplicate chapter numbers in either index disqualify that pair. Each selected member must use stored or deflated compression and have at most 256 KiB of uncompressed data.

Each body must start with one plain heading prefixed by `Chapter N:` or `第N章`. English paragraphs retain text, including text inside simple italic, emphasis, bold and strong tags. A hard break inside a paragraph becomes a newline. Surrounding line whitespace is trimmed. In Chinese, each nonempty text segment following the heading or a break is a separate paragraph. The first must repeat the complete heading and the last must equal `(本章完)`. Only those two segments are removed. Unknown body elements, nested inline elements, empty prose and unverifiable boundaries disqualify the pair.

These checks establish structural correspondence. They cannot establish whether two editions cover the same events. Check passage alignment separately, including both literal Chinese endpoints.

## Results and replay

- `read_pair(english, chinese, chapter)` takes two paths and a positive integer. It returns `chapter`, `english`, `chinese`, `en_sha256` and `zh_sha256`, or raises a text-free `ValueError`.
- `extract(english, chinese, start, end)` returns the two lists written by the CLI. Both are ordered by chapter.
- `chapters.jsonl` contains one row per accepted pair with just `chapter` and the `english` and `chinese` paragraph arrays. The file is empty when all pairs fail.
- `inventory.jsonl` covers every requested number. Each row has `chapter`, `status` and the SHA-256 digest of each readable selected XHTML member before parsing. A status of `ok` means both sides passed. Other statuses identify the side and reason, such as `zh_missing` or `en_heading+zh_boundaries`. A corrupt archive that prevents indexing stops the run.

Both files are owner-only. The command saves the inventory first so a rerun can resume after interruption. Exact replays reuse existing files. Changed inputs or a changed range require a new directory. Keep both files private.
