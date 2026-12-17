# Professional post-editing diagnostic

[X2](DESIGN.md) reuses the [frozen WMT23 transfer sample](../translation-improvement/transfer/README.md) and its original Python scorer. This diagnostic asks how often the literary editor preserves a professional editor's choices or moves a machine translation closer to one professional rendering. It is separate from fiction method selection. It is a reused sample and cannot establish a WMT leaderboard score.

## Reproduce the comparison

From this directory use Python 3.11 or newer. Set `data` to the private suite directory from the earlier study and `run` to a fresh owner-only directory outside Git. Only `tasks.jsonl` is opened during preparation. Its digest must match the pinned task file. Each aligned case has an anonymous ID, a distinct document number, one Chinese paragraph, one English draft and no neighbors or glossary.

```sh
umask 077
python3.11 -B external.py prepare --data "$data" --out "$run"
```

The registered methods are the original draft, direct edit, additional line edit and phrase refinement. Use the unchanged development prompts with GPT-6.3 Astra, high reasoning effort and batches of four. The original control makes no inference calls. Each subsequent stage reuses the previous stage's proposals. Only the prepared cases and required upstream proposals go to the editor. The professional post-edits, annotations, scoring records and results stay separate.

```sh
edit_stage() {
  python3.11 -B "$@" --cases "$run/cases.jsonl" --batch 4 --model gpt-6.3-astra --effort high
}
edit_stage edit.py --method original --out "$run/original"
edit_stage edit.py --method direct --out "$run/direct"
edit_stage line.py --direct "$run/direct/proposals.jsonl" --out "$run/line"
edit_stage refine.py --line "$run/line/proposals.jsonl" --out "$run/refine"
```

Scoring is local. No reviewer model participates. The adapter checks the pinned task and key digests, regenerates the expected cases and verifies proposal identities, method, case digests, status, change counts and paragraph structure. Missing or inconsistent files stop scoring. Each method gets its own private `records.jsonl` and `summary.json`. The console shows fixed aggregate fields with integer counts and distance totals.

```sh
for method in original direct line refine; do
  python3.11 -B external.py score --data "$data" --cases "$run/cases.jsonl" \
    --proposals "$run/$method/proposals.jsonl" --out "$run/$method/external"
done
python3.11 -B -m unittest test_external
```

## Read the numbers

Report `kept` and `changed` separately. Each contains 60 distinct documents, including 40 user reviews, 16 news segments and four manual segments. An unchanged professional draft is a preservation control. The intentionally balanced `all` mix does not estimate how often a professional translator would intervene in general.

- `unchanged` counts exact copies of the supplied English. `exactProfessional` counts exact matches to the professional rendering.
- `closer`, `farther` and `equalDistance` compare each output's distance to the reference against the draft's. `draftDistance` and `outputDistance` sum case-sensitive word and punctuation token edit distances over scored segments. Whitespace is ignored for distance. The frozen scorer also counts touches of marked error spans, which do not by themselves demonstrate repairs.
- `scheduled` retains all cases. `scored` covers completed, aligned responses. An invalid-layout proposal that returned the original text stays in the comparison as a `fallback` and retains its original status in the private record. A withheld passage counts as incomplete. Held individual suggestions leave the actual delivered paragraph available for scoring. The diagnostic never invents a result for an absent proposal.

A single professional reference can penalize good alternatives. These short general-domain segments have limited context, and the public material may have been seen during training. Use the results to describe this particular sample.

## Observed transfer

All 120 cases completed for every method. No fallbacks. The [numeric results](results/external.json) include both groups. For the last five columns below the denominator is the 60 segments changed by professionals.

| Method | Preserved among 60 kept | Exact on changed | Closer | Farther | Equal distance | Total distance on changed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original draft | 60 | 0 | 0 | 0 | 60 | 293 |
| Direct | 0 | 0 | 0 | 58 | 2 | 1,205 |
| Line | 0 | 0 | 0 | 57 | 3 | 1,218 |
| Refine | 0 | 0 | 0 | 57 | 3 | 1,208 |

The literary workflows rewrote every segment that a professional had left alone. Their distances on those 60 segments were 666, 654 and 661 tokens respectively. On the other 60, no output moved closer to the professional wording. The drafts were already strong on this sample. The earlier [conservative proofreader](../translation-improvement/RESULTS.md#external-checks) preserved 49 of the 60 kept drafts.

This is evidence of excessive intervention for general post-editing. Keep the literary workflow opt-in for fiction and review every change. Distance from one reference cannot establish whether an individual alternative lost meaning. These data also cannot tell us how often an editor should intervene in a chapter. See the [benchmark scope](BENCHMARKS.md).
