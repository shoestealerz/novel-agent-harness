# Improving translated fiction

This experiment studies revision of existing English fiction, especially Chinese xianxia. The proofreader proposes small corrections for review. It can leave a chapter alone, miss a real error or damage an established term. The strongest measured result concerns how well it repairs planted errors while preserving surrounding prose.

**[Read the results](RESULTS.md)** · **[Try the chapter editor](USAGE.md)** · **[See the frozen comparison](PREREGISTRATION.md)**

## Where to start

| Purpose | Guide |
| --- | --- |
| Improve an English chapter and read suggestions offline | [Chapter command](USAGE.md) and [comparison reader](reader/README.md) |
| Find literary and translation benchmarks | [Research on Chinese, Japanese and Korean translation and editing](LITERATURE.md) |
| Understand the harness choices | [Professional workflows, Codex, other open agents and translation tools](HARNESSES.md) |
| Review what changed between experiments | [Design and diff plan](DESIGN.md) and [development record](EXPERIMENTS.md) |
| Compare methods on the same model | [Control setup](BASELINES.md), [measurements](EVALUATION.md) and [frozen configuration](freeze.json) |
| Test a bilingual factual contrast | [Source-grounded passages](grounding/README.md) |
| Check benchmark transfer or reviewer bias | [Professional post-edits](transfer/README.md) and [DITING calibration](calibration/README.md) |

Only aggregate results and original synthetic examples are in this checkout. The EPUBs, extracted text, real tasks, proposals, reading copies, reviewer packets and model weights stay outside Git. The private samples are exhausted as a blind test. Use fresh books or untouched chapters for the next selection.

## Verify the reported numbers

Run the following from the repository root with Python 3.11+. No model or manuscripts are needed.

```sh
cd packages/writer-bench
study=experiments/translation-improvement
python3.11 -B "$study/results/check.py"
```

The check reconciles counts, categories, paired differences, resource limits and chapter totals and reads the registered numeric gates. Only the private receipts can establish that each actual input was matched across systems. The original checksums and records are needed to reproduce the bootstrap and inspect text.

## Exercise the pipeline

Use Node 22.18+ in the installed workspace. From `packages/writer-bench`, run the following offline smoke test on the eight original tasks. They are independent scenes. Add a synthetic chapter number to each in the private copy so the paired evaluator and reader can group them. Actual book tasks already have chapter metadata.

```sh
umask 077
private=$(mktemp -d)
study=experiments/translation-improvement
python3.11 -B - "$study/fixtures/smoke.jsonl" > "$private/demo.jsonl" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    for i, row in enumerate(map(json.loads, source), 1):
        row["metadata"] = dict(corpus="Demo", chapter=i, split="smoke", index=0, chunks=1, coverage="sample")
        print(json.dumps(row))
PY
NO_PROXY='127.0.0.1,[::1]' no_proxy='127.0.0.1,[::1]' node --experimental-strip-types src/translation/baseline-run.ts \
  --suite "$private/demo.jsonl" --strategy identity --out "$private/identity"
node --experimental-strip-types src/translation/evaluate.ts "$private/identity/records.jsonl"
```

For a paired run, start the [local server and export its settings](BASELINES.md#run-a-same-model-control). Set `model` to its actual revision. The following uses a fresh directory and the same synthetic inputs. Inspect both the returned text and the diagnostics.

```sh
for method in direct proofread
do
  NO_PROXY='127.0.0.1,[::1]' no_proxy='127.0.0.1,[::1]' node --experimental-strip-types src/translation/baseline-run.ts \
    --suite "$private/demo.jsonl" --strategy "$method" \
    --model-id "$model" --out "$private/$method"
done
node --experimental-strip-types src/translation/evaluate-paired.ts \
  "$private/direct/records.jsonl" "$private/proofread/records.jsonl"
python3.11 -B "$study/reader/reader.py" \
  "$private/identity/records.jsonl" "$private/direct/records.jsonl" \
  "$private/proofread/records.jsonl" --out "$private/review.html"
```

The smoke set tests the commands. To reproduce the book comparison with the same editions, follow [the import instructions](corpus/README.md), build natural windows and separate seeded copies as described in [the measurement protocol](EVALUATION.md), then follow the [registered execution order](PREREGISTRATION.md#execution-and-audit). Each run needs a distinct output directory. The runner verifies partial checkpoints before reuse. The trial uses greedy decoding. Different hardware, model builds and server behavior can still affect the answers.

## Aggregate files

- [paired.json](results/paired.json) contains the natural and seeded validation and final scores. Each pair compares `direct` with `proofread`. Positive differences favor the candidate for repair counts. Negative differences are preferable for collateral changes and preservation flags.
- [chapters.json](results/chapters.json) contains development (`full`), held-out (`whole`) and supplementary development line-edit (`style`) runs. The line-edit comparisons reuse the development direct outputs. Count those once. A seam is the boundary between two windows within a chapter. Either adjacent paragraph changing counts as touching the seam. If either window is unaligned, the seam is counted separately.
- [development.json](results/development.json) contains selected discovery and confirmation comparisons. Replays reuse generations and charge their measured cost. Do not sum them to estimate compute.
- [diagnostics.json](results/diagnostics.json) contains professional editing, reviewer, source-contrast and blinded fact-audit totals. The audit covers the direct editor only.

The filenames use `ri` for the English-only book and `ml` for the paired Chinese and English book. Input and output are token counts. Seconds sum the measured execution times of individual cells. Each study tool directory includes synthetic unit tests. Run `bun typecheck` and `bun run test` from this package for the TypeScript suite.
