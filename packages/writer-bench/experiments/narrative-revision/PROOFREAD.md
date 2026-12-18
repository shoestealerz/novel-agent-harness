# Try English line edits with a bilingual veto

[D6v](DESIGN.md) starts from [reprise](REPRISE.md). A literary editor can suggest a phrase or sentence with a stronger rhythm or a more distinctive voice. A separate bilingual reader can veto each exact change. A passage can remain untouched.

Use the same private cases, paired chapters and corresponding reprise proposals. The command sends authorized passages and complete Chinese chapters to signed-in Codex. Choose a dedicated owner-only output directory outside Git.

```sh
umask 077
python3.11 -B proofread.py --cases "$CASES" --chapters "$CHAPTERS" \
  --draft "$REPRISE/proposals.jsonl" --upstream reprise --out "$OUT" --workers 3
python3.11 -B -m unittest -v test_proofread
```

The defaults are GPT-6.3 Astra at extra high effort and one passage per request. Separate requests can run concurrently. The [workshop](WORKSHOP.md) validates the draft and chapter evidence before any request.

## What can change

1. **English reading.** The editor receives numbered working paragraphs with bounded English neighbors. Embedded Han characters are masked. The editor can suggest up to three substitutions, with at most one per paragraph. Each original phrase must occur exactly once at whole-word boundaries. Multiple suggestions for one paragraph are all set aside. Empty, unchanged, masked or multiline substitutions and control characters are rejected. A passage without editable letters skips both stages.
2. **Source reading.** For passages with valid suggestions, the reader gets the entire current Chinese chapter, the local English and each proposed substitution in place. An approval needs an exact phrase in the Chinese focus. The reader cannot offer another rewrite. The [chapter check](CHAPTER-VOTE.md) enforces the 40,000-character Chinese limit.
3. **Application.** Only the exact proposed span can change. Everything outside it remains verbatim. The shared safeguards can still withhold an approved change if the cue is unsupported, an expression is lost or quotation boundaries change. Incomplete decisions, foreign IDs and mismatched paragraph numbers stop publication.

## Records and replay

Keep `inputs.jsonl`, `spans.jsonl`, `decisions.jsonl` and `proposals.jsonl` with the active `edit/` and `check/` stage plans, receipts and usage. The spans file preserves both proposed and discarded substitutions. The decisions file binds the spans and output, records skips and distinguishes the reader's approval from actual application. Count `applied` entries to measure this pass. The standard proposal change count compares with the original translation.

Use the same inputs, settings and directory for replay. Changed inputs and missing receipts under completed stages stop the run. A cue identifies supporting text. It cannot certify that the English preserves every implication.
