# Listen for earlier voices

[D6j](DESIGN.md) adds a small set of earlier passages to a [standard bilingual edit](WORKSHOP.md) of the six-stage control. Listen for how a character addresses this particular listener, where an earlier expression returns and whether a change in formality carries meaning. A familiar phrase can pass from one speaker to another. The editor must still establish the current speaker, relationship and meaning from the present scene.

## Run

From this study directory set `d` to the private [baseline](BASELINE.md) and `chapters` to the authorized paired chapter JSONL. Use the original paired editions for retrieval. Keep all material outside Git.

```sh
umask 077
python3.11 -B echoes.py --cases "$d/cases.jsonl" --chapters "$chapters" \
  --draft "$d/fourth/proposals.jsonl" --upstream fourth --out "$d/echoes" \
  --effort high --batch 2
python3.11 -B -m unittest test_echoes
```

## Which earlier passages qualify?

[echoes.py](echoes.py) searches only the immediately preceding chapter. A missing predecessor yields an ordinary scene card without excerpts. The registered batches contain up to two independent cards per request. The editor receives no previous reviews or proposed revisions of the earlier chapter.

1. Search for contiguous strings of two to nine Han characters shared with the Chinese focus. Never join paragraphs or bridge punctuation. Remove common narrative turns before indexing to avoid repeated fragments of ordinary gestures. Consider whole earlier Chinese paragraphs of at most 220 characters. For duplicates after punctuation and whitespace removal, prefer dialogue.
2. Ordinarily require four characters, including at least two different characters outside a list of frequent particles, pronouns and verbs. Allow three for a repeated expression. Two can qualify for a matching form of direct address, a possible named speaker before a quoted turn or a known term. Terms can come from the case or the [prior usage test](CONTEXT.md#interpreting-prior_terms).
3. Start with the matching length. Add four for a term or speech cue, three for repetition in the focus or across distinct earlier paragraphs, and three for a paragraph with a quotation. Rank paragraphs by the best match, preferring later paragraphs on ties. Use the strongest uncovered match and skip a paragraph if all its matches already appeared in a selected excerpt.
4. Give at most eight extracts in rank order with local indices starting at one. The additional `echoes` field costs at most 2,400 characters including compact JSON punctuation, phrase labels, escaping and any English companions. The separate `--budget` governs [ordinary scene context](CONTEXT.md).

### When to show English

Use the repeated bilingual terms from the original chapter pair and original focus. A paragraph needs at least two such terms. Their Chinese spans must be disjoint and the complete combination must identify a unique paragraph on each side. English names must match complete titles, and the two paragraphs must agree on whether a quotation is present. A paragraph number alone never selects English. If a match fails, exceeds 360 English characters or would break the total budget, keep only the Chinese. Every English companion is labeled `tentative_english`.

These rules can miss paraphrases, fragmented names and scenes split across paragraphs. Two names can also coincide in unrelated lines. The brief warns that English may be misaligned. Never import events or reveal information early. Each proposed repair needs an exact cue inside the current Chinese focus and must preserve protected wording, quotation marks and paragraph layout.

## Inspect and replay

The private `echoes.jsonl` has one row per case. It binds the input, working draft and predecessor by digest, with `previous` null when absent. It records the exact extracts, one-based original paragraph locations and added character count. `excluded` partitions omitted source paragraphs by length, duplication, lack of a match, weak evidence, previously covered phrases, count limit or budget. `omitted_english` counts source-only extracts by insufficient anchors, length or budget. The model sees the selected extracts without original positions or these diagnostics.

`recall/` contains the single editing phase with its plan, usage and [receipts](../literary-revision/INFERENCE.md). Run the identical command to replay a completed phase. A changed retrieval manifest or missing receipt in a completed phase stops replay. Inspect `proposals.jsonl` for the new evidence and withheld suggestions. Retrieval counts alone say nothing about whether a change helped.
