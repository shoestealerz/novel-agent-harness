# Exact phrase substitutions

[P7af](DESIGN.md) tests whether small changes can improve literary rhythm and diction while retaining the claims of a source-grounded English draft. The editor reads the Chinese focus, neighboring context, earlier English, numbered working text and eligible terms. The prompt asks for only those phrases that earn a change and an exact source cue for each. It includes no earlier judgments or stage labels.

Use the original aligned cases and their matching direct proposals. Keep files in a private directory outside Git.

```sh
python3.11 -B splice.py \
  --cases "$run/cases.jsonl" \
  --direct "$run/direct/proposals.jsonl" \
  --out "$run/splice" --batch 4 --effort high
```

The Python entry point is `process(cases, args, runner=None)`. The method validates the upstream draft, including method, IDs, digest, paragraph map, change counts and status. One request per batch uses the shared [receipt and retry rules](INFERENCE.md). Include the direct editing stage when comparing total costs.

## How changes are applied

Each answer identifies a local paragraph number, a literal `before` string, its `after` replacement and a `cue` copied from one Chinese focus paragraph. A cue in a neighboring paragraph is insufficient. Matching text establishes a location in the Chinese. A reader still needs to verify that the proposed wording preserves its meaning.

- The editor may suggest up to three changes per paragraph. Over that limit, the entire group is withheld. Each side is limited to 12 words and 96 characters. Both sides must be nonblank with no outer whitespace, control characters or embedded line breaks.
- The old phrase must appear exactly once in the untouched working paragraph. It cannot split a word. All sides of an overlap among eligible changes are withheld. The remaining spans may cover at most half the paragraph's words. Hyphenated words and contractions count as one.
- Quotation marks are excluded from substitutions. Interior apostrophes are allowed. The editor applies accepted spans from the highest original offset to the lowest so replacement text cannot become a new target.
- The working copy's expression locks include recognized multiword names, eligible glossary forms and capitalized words except common sentence openers. If the assembled paragraph reduces the count of a locked expression, its whole set of remaining changes is withheld. This conservative rule can protect ordinary capitalized words or withhold an unrelated improvement. It can miss lowercase names and does not resolve referents.

The private `proposals.jsonl` uses method `splice`. The `changed` count is relative to the earlier English. Accepted `evidence` records and `withheld` suggestions identify the one-based chapter paragraph. Accepted offsets are zero-based Python character positions in the working paragraph, with the end excluded. An invalid paragraph number invalidates the passage, following the standard original-text fallback. Missing, duplicate or foreign answer IDs stop the trial. Run `python3.11 -B -m unittest test_splice` for synthetic checks.
