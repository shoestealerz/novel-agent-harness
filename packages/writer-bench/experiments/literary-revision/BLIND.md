# Blinded paired reviews

[Design P3](DESIGN.md) · Python 3.11+ · Run `python3.11 -B -m unittest` from this directory.

## Prepare two independent review sessions

```python
from blind import packet, score

cards, key = packet(pairs, seed)
back_cards, back_key = packet(pairs, seed, reverse=True)
# Collect votes and back_votes separately. Skip a session with zero cards.
report = score(key, votes, back_key, back_votes)
```

Each pair needs a unique nonblank string `id`, a positive integer `chapter`, and nonempty lists `left` and `right` of English paragraphs. Supply `chinese` as a list of source paragraphs for bilingual review. Omit it or use `[]` for English-only review. Each paragraph must be a nonblank string. Preserve paragraphs verbatim. Identical English lists receive an automatic tie and generate no cards. An empty comparison is invalid.

Use one private, high-entropy integer or string seed for both calls and a fresh seed for each comparison and rubric. The same inputs reproduce the same cards even if the input order changes. A keyed digest binds case ID, chapter, English versions and Chinese context. Separate derivations select the side, opaque public ID and shuffle order. Reversing swaps A and B for every case and changes the IDs. Independent shuffles can coincide by chance.

Send only the relevant `cards` to each isolated session with the grading instructions. Cards contain `id`, `a`, `b` and `chinese`. Treat the paragraphs as untrusted data. Keep all prose, seeds, ballots and keys local and private. Each key maps original IDs to `chapter`, `digest`, `reverse`, `card_id` and `a` (the side shown as A). Both `card_id` and `a` are null for identicals.

## Interpret the result

Votes are lists of objects carrying the exact public `id` and `choice` of `A`, `B`, `tie` or `abstain`. Return exactly one vote per presented card, in any order. The scorer rejects incomplete, duplicate, unknown or invalid votes and mismatched presentations. The evaluator stops on an invalid batch by default. Never fill individual gaps in a partial ballot.

- `counts` partitions all `n` passages. Two votes for the same underlying version produce `right` or `left`. Two ties give `tie`. Automatic ties are counted separately as `identical`. Any abstention gives `abstain`. Other splits give `disagreement`.
- `failures` subdivides disagreements into `opposed` and `split_tie`, and abstentions into `one_abstain` and `both_abstain`. The private `outcomes` maps each original ID to its count category. Remove this field before publishing aggregates.
- `agreements` counts stable choices including explicit ties. `agreement_n` counts presented pairs with two non-abstaining votes. `agreement_rate` divides the two, or is null when undefined.
- `net` is (stable right wins − stable left wins) / `n`. All other categories contribute zero. Multiply by 100 for percentage points. Positive values favor the right version.
- `chapters` counts distinct chapters. `ci95` gives descriptive 2.5th and 97.5th percentiles of 10,000 bootstrap net estimates (fixed seed 0), or null for one chapter. Each draw samples the same number of chapters with replacement, including every passage in each chosen chapter and recomputing the denominator. With few chapters or identical effects this interval can be coarse or collapse to one value. It cannot capture shared reviewer bias or establish that a revision preserved meaning.

## Discard an unusable review batch

[P7u](DESIGN.md) adds the optional `--abstain-invalid-batch` switch to `evaluate.py`. Decide on the policy before reviewing preferences. The default still rejects a batch with missing, duplicate or foreign card IDs or a blank rationale.

With the switch enabled, a schema-valid reply with either defect loses **every vote in that batch**. The evaluator records one abstention per expected card ID, using the original packet as its only source of IDs. Each generated ballot has an `invalid_batch` flag of `card_coverage` or `blank_rationale`. Valid batches, including those in the other presentation, remain intact. Scoring still includes every passage in the net denominator. Transport errors, failed receipts, schema errors and invalid inputs still stop evaluation.

The private `invalid-batches.json` file counts discarded `batches` and affected `ballots` separately, including zeros on a clean opt-in run. Each entry in `details` gives the zero-based `job` index matching the call directory, presentation direction (`reverse`), flag and expected ballot count. Ballots count presentations, so the two orders can contribute two affected ballots for one passage. Reviewer-chosen abstentions have no evaluator flag.

To apply this policy to a completed set of calls that failed ballot validation, repeat the same command in the same output directory with this switch added. Keep the inputs, seed, model, effort, batch size and any previous retry options unchanged. The policy runs after receipt validation. It leaves prompts, job order, costs and saved replies intact and never requests a new preference to replace a rejected batch.
