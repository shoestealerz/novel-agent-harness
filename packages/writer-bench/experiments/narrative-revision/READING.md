# What can a reader recover from the English?

[D8b](DESIGN.md#independent-readings-and-tests-beyond-isolated-comparisons) asks whether an isolated English passage conveys a few details and uncertainties identified in the Chinese. A reader can recover a false proposition by recognizing that the passage rules it out. A reader can also recover the source's uncertainty by leaving a question open.

## Run a comparison

Use authorized [aligned cases and paired chapters](INTAKE.md) and two complete proposal files. Give the incumbent as `--left` and the candidate as `--right`. Both methods must have distinct labels. Files must be owner-only regular files outside Git. Choose a fresh, dedicated output directory outside Git. The online command sends passages through the [isolated model runner](../literary-revision/INFERENCE.md).

```sh
umask 077
python3.11 -B reading.py --cases "$CASES" --chapters "$CHAPTERS" \
  --left "$LEFT" --right "$RIGHT" --out "$OUT"
python3.11 -B reading.py --cases "$CASES" --chapters "$CHAPTERS" \
  --left "$LEFT" --right "$RIGHT" --out "$OUT" --offline
```

The defaults are `--model gpt-6.3-astra --effort high --workers 3 --retry-failed 0`. Use the original model and effort for replay. The script matches proposals by ID, checks their case digests, paragraph layout and completion, and verifies the original English and Chinese focus against the chapter. Alignments must be clear or partial. Each current chapter can have up to 40,000 Chinese text characters.

## How the readings are isolated

1. A source reader sees a full Chinese chapter with one marked focus. It proposes zero to three independent English statements about that focus. Categories are `role`, `term`, `modality`, `quantity`, `implication` and `event`. The reader labels each statement `entailed`, `contradicted` or `unknown` and copies a cue from the focus.
2. A second reader sees the same Chinese and just the proposed statements with fresh IDs. Both source readers must agree and give literal cues, even for an open question. Each cue must occur within one focus paragraph and contain a letter or number. A statement must be printable, contain an English letter, have no Han characters and fit within 240 characters. Repetitions after case folding and whitespace normalization are excluded together.
3. A separate reader sees the agreed statements and the English focus from one version in isolation. The two versions get the same questions in the same order, with independent opaque IDs. Runs of Han characters within English are hidden as `[…]`. Identical visible inputs within a passage share a single reading. Passages with no eligible statements need no English call.

Each stage uses fresh opaque IDs and treats the text as untrusted. Missing, duplicated or foreign answer IDs stop the run. Only statement text crosses from the first reader to the other readers. Earlier labels, categories, editorial metadata and competing versions stay hidden.

## Read the counts

`summary.json` and the command output contain counts only. `passages` includes every case. `empty` counts passages without proposals. `skipped` includes these and all others with no eligible statement. The rest are `scored_passages`. `identical` counts exact input matches across all passages before masking. `english_calls` counts distinct English requests across scored passages, excluding retries.

`proposed` counts all statements. `unresolved` counts excluded statements once each. The reasons `disagreement`, `invalid_source` and `invalid_statement` can overlap. The remaining `agreed` statements are the shared denominator. Zero agreed statements leaves the comparison unscored.

For each side, `confusion` has the agreed source label on rows and the English label on columns. Each definite English answer needs a verbatim phrase within one paragraph, preserving case, word boundaries and punctuation. An unknown answer may omit the cue. Any supplied cue must contain a letter or number and avoid hidden text. Missing required cues and failed matches count separately in `missing_support` and `invalid_support`. Both enter the `invalid` column and count as incorrect, even when the submitted label matches.

| Paired result | Left correct | Right correct |
| --- | --- | --- |
| retained | yes | yes |
| recovered | no | yes |
| lost | yes | no |
| missed | no | no |

These four counts sum to `agreed`. Each category repeats the claim counts, paired results and confusion tables. Its passage counts cover distinct passages with a proposed or scored claim in that category. A passage can contribute to several categories.

## Private evidence and limits

Keep every file private. `bindings.json` fixes the random seed, input digests and model settings. `claims.jsonl` preserves proposals. `inventory.jsonl` adds both source readings and exclusions. `readings.jsonl` adds both English decisions and support checks. Each used stage (`claims`, `verify`, `english`) keeps its request plan, receipts and usage.

Repeat the command to resume interrupted work. Permit up to four retries of previously recorded failures with `--retry-failed N`. A completed stage is read from receipts. `--offline` requires a finished run, checks [private receipts and usage](RECORDS.md), reconstructs every request including saved retries, and compares the derived records without writing or invoking a model. Changed inputs or damaged records stop replay. Preserve the run for inspection.

The question writer can miss important details or suggest an answer through wording. Shared model biases can survive a second reading. A literal match locates text but cannot establish that the phrase proves the judgment. Passage boundaries and partial alignments can hide context available to a reader of the full novel. These counts describe recoverability for the chosen statements only. They do not measure human preference or decide which editor qualifies.

Run `python3.11 -B -m unittest -v test_reading` here for synthetic transcript and replay tests.
