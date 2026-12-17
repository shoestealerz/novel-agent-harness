# Private comparison reader

[P6b design](DESIGN.md) · Python 3.11+ · offline HTML

Run from this directory after [preparing the cases and proposed edits](DEVELOPMENT.md#reproduction). Use an owner-only directory outside Git. Choose a fresh HTML filename each time.

```sh
umask 077
python3.11 -B reader.py \
  --cases "$study/development/cases.jsonl" \
  --proposals "$study/development/direct/proposals.jsonl" \
  --proposals "$study/development/voice/proposals.jsonl" \
  --proposals "$study/development/source/proposals.jsonl" \
  --out "$study/private/comparison.html"
```

Open the file directly in a modern browser. The file includes the text of every variant, including hidden ones. Keep it private. No model, server, script, remote font or other external resource is used. The file contains no acceptance actions and changes no source files.

## Reading

- Pick a chapter and then an English paragraph number to jump to a passage. Full chapter means continuous English coverage from paragraph one through the last case with empty trailing context, as produced by `cases.py --full`. Gaps, later starts or trailing context mark selected excerpts.
- Choose a named proposal in **Compare**. On wide screens the original appears first, the proposal next and Chinese alongside. Narrow screens stack each English pair. Scroll the method row horizontally for more versions.
- **Highlight edits** marks original wording in amber and proposed wording in green. Toggle it off to read continuously. Each column preserves its own punctuation, spaces and verse breaks. The word comparison is mechanical and makes no judgment about meaning.
- Read the Chinese focus as a passage with its own paragraph numbers. Its boundaries can overlap the neighboring English. Expand the context and alignment note to check ambiguous boundaries. The term pairs above the comparison come from local evidence and stay visible when Chinese is hidden.
- Each status belongs to the proposal. An invalid edit can show the original as a fallback. Check withheld, partial and review flags before using any proposed text.

## Input checks

Supply one or more proposal files, each with a distinct method. The original comes directly from the cases. Each file must cover exactly the same unique IDs. The reader orders passages by chapter and English start, verifies the digest of every input case, rejects overlapping English ranges and checks paragraph counts, line breaks, statuses and change totals. It escapes manuscript data as text and ignores additional proposal metadata. Hashes bind proposals to their inputs. They cannot establish translation quality or verify the original alignment.

The library entry points are `render(cases, files)`, taking loaded case rows and a list of loaded proposal sets, and `publish(path, page)`, which writes a new owner-only HTML file. Run `python3.11 -B -m unittest test_reader` for synthetic tests.
