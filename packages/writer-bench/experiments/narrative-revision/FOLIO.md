# Edit one passage after reading the chapter

[D6h](DESIGN.md) tests whether the full Chinese chapter helps an editor improve a completed English draft. A later scene may clarify an earlier phrase. The editor still has to preserve when readers discover that fact, how close they stand to the narrator and what the speaker leaves unsaid.

Use the same private cases and chapter arrays as the [six-stage control](BASELINE.md). This command sends the entire Chinese chapter for each focus to signed-in Codex. Use only authorized text and keep outputs in a dedicated owner-only folder outside Git.

```sh
umask 077
python3.11 -B folio.py --cases "$CASES" --chapters "$CHAPTERS" \
  --draft "$CONTROL/fourth/proposals.jsonl" --upstream fourth --out "$OUT" --workers 3
python3.11 -B -m unittest -v test_folio
```

The [development trial](DEVELOPMENT.md#next-registered-trials) uses the defaults of GPT-6.3 Astra, `xhigh` effort and exactly one passage per request. Workers may run separate requests concurrently. Other batch sizes are rejected.

- Each request presents the complete current chapter in reading order as `zh_before`, `zh_focus` and `zh_after`. The limit is 40,000 characters summed over Chinese paragraph strings. A longer chapter stops the run before any requests. No passage is clipped.
- The [workshop](WORKSHOP.md) budget still governs English neighbors and tentative earlier terminology. The original and numbered working paragraphs remain available even at a budget of zero. No earlier review comments, scores or rejected suggestions are passed to the editor.
- Only the numbered working paragraphs can change. Each correction needs an exact phrase from the Chinese focus. Evidence found only outside it, lost protected expressions or changed quotation marks cause a suggestion to be withheld. A valid cue cannot establish that a correction preserves meaning or avoids an early revelation.

The `chapter/` directory retains the request plan, receipts and usage. Keep it with `proposals.jsonl` for exact replay. Each proposal records changes relative to the original English. Compare its text with the supplied working copy to identify the edits made in this pass.
