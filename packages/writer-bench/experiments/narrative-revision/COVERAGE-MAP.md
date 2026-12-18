# Check the whole chapter for missing content

[D5o](DESIGN.md#d5n-find-missing-material-inside-a-well-aligned-passage) checks each Chinese paragraph against the English, including passages whose endpoints already align. This is a review step. It never edits a manuscript or supplies feedback to an editor. See the [registered coverage test](PROTOCOL.md#checking-omissions-independently).

Use the paired records from [chapter intake](INTAKE.md). Each request sends the complete current chapter in both languages to signed-in Codex. Use authorized texts and separate owner-only directories outside Git for the original and revised checks.

```sh
umask 077
python3.11 -B coverage_map.py --chapters "$INPUT/chapters.jsonl" --out "$ORIGINAL"
python3.11 -B coverage_map.py --chapters "$INPUT/chapters.jsonl" \
  --cases "$INPUT/cases.jsonl" --proposals "$PROPOSALS" --out "$REVISED"
python3.11 -B -m unittest -v test_coverage_map
```

The last chapter row is current. An optional preceding chapter stays outside the requests. Omit both optional paths to inspect the original translation. When both are supplied, the program checks proposal identities, case digests, original Chinese evidence and complete English paragraph coverage before assembling the proposed reading. It validates any preceding chapter numbering before adapting the current cases to the [single-chapter replacement check](../literary-revision/chapter.py).

## Two independent readings

GPT-6.3 Astra high is the default. Each request covers up to 12 consecutive Chinese paragraphs in the context of the entire numbered chapter. The first reader locates the corresponding English. The second reads English first and checks which meanings a reader can recover. Each receives only an opaque ID, the focus numbers and the two texts. Neither sees the other reader's evidence. Missing or duplicate paragraph numbers, foreign IDs and malformed answers stop publication.

| Status | Required agreement |
| --- | --- |
| `present` | Both readers find the meaning in overlapping English ranges. |
| `partial` | Both find only partial coverage in overlapping ranges. |
| `omitted` | Both find the entire narrative paragraph missing at the same English gap. |
| `note` | Both classify the paragraph as a note outside the narrative. |
| `divider` | Both classify it as formatting and quote the complete line. |
| `uncertain` | Evidence is unsupported or ambiguous, or the readings conflict. |

A quotation must occur inside the specified Chinese paragraph or one English paragraph in the cited inclusive range. It must include at least two letters or digits, counting Han characters, or the entire short line with at least one such character. A divider can consist entirely of symbols. An explanation needs at least four letters or digits. These checks establish a location and minimum evidence. Inspect the meaning separately, especially for compressed or repeated passages.

## Records and replay

- `edition.json` holds the actual `english` and `chinese` arrays in that order. Each `coverage.jsonl` row binds its one-based Chinese `number` to the digest of this object and retains both checked readings in locator then recovery order.
- For a confirmed omission, `after` gives the English paragraph immediately before the gap. Zero means before the first paragraph and the final number means after the last. Adjacent omissions can share the same position. Otherwise the combined `after` is null.
- Each reading stores the status, source number, exact `zh` and `en` evidence, inclusive English `first` and `last`, `after` and `reason`. Unmapped readings use zero English bounds and an empty English cue. The request uses −1 for an inapplicable gap and the saved reading uses null. Invalid evidence becomes uncertain. An unsupported source quotation is cleared. Raw responses remain in the private receipts.
- `summary.json` counts both chapter lengths and all six classifications. Keep the `locate/` and `recover/` plans, receipts and usage with these files for exact replay. Reuse the same command and folder. Follow the [retry protocol](PROTOCOL.md#measurement) for recorded execution failures.
