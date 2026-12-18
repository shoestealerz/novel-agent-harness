# Review a bilingual chapter

The [D7e workflow](DESIGN.md) produces a formatted English proof and a portable [reading desk](DESK.md). It leaves both source files untouched. A reader can compare each paragraph with the original translation, the six-pass editor and the selected proposal, then download a personal reading copy.

**Online mode sends manuscript text to GPT-6.3 Astra through the [signed-in runner](../literary-revision/INFERENCE.md) and may incur charges.** Only process text you are authorized to send. The optional checks make additional requests. Use `--offline` to forbid all remote calls.

## Prepare the files

From `packages/writer-bench`, use Bun and Python 3.11. Supply separate UTF-8 plain-text files. Each nonblank line is one paragraph. A Chinese chapter can contain up to 40,000 characters across those paragraphs. Set `EN` and `ZH` to the current pair and `OUT` to a new or empty owner-only directory. Keep the files and output outside Git and free of links. Use `--silent` with Bun to suppress its built-in echo of command arguments, which may include private paths.

```sh
umask 077
bun run --silent narrative --input "$EN" --source "$ZH" \
  --method fourth --out "$OUT"
```

Choose a [recipe](PIPELINE.md) explicitly. `fourth` runs the six editing passes. Other choices build on them. To include preceding context, supply both `--previous-input "$PREV_EN"` and `--previous-source "$PREV_ZH"` from the first run onward. The preceding pair can provide terminology evidence. Only the current chapter is edited.

## Add checks

This example selects `folio` with both checks. Keeping the same input pair and directory reuses verified work.

```sh
bun run --silent narrative --input "$EN" --source "$ZH" \
  --method folio --out "$OUT" --audit --coverage --workers 3
```

- `--audit` screens the proposal against the supplied English using the aligned Chinese. It also [checks changes](CHANGE-AUDIT.md) from `fourth` against the complete Chinese chapter when a different method is selected. The two checks use batch limits of five and one respectively. Identical passages skip the change comparison.
- `--coverage` asks two readers to [locate each Chinese paragraph](COVERAGE-MAP.md) in the proposed chapter. Agreement on an omission and its location can lead to a [separately verified suggestion](SUPPLEMENT.md). The proof never includes these suggestions. The desk lets you select them explicitly.
- `--workers` limits concurrent requests within a stage and defaults to three. The alignment and optional checks use high effort. Each editing pass has its own fixed settings.

## Read the results

The last output line is a JSON summary. Open the relative `review` file locally. Inspect the Chinese alongside changed passages and follow the flags before deciding which wording to keep. The relative `proof` file is the entire proposed English with its original BOM, spacing, blank lines and line endings preserved. The reading desk exports selections separately. Keep all copies, receipts and browser downloads private.

The full example writes `exports/folio-audit-coverage/review.html` and `exports/folio-audit-coverage/proposed.txt`. Each method and combination of checks has its own folder and immutable manifest. The [alignment report](INTAKE.md) is in `alignment/review.html`. Optional records live under `checks/<method>/`.

- `calls`, token counts and seconds cover all [recorded attempts](RECORDS.md) in the run directory, including other methods. `prior_calls` counts existing attempts at startup. `new_calls` counts the difference. `failed_attempts`, `retries` and `unknown_usage` distinguish failures with incomplete billing information. Avoid running concurrent commands in the same directory when attributing cost.
- `duplicated` and `uncovered` count Chinese paragraphs in multiple alignment ranges or none. These are clues to inspect boundaries. `omitted`, `partial` and `uncertain` come from the independent coverage readings. `proposed` and `withheld_supplements` count groups of possible missing paragraphs.
- `changed` counts English paragraphs differing from the supplied translation. `withheld` counts edits held by the selected editor. `unresolved` sums unresolved passage reviews across both audits, so a passage may count twice. `introduced` and `change_introduced` count confirmed material or critical issues relative to the supplied English and the six-pass version respectively. Check the `audit`, `change` and `coverage` indicators before interpreting a zero.

## Replay or resume

```sh
bun run --silent narrative --input "$EN" --source "$ZH" \
  --method folio --out "$OUT" --audit --coverage --offline
```

Offline replay verifies completed alignment, editing and requested checks from their receipts. It can publish a missing reading copy from verified results. If a requested stage is incomplete, restore the original records or select an already completed combination. A changed input, asset or earlier proposal stops the run. Keep all existing records. Use a new output directory for a different input edition.

To continue unfinished work online, repeat the original command. For a recorded request failure, inspect the private receipts and explicitly allow a retry with `--retry-failed 1`. The default is zero and the maximum is four. Retain the same limit while resuming unfinished stages. A rejected alignment requires manual review of the pairing and boundary cues before any new run.

Python callers can pass `revise_chapter.parser().parse_args([...])` to `revise_chapter.process(args)` for the summary. Run the synthetic tests from this study directory with `python3.11 -B -m unittest test_revise_chapter`.
