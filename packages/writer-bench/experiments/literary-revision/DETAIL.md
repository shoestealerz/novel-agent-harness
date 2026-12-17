# Recover images before the final line edit

[P7aa](DESIGN.md#p7z-composition-after-the-higher-effort-test) changes the order of two existing passes. First, the [imagery prompt](TEXTURE.md) looks for lost physical detail, rhetorical turns and register in the [anchored copy](ANCHORED.md). Then the [finishing prompt](FINISH.md) reads that version for cadence and diction. Keeping both prompts intact lets us test this order independently of prompt changes.

## Run

Use the same aligned cases and an owner-only directory outside Git. Each invocation takes exactly one proposal path and writes its own `proposals.jsonl`, call receipts and usage summary.

```sh
umask 077
python3.11 -B detail.py --cases "$d/cases.jsonl" --anchored "$d/anchored/proposals.jsonl" \
  --out "$d/detail" --batch 4 --effort high
python3.11 -B detail.py --cases "$d/cases.jsonl" --detail "$d/detail/proposals.jsonl" \
  --out "$d/refinish" --batch 4 --effort xhigh
```

The effort values shown are the defaults. Each stage accepts a separate override, worker count and [retry setting](INFERENCE.md). Resume a stage with the original inputs and options in that stage's directory. In Python use `process(cases, args, runner=None)` for `detail` and `refinish(cases, args, runner=None)` for `refinish`. Run `python3.11 -B -m unittest test_detail` for synthetic tests.

## Interpret the output

The loader checks case coverage, input digests, actual upstream method, edit status, changed counts and paragraph structure before preparing a working copy. An invalid first pass cannot feed the second. Both stages use the same expression, quotation and verbatim Chinese cue checks as the finishing pass. Prior review notes and rejected suggestions stay out of the editing prompts.

Inspect both sets of private `withheld` and `evidence` entries. Each records only its own pass. Changed counts compare the assembled text to the original English. Compare both versions with Chinese to see whether the final line edit preserved the recovered detail. For total cost include the economy and anchored prerequisites once alongside these two stages.
