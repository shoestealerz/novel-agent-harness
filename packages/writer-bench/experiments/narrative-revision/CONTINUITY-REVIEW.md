# Review a chapter for broken connections

[D8o](DESIGN.md#continuity-across-separate-editing-windows) adds a separate reading after the [chapter command](USAGE.md). It looks for links between paragraphs that read well individually but contradict one another. A title can belong to the wrong speaker. An object can change between its introduction and its return. These issues can fall outside the aligned passage and a name list.

**Online mode sends the complete current chapter and any preceding chapter in both languages to GPT-6.3 Astra.** It can incur costs. Only use material you are authorized to send. Work outside Git with private, owner-only directories. Keep reports, drafts and browser downloads private.

## Run

From this directory, use the same chapter flags as for the ordinary review. Set `REPORT` to a new directory separate from `OUT`. It must be neither an ancestor nor a descendant of `OUT`. The command can prepare a new chapter or reuse a completed one. Use both preceding files or omit both.

```sh
umask 077
python3.11 -B continuity_review.py \
  --input "$EN" --source "$ZH" \
  --previous-input "$PREV_EN" --previous-source "$PREV_ZH" \
  --method proofread --audit --coverage \
  --out "$OUT" --report "$REPORT" --workers 2
```

Open `$REPORT/review.html` locally. The initial selection and the text of the proof in `OUT` remain unchanged. The new warnings alter the identity of the reading page. Keep selections saved from each page with that particular report.

## Review a warning

1. A [separate reader](REFERENCE-AUDIT.md) proposes up to eight specific pairs of references. A fresh reading sees the anchors without the allegation and decides whether a real source connection has been broken. A confirmed target is always in the current English chapter. An unresolved link cannot trigger a suggestion.
2. An [independent comparison](REFERENCE-CHOICE.md) considers a single six-stage paragraph in place. Everything else stays fixed. The comparison knows the paragraph number but never sees the first reader's complaint. A suggestion requires supported agreement in both orders. With the six-stage editor as the selected method, both wordings already match.
3. Look up the two English and Chinese paragraph numbers in the warning. The previous chapter, when referenced, is in the supplied files. Switch the reference to **Six-stage** to compare the alternative. Select an individual paragraph only after reading it in context. Recheck the whole scene in **Read** before exporting. Changes that work individually may interact. Optional missing material is outside the continuity comparison.

The final JSON includes `chapter` for the ordinary workflow, `scan` for reference findings, `alternatives` for paragraph choices, `added_flags` and separate continuity `usage`. Inspect `scan.incomplete`, unresolved flags and the underlying text even if the alternative count is zero. The scan and comparisons use xhigh effort. A positive or negative finding can be mistaken.

For verification, repeat the same command with `--offline`. Both the chapter and the report must already exist. The command checks the original inputs, exact model receipts, alternative assignments, flags and page bytes. Keep any failed attempts and use `--retry-failed` for inspected execution failures. Distinct chapter editions, check combinations and methods require separate reports. A completed report is immutable.
