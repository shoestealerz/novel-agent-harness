# Transfer to general Chinese → English post-editing

[D6a](../DESIGN.md) asks how an editor configured for fiction behaves on a different domain. Use the published top WMT draft, its first professional post-edit and draft error annotations from [Liu et al., WMT 2024](https://aclanthology.org/2024.wmt-1.110/). The [public data audit](../LITERATURE.md#public-data-audit-before-a-model-run) establishes the join and explains why identical outputs sometimes receive different ratings.

This is a local diagnostic. The published translations are independent of our private books. A model may have seen this public material before. No official WMT ranking or general literary conclusion follows from this run.

## Reproduce the suite and identity control

Run from `packages/writer-bench` with Python 3.11 and the [local benchmark prerequisites](../BASELINES.md). Download the original ZIP from the [authors' release](https://github.com/google-research/google-research/blob/master/collaborative_tr_collection/README.md). Set `archive` to the ZIP path and `lab` to an existing private directory outside Git. The preparer reads only the pinned release and refuses to overwrite an output directory.

```sh
umask 077
tool=experiments/translation-improvement/transfer
data="$lab/transfer"
python3.11 -B "$tool/test_wmt.py"
python3.11 -B "$tool/wmt.py" prepare --archive "$archive" --out "$data"
node --experimental-strip-types src/translation/baseline-run.ts \
  --suite "$data/tasks.jsonl" --strategy identity --out "$data/identity"
python3.11 -B "$tool/wmt.py" analyze --data "$data" \
  --records "$data/identity/records.jsonl" > "$data/identity-summary.json"
```

For a direct edit, follow the [same-model instructions](../BASELINES.md#run-a-same-model-control) with `--suite "$data/tasks.jsonl"` and a fresh run directory. Pass its merged `records.jsonl` to `analyze` with the same `--data`. Only `tasks.jsonl` belongs in the benchmark runner. Keep the private `key.json`, `manifest.json` and all records out of model inputs and Git. Use the same model, decoding and wrapper across editing methods. The task requests a general line edit. The shared direct wrapper retains its literary persona and describes the Chinese evidence as a chapter even though the input is a single segment.

## Selection, frozen before model generation

1. Read the Chinese source, English `ref-best-wmt` draft and English `ref-best-wmt-edited` as parallel lines. Join `best_wmt_mt` ratings by document and one-based within-document position. Ignore attention checks. Source issues stay in a separate count. Check source agreement without whitespace or annotation tags. Check draft agreement allowing for TSV quotation and spacing differences.
2. From 1,175 reviewed positions, require a source with a Han character, a draft with a Latin letter and 6–80 whitespace-delimited words, and a nonempty professional edit. Group by whether the professional changed the draft after edge trimming. Ignore model outputs and error severity when selecting.
3. Select 40 user reviews, 16 news segments and four manual segments **per group**. Draw from the scarcer unchanged group first. Order documents by a versioned SHA-256 digest and select the first eligible documents. Within each one choose the eligible segment with the smallest separate digest. Exclude each used document from further draws. Sort by opaque task ID, using a third digest. Document cluster numbers are one-based ranks among all release document identifiers sorted lexically.
4. Each task offers a single editable English paragraph and a single read-only `source-zh` dependency. The separate key holds the editorial reference, location, domain and MQM annotations. Exact agreement in the unchanged group is intentional.

The sample has **120 unique documents**. Treat each stratum separately. The equal split overrepresents unchanged drafts relative to their share in the release. Overall results describe this mix. They cannot estimate a natural edit rate. Some segments require more context than the editor receives. Escalate ambiguous cases for review.

| Artifact | SHA-256 |
| --- | --- |
| Original archive | `f990cf9938dcaef1d96f3b027ca43f6fbdaf75205b4a79328aac4e71e74312a8` |
| Tasks | `bbddc68d2d1d791f90e16728a50aa7ab1353a1389424234462150998dc46e5d0` |
| Evaluation key | `16c7a19d4981bd12030cf35ea1c42bc5be2f076bd3f93ac81ac82b39806d6580` |

## Read the report

`analyze` checks the suite and key digests, exact task bodies, single target, trial zero, response IDs and full membership. It accepts any row order. Each group reports scheduled and scored cases. Execution errors, incomplete outputs and multiple paragraphs stay in the denominator and receive separate counts. Text comparisons use only scored responses. A returned copy with explicit status `fallback` counts as both a fallback and unchanged.

- **Professional agreement.** In `changed`, `exactProfessional` counts exact matches to the post-edit. In `kept`, `unchanged` measures retention of controls. An equally good independent rendering may score differently. In this sample, 36 of 60 retained professional drafts carry at least one target-error annotation.
- **Distance.** Use case-sensitive Levenshtein distance over word and punctuation tokens, ignoring whitespace. `draftDistance` and `outputDistance` sum distances to the professional version. `meanDistanceReduction` is the sum of draft distances minus the sum of output distances, divided by scored cases. Positive values mean closer agreement. `equalDistance` includes unchanged outputs and edits that do not change distance.
- **Marked spans.** The key maps a nonempty target error span only when the marked draft matches every non-space character after TSV unquoting. Other annotations, including missing text, remain in `unmappedErrors`. Python’s `SequenceMatcher` with `autojunk=False` aligns characters. Deletions and replacements touching the span or insertions strictly inside it count once per annotation. `outputTouched`, `professionalTouched` and `bothTouched` describe positions. Touching a span may fail to fix it. A different change elsewhere can resolve the problem. Repetition can make alignment ambiguous.
- **Error status.** `draftSeverity` groups by the most severe target error recorded for the draft. New output quality needs independent judgment. Every case appears in one edit group, one domain, and one severity group. Avoid summing across those views.

The identity control scored all 120 cases, copied 120 drafts, matched 60 professional versions and reduced distance by zero. Of 187 target-error annotations, 179 mapped to spans. Professional edits touched 40. An offline replay substituting the reference for each answer reached 120 exact matches and zero remaining distance. These checks establish the accounting only.
