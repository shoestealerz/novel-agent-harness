# Private chapter reader

[D7b of the study](../DESIGN.md) turns two or three matched revision runs into a single offline HTML file. Use it for close reading after generation. The target names are visible, so use the [separate blinded review](../EVALUATION.md) for preference tests.

## Create a reading copy

From `packages/writer-bench`, set `private` to the existing private directory that holds your runs. Pass each run’s merged `records.jsonl`. The last target opens first. Use a new filename outside Git.

```sh
reader=experiments/translation-improvement/reader
python3.11 -B "$reader/reader.py" \
  "$private/direct/records.jsonl" "$private/guarded/records.jsonl" \
  --out "$private/reading.html"
```

Open the resulting file in a browser with JavaScript enabled. It contains the English text, displayed proposals and any supplied Chinese evidence. Treat it as a manuscript. The generator creates the file exclusively with owner-only permissions on Unix. The reader has no network dependencies, persistence, telemetry or approval controls. It never writes to a book.

## Reading a chapter

Select a chapter or use the arrows. Switch **Proposal** to compare each target against the same English input. Use **A−** and **A+** to adjust type size.

- **Compare** shows deleted wording in the input and inserted wording in the proposal. Narrow screens stack changed paragraphs and display unchanged ones once.
- **Changes** shows just changed paragraphs, unaligned windows and review notices.
- **Read** presents the selected version as continuous prose. Include an identity run if you also want to read the unchanged input in this mode.
- **Chinese** opens the chapter evidence beside the English, or in a collapsible panel on small screens. The editions may divide paragraphs differently. Verify the correspondence manually.

## Coverage and limits

The generator checks for one distinct target per file, a single trial numbered zero, matching task IDs and identical task content across runs. It orders windows by index, checks consecutive paragraph references and requires consistent chapter metadata and evidence. It compares the declared tasks only. It cannot detect a whole chapter omitted from every run or verify the actual model used.

**Full chapter** means all declared windows are present, the input is contiguous from paragraph one, coverage was set to `full` and the selected response has matching paragraph counts. This structural check cannot detect every dropped idea or reordering. A sampled chapter or one missing windows is labeled **Excerpt**. An unaligned response appears as a separate block without invented paragraph matches. An incomplete generation has a warning and may have no output. Invalid, withheld and partially withheld edits carry notices. The reader includes only the returned text, leaving rejected raw generations in the private records.

Run the synthetic unit tests from this directory with `python3.11 -B -m unittest -v test_reader.py`.
