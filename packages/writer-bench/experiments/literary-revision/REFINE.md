# Refine a line edit with exact phrase changes

[P7aj](DESIGN.md) tests whether a short phrase edit adds anything after the [bilingual line edit](LINE.md). It uses the same prompt, schema, batching and [span checks](SPLICE.md) as the independent phrase editor. Here the working English comes from the line pass.

Run from this directory with the same aligned cases used for the earlier stages and an owner-only output directory outside Git.

```sh
python3.11 -B refine.py \
  --cases "$run/cases.jsonl" \
  --line "$run/line/proposals.jsonl" \
  --out "$run/refine" --batch 4 --effort high
```

The Python entry point is `process(cases, args, runner=None)`. Before any request it verifies the line method, exact case coverage, digests, change counts, status, paragraph structure and inherited expressions. Only a local copy is adapted for the shared span editor. The prompt omits earlier suggestions, reasons and review outcomes.

Every substitution must identify a unique span in the working paragraph and cite a literal cue from the Chinese focus. A cue locates the source for review. Its presence cannot establish that the wording preserves the intended meaning. The span editor retains inherited protections and adds its own conservative name checks. It can withhold otherwise useful changes when ordinary capitalized words appear to be names.

Results are private `proposals.jsonl` rows with method `refine`. With no accepted substitution, a valid passage retains the line reading. The change count is relative to the original English. Evidence offsets refer to the line reading. Withheld suggestions use chapter paragraph numbers and cover this stage only. An invalid paragraph address produces the standard invalid passage fallback.

The [receipts](INFERENCE.md) cover one additional request per batch. For a full cost comparison include the direct and line stages once each. The registered comparison uses high effort throughout. Run `python3.11 -B -m unittest test_refine` for synthetic checks.
