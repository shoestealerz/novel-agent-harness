# Selecting a complete passage

[D6u](DESIGN.md) chooses among three completed readings of the same passage. Run from this directory with authorized inputs and an owner-only output directory outside Git. This command sends anonymous text to the signed-in model runner. It uses one passage per request at high effort.

```sh
umask 077
python3.11 -B council.py --cases "$d/cases.jsonl" --chapters "$chapters" \
  --draft "$d/fourth/proposals.jsonl" --upstream fourth \
  --one "$d/reprise/proposals.jsonl" --two "$d/witness/proposals.jsonl" \
  --out "$d/council"
```

## Independent readings

Validate all three methods, case digests, paragraph maps and [chapter evidence](CHAPTER-VOTE.md). Deduplicate identical paragraph arrays within each passage, retaining all origins. If all three agree, keep the incumbent without a call.

Two English readers see the competing passages with their common English neighbors. Mask embedded Han characters in these views. Reverse the first random display order for the second session. A bilingual reader gets a separate draw, the complete Chinese chapter with the focus identified, and the English readings and neighbors. All sessions have independent opaque IDs. No prior grades, method names, other readers' responses or editorial notes enter the requests.

Each reader ranks every distinct text from 1 (best), allowing ties without gaps. The bilingual reader also cites the Chinese focus at every disputed paragraph for every reading. For each distinct problem it marks a local number, a source cue and the severity for each reading. Missing, duplicate or foreign addresses and invalid ranks stop the run.

## Deterministic choice

1. Keep `fourth` eligible throughout. **A worse mean English rank than the incumbent rules out a challenger**, even when the challenger improves the source reading. A worse source rank also rules it out, even if both English readers prefer it.
2. Compare each problem separately, from clear through minor, material and critical. Veto any new or more severe problem. A repair elsewhere cannot offset it. Veto a comparison if either side is uncertain about that problem or its cue lacks literal lexical support in the Chinese focus.
3. Among eligible readings minimize the sum of the two English ranks, equivalent to minimizing their mean. Break a tie with the better source rank, then prefer the incumbent if still tied. If two challengers tie ahead of the incumbent, take the lexicographically smaller SHA-256 digest of the complete paragraph array. If every challenger is vetoed, keep the incumbent.
4. Test every changed paragraph of the selected text with its own focus cue through the [workshop safeguards](WORKSHOP.md). One withheld change or any mismatch with the selected complete text restores **the whole incumbent passage**. There is no second selection, merging or rewriting. The proposal's change count compares against the original translation.

## Private replay

Keep `draw.json`, `bindings.jsonl`, `decisions.jsonl`, `proposals.jsonl` and any active `forward/`, `reverse/` and `check/` directories together. The draw binds the inputs and seed. Bindings record the distinct text hashes, methods sharing each text, opaque labels and presentation orders. Decisions retain the raw rankings, problem assessments, vetoes, tentative selection, any withheld edits and the final winning origins. Candidate indices start at zero for the incumbent. Count a passage only once even if several methods supplied the winning text.

Replay with the same inputs, output path and settings. Preserve the [original receipts](../literary-revision/INFERENCE.md). Use `python3.11 -B -m unittest test_council` for offline synthetic verification. The rankings are part of editing and cannot establish an independent preference result.
