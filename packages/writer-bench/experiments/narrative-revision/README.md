# Revising fiction against the Chinese source

**Use the six-stage editor (`fourth`) as the current baseline for review.** The `proofread` challenger had strong results on the qualification set. Its [independent comparison](RESULTS.md) stopped before all required checks. It remains an experimental choice. Keep a person in charge of the final text.

Both versions start with a draft English translation. The extra passes work on voice, cadence and image continuity, check altered details against the whole Chinese chapter, and let a bilingual reader veto the final English line edits. The [recipe guide](PIPELINE.md) gives exact stages, settings and costs to consider. Repeated calls can be expensive.

## Review one chapter

Online processing sends current and any preceding text to signed-in Codex. Only use text you are authorized to send. Keep all files outside Git. Use UTF-8 with one paragraph per nonblank line. From `packages/writer-bench`, set `EN`, `ZH` and `OUT` to the two chapter files and a new private directory.

```sh
umask 077
bun run --silent narrative --input "$EN" --source "$ZH" \
  --method fourth --out "$OUT" --audit --coverage
```

Open the relative `review` page printed on the last line. The `proof` is a proposal. Source files stay untouched. For preceding context, supply both `--previous-input` and `--previous-source` from the start. For replay use `--offline`. See [setup and usage](USAGE.md) for model requirements, output paths, attempts and privacy.

- The [reading desk](DESK.md) compares the original, six-stage and proposed English against the Chinese. Choose wording paragraph by paragraph. Read the continuous result before exporting.
- The [continuity review](CONTINUITY-REVIEW.md) checks references across passages and the preceding chapter. Whole-chapter checks can catch problems missed by local votes.
- The [repair companion](REPAIR-CHAPTER.md) can examine either end of a connection. It accepts saved choices from the corresponding continuity report. Every suggested change starts off.
- The [human panel](PANEL.md) hides method labels and asks for a prose decision before showing the source. It collects no ratings automatically.

## Evidence

| Question | Where to look |
| --- | --- |
| Which method is supported? | [Current result](RESULTS.md), [frozen criteria](PREREGISTRATION.md) and [public decision check](DECISION.md) |
| How was it chosen? | [Fifteen development approaches](DEVELOPMENT.md), [three finalists](QUALIFICATION.md) and [effect of the last veto](ABLATION-RESULTS.md) |
| What changes in complete chapters? | [Operational checks](OPERATIONS.md), [uninterrupted readings](READINGS.md), [omissions](COVERAGE-TEST.md), [broken connections](REFERENCE-RESULTS.md) and [optional repairs](REPAIR-RESULTS.md) |
| How independent are the tests? | [External translation criteria](EXTERNAL-RESULTS.md), [professional error labels](CALIBRATION-RESULTS.md), [human writing preferences](ENGLISH-RESULTS.md) and [corpus limits](EVIDENCE.md) |
| How can I audit a run? | [Pairing and exclusions](PAIRING.md), [attempts](RECORDS.md), [source replay](AUDIT-PROOF.md), [accounting](ACCOUNTING.md) and [design](DESIGN.md) |

The novel comparisons use model judgments of privately supplied *Mirror Legacy* editions. They cannot establish the preferences of human readers or transfer to other books and languages. No paired Chinese result is claimed for *Reverend Insanity*. The public records contain aggregate outcomes, hashes and original test fixtures. Reproducing the private scores requires authorized inputs and saved receipts.

## Verify locally

From this experiment directory, run `python3.11 -B -m unittest` for synthetic tests and `python3.11 -B decision.py` for the qualification ranking. The chapter commands use Python 3.11 and the [earlier runner](../literary-revision/INFERENCE.md). New replayable artifacts sit beside that earlier study. Only a complete confirmation file can be passed to the decision command.
