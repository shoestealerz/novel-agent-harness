# Ordered chapter matches across editions

Use after [separate extraction](EDITIONS.md) and [edge matching](LOCATE.md). This step requires three successive chapter pairs. Both English and Chinese numbers must advance by one at each step. The first pair supplies earlier context. The other two are the operational candidates.

```sh
umask 077
python3.11 -B correspondence.py --english "$data/english.jsonl" --chinese "$data/chinese.jsonl" \
  --matches "$first/matches.jsonl" --matches "$second/matches.jsonl" --out "$private/sequences"
```

Specify blocks in order, without skipping a number. Each input block needs its adjacent `search.json`. The command checks the digests of the complete edition records, search settings, input identities, exact matches at each edge and uniqueness within the original search radius. A gap interrupts a sequence. A reversal, duplicate source, inconsistent cue, changed file or partial block stops the command. A match in a book with repeating chapter beginnings can still be wrong.

The private `selection.json` stores candidate starting numbers in order. Each pair of plain text files uses the English number in both filenames. Consult the original private match rows to recover the Chinese chapter number. Each paragraph is preserved as one line separated by a blank line. Run [intake](INTAKE.md) on every candidate including its predecessor, and inspect the full mapping for omissions and duplicate content before editing. An endpoint match alone is insufficient. Store each intake in its own private output directory and keep failed attempts.
