# Read the Chinese before drafting English

[D6d](DESIGN.md) tests whether an independent reading of the source can change how a translator hears a scene. Compare `counterdraft` with both `direct` and `fourth` on the same cases under the [comparison protocol](PROTOCOL.md).

Pass the unchanged original proposals from the [control run](BASELINE.md). Use the same private cases and corresponding paired chapter arrays. The command sends authorized text to signed-in Codex. Keep all output outside Git in a private directory dedicated to this method.

```sh
umask 077
python3.11 -B counterdraft.py --cases "$CASES" --chapters "$CHAPTERS" \
  --draft "$CONTROL/original/proposals.jsonl" --upstream original \
  --out "$OUT" --batch 2 --budget 3000 --workers 3
python3.11 -B -m unittest -v test_counterdraft
```

The method requires the `original` label and checks each English paragraph against its stored original before either request. It never requests another editor's proposal.

## Two requests per batch

1. **Read the scene.** Each card in `reading/` carries an opaque ID, the Chinese focus and Chinese neighbors. The reader writes up to six short Chinese observations about meaning, voice or ambiguity. Each cites a one-based focus paragraph and a verbatim phrase. Adjacent paragraphs help identify the situation and stay outside the observations.
2. **Write the scene.** Each card in `draft/` contains the accepted observations and [workshop evidence](WORKSHOP.md). The numbered copy supplies the original English once. The translator can reshape syntax and rhythm within each paragraph, distinguish speakers by social distance and timing, and recover precise actions or technical distinctions from the Chinese. Strong passages can stand. The translator checks the observations against the text before relying on them.

## Evidence and replay

`notes.jsonl` records accepted observations and rejected entries with their reasons under each opaque ID. A cue must contain a Han character and match within its cited focus paragraph, with at most 32 characters and no surrounding whitespace. Each observation may contain up to 80 characters and must include a Han character. ASCII letters and control characters below U+0020 fail the observation check. Only the first eligible observation for a given paragraph, cue and category reaches the drafter. If all observations are rejected, drafting still proceeds from the bilingual evidence. These checks locate the passage and filter malformed notes. They cannot establish that an interpretation is true.

The standard workshop checks govern `proposals.jsonl`. Unsupported corrections, quotation changes and lost protected expressions remain withheld. Invalid addresses, incomplete IDs or structurally invalid replacements stop publication. Both stages preserve their own immutable plans, receipts and usage. Keep both directories and the private notes file together. Resume with the same inputs and settings, allowing explicit retries only for recorded execution failures under the protocol.
