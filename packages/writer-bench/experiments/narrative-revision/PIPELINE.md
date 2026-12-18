# Run or replay an editing recipe

[D7b](DESIGN.md) combines the [six control passes](BASELINE.md) and the [contextual editors](WORKSHOP.md). It accepts aligned passages or the complete chapter from [intake](INTAKE.md). It reads the original text and named proposals only. Reviews, votes from later evaluations and scores never enter an editing prompt.

## Choose a method

Every recipe starts with the original English, then runs direct, line, refine, repeat, third and fourth in that order. These six passes use high effort and batches of up to four passages. Choose `fourth` to stop there. Other stages use the 3,000-character workshop context budget. Each required editor runs once, even when two branches need the same proposal.

| Method | Reads | Batch | Effort |
| --- | --- | ---: | --- |
| [folio](FOLIO.md) | fourth | 1 | xhigh |
| [temper](TEMPER.md) | fourth | 1 | max |
| [reprise](REPRISE.md) | folio and fourth | 1 | xhigh |
| [witness](WITNESS.md) | folio and fourth | 2 | high |
| [sift](SIFT.md) | fourth and reprise | 2 | high |
| [council](COUNCIL.md) | fourth, reprise and witness | 1 | high |
| [proofread](PROOFREAD.md) | reprise | 1 | xhigh |
| [inflect](INFLECT.md) | witness and reprise | 1 | xhigh |

## Run privately

Use an owner-only directory outside Git, free of links and special files. The first command can send manuscript text and context to the [signed-in model runner](../literary-revision/INFERENCE.md) and incur costs. The second verifies an existing run without making model calls.

```sh
umask 077
python3.11 -B pipeline.py --cases "$OUT/cases.jsonl" --chapters "$OUT/chapters.jsonl" \
  --method reprise --out "$OUT"
python3.11 -B pipeline.py --cases "$OUT/cases.jsonl" --chapters "$OUT/chapters.jsonl" \
  --method reprise --out "$OUT" --offline
```

The defaults are `--model gpt-6.3-astra`, `--workers 3` and `--retry-failed 0`. Use the exact model and inputs of the original run. For a study with separate case and chapter files, pass those private files instead. The case windows, neighboring English, source slices and boundary cues must match the edition. The root keeps `cases.jsonl` and each stage publishes its own `proposals.jsonl`. Existing intake files must agree.

## Verify or resume

The pipeline locks the output directory while it works. It binds the case and chapter digests and model in `pipeline/inputs.json`. On success, `pipeline/<method>.json` records those identities, the ordered settings and a digest of each stage's JSON records, including model attempts. Keep the entire directory private. Retain the original chapter file when supplied separately.

A completed standalone run can be verified in place. Replay rebuilds the stages in a temporary directory from the saved draws and [attempt receipts](RECORDS.md). It checks the exact request hashes, usage and reproduced results. A successful first replay adds the pipeline records. It leaves the original stage files untouched. Missing or changed evidence stops verification. Restore the intact run before trying again.

To continue an interrupted run, repeat the online command. For a recorded failure, inspect the private receipts and explicitly allow up to four retries per request with `--retry-failed`. Keep the same limit while resuming unfinished work. Completed stages replay any successful retry history automatically. A new method can reuse verified dependencies under the same root. Use a fresh directory for different inputs or a different model.

## Python interface

`pipeline.METHODS` lists the targets. `pipeline.plan(method)` returns the ordered labels starting with `original`. `pipeline.run(args, runner=None)` returns final proposal rows in case order. Use the namespace from `pipeline.parser().parse_args(...)`, with paths for `cases`, `chapters` and `out`. An injected runner receives the same request as the frozen runner. Replay requires its original receipt format. Run `python3.11 -B -m unittest test_pipeline` for synthetic tests.
