# Align a complete bilingual chapter

[D5f](DESIGN.md) prepares one complete English chapter against its Chinese source. It makes one alignment request through the [signed-in runner](../literary-revision/INFERENCE.md). Use only authorized plain text. The tool leaves the input files unchanged and makes no edits to the translation.

Supply separate UTF-8 files. Each nonblank line is a paragraph. The [layout reader](../literary-revision/chapter.py) accepts an initial BOM and conventional line endings. It strips outer line whitespace for alignment. The original bytes, including indentation, blank lines and line endings, remain bound to the run. Each Chinese chapter may contain up to 40,000 characters summed over its paragraph strings.

```sh
umask 077
python3.11 -B intake.py --input "$EN" --source "$ZH" \
  --previous-input "$PREV_EN" --previous-source "$PREV_ZH" --out "$OUT"
python3.11 -B -m unittest -v test_intake
```

Omit both previous-file flags when no preceding pair is available. With a preceding pair the previous chapter is numbered 1 and the current chapter 2. Otherwise the current chapter is numbered 1. The preceding pair stays local during intake and is available to later editors as context. Only the current chapter enters the alignment request.

## Inspect the evidence

1. Open `alignment/review.html` locally. Compare the numbered English windows with the complete Chinese source. Every English paragraph must occur exactly once in order. Chinese paragraph numbers are independent.
2. Check partial alignments, repeated Chinese paragraphs and uncovered paragraphs in `alignment/coverage.json`. It gives counts and one-based Chinese indices for the accepted ranges. Adjacent windows can share a source paragraph. Gaps can indicate an omission. Neither condition causes the tool to infer extra text or move a boundary.
3. A missing, duplicate or foreign ID, uncertain correspondence, out-of-range interval, unsupported endpoint cue or backward movement of either Chinese endpoint rejects the alignment. The page and coverage record show the reasons and the affected English windows. Keep the response and receipts. Check the source pairing before proceeding.

`chapters.jsonl` contains the paired paragraph arrays in chapter order. Only successful intake publishes `cases.jsonl`, covering the current English chapter with the existing full-window rule, literal Chinese anchors and up to two neighboring paragraphs per side. A valid anchor locates a boundary. It cannot establish that the whole passage corresponds.

## Resume safely

Start with an empty owner-only directory outside Git. A matching `intake.json` permits later workflow files alongside intake outputs. Keep the tree free of links and special files. The manifest binds model, effort and SHA-256 digests for each file role. The default model is GPT-6.3 Astra at high effort. Input bytes are checked again before cases are published. A concurrent invocation waits for the same private directory lock.

Repeat the same command to recover an interrupted review or reuse the alignment. The `alignment/` directory holds the request plan, raw response, usage and call receipts. A recorded execution failure may be retried explicitly under the [retry protocol](PROTOCOL.md#measurement). Retain the retry limit on subsequent replays. A rejected completed alignment is final for those inputs. Missing or inconsistent receipts stop replay. Preserve the original run when resolving a changed input or damaged record.

Python callers use `prepare(args, runner=None)` to obtain `(chapters, cases)` as lists. An injected runner without CLI receipts has its result stored separately for replay with an injected runner. The command-line path requires the normal CLI receipts.
