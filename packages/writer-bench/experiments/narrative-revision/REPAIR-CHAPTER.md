# Review optional repairs without changing the proof

[D8w](DESIGN.md#when-the-fault-lies-at-the-other-end) adds an experimental [companion page](REPAIRS-PAGE.md) to the [chapter continuity review](CONTINUITY-REVIEW.md). Use it to inspect a suggested repair at either end of a recurring detail. The normal review and its plain-text proof remain available unchanged.

**Online mode sends authorized current and preceding text to GPT-6.3 Astra and may incur charges.** Use separate private folders outside Git. Set `OUT` to the chapter run, `REPORT` to the ordinary continuity report and `REPAIRS` to a new sibling folder. Supply both previous chapter paths or omit both.

```sh
umask 077
python3.11 -B repair_chapter.py \
  --input "$EN" --source "$ZH" \
  --previous-input "$PREV_EN" --previous-source "$PREV_ZH" \
  --method proofread --audit --coverage \
  --out "$OUT" --report "$REPORT" --repairs "$REPAIRS" --workers 2
```

This command can also start with three empty folders. Use the method, files and optional checks of the original run when resuming. After publication repeat the same command with `--offline` to verify the three stages without further requests.

1. Open `$REPORT/review.html` to review the chapter. You can save your selections and optional insertions here.
2. Open `$REPAIRS/review.html`. It starts with the ordinary proposal, with all repairs off. Load the choices file saved from the corresponding continuity report if you want to build on those decisions.
3. Inspect the changed paragraph, linked references, surrounding passage and Chinese. A suggested paragraph can come from the six-stage control or a separately tested short revision. Switching it on replaces that entire selected paragraph. Reread the result with any other selections before exporting.
4. Export a separate English copy. The page keeps repair switches only in the current tab. Treat files in the browser's download folder as private.

The extra [comparison procedure](RESOLVE-LINKS.md) considers only confirmed issues and checks the same reference pair in both orders. It can miss a real problem or suggest the wrong fix. An empty report means there is no verified option to display. It cannot establish that the text is correct.

The last JSON object has separate `usage` for additional checks, `repairs` for their decisions and `continuity` for the prior workflow including its chapter totals. These include saved work. Use `--retry-failed` only after inspecting an execution failure and keeping its records.
