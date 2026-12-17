# Revise a bilingual chapter

Use this command to make a private English reading copy and compare it against the draft and Chinese source. Your originals stay untouched. Review every proposed change before using it.

**Signed-in Codex processes both texts remotely.** Run it only with material you may send to that service. Alignment sends the full chapter. Editing and optional source review send passages and neighboring context. These calls use account capacity. The output files contain private text.

## Run

From `packages/writer-bench`, use Bun, Python 3.11 and a compatible signed-in Codex CLI on macOS or Linux. If needed, point `LITERARY_CODEX_BIN` at the executable described in [Inference](INFERENCE.md). No separate API key is required.

Prepare corresponding UTF-8 chapters with **one paragraph per nonblank physical line**. Remove hard wrapping inside paragraphs. The English and Chinese paragraph counts may differ. Each heading or verse line is treated as a paragraph. See [chapter input](CHAPTER.md) for layout details.

```sh
umask 077
bun run literary \
  --input "$HOME/Manuscripts/draft.txt" \
  --source "$HOME/Manuscripts/source.txt" \
  --out "$HOME/Manuscripts/review-01" \
  --method direct --workers 3
```

Choose a fresh output directory outside Git. Existing directories must be owner-only. Without Bun, replace `bun run literary` with `python3.11 -B experiments/literary-revision/revise.py`.

Select a method explicitly. The example uses one direct editing pass.

| Method | Editing approach |
| --- | --- |
| `direct` | General line edit with source evidence |
| `line` | Give the direct draft a [second literary edit](LINE.md) with a Chinese cue for each changed paragraph |
| `refine` | Run direct and line, then [refine the line draft with exact phrase changes](REFINE.md) |
| `repeat` | Run direct, line and refine, then [apply the phrase editor once more](REPEAT.md) to the refined text |
| `splice` | Apply [short phrase substitutions](SPLICE.md) in the direct draft where the text and evidence match |
| `selective` | Choose [whole paragraphs verbatim](SELECTIVE.md) from the direct and line drafts, retaining the direct wording on uncertainty |
| `voice` | Dialogue, viewpoint and rhythm |
| `source` | Source-first reading of meaning, imagery and agency |
| `economy` | Selective paragraph replacements |
| `synthesis` | Generate voice and source drafts, then ask a fresh editor to combine or improve them |
| `restore` | Revise an economy draft to recover source details, requiring a Chinese cue for each correction |
| `anchored` | Recheck an economy draft against the Chinese and original English, withholding corrections that drop protected expressions |
| `finish` | Run economy and anchored, then give the working English a [final pass for rhythm and diction](FINISH.md) against the Chinese |
| `reconcile` | Compare the finished version with an independent direct edit and [resolve differences against the Chinese](RECONCILE.md) |
| `scene` | [Interpret the Chinese first](SCENE.md), then give a fresh editor those notes and the bilingual passage |

The defaults are `--model gpt-6.3-astra`, `--effort high`, `--batch 4` passages per editing request and `--workers 3` concurrent requests per stage. Use fewer workers to reduce concurrent account use. Synthesis and finish each add two stages. Reconcile runs economy, anchored and finish in sequence, then generates a direct edit and compares the two readings. Restore, anchored and scene each add one stage. The command runs all prerequisites and keeps separate receipts for each. Custom chapters do not import the study glossary. Check names and established terms separately.

For `line`, `splice`, `selective`, `refine` and `repeat` only, use `--direct-effort` to override the first English draft. For example, `--method selective --direct-effort xhigh` uses xhigh for the direct draft and the default high effort for alignment, the line edit, paragraph selection and any source audit. The selector reuses the direct draft prepared for the line edit. It makes no selection request for passages where the drafts agree. To change effort for standalone `direct`, use `--effort`.

For `refine` and `repeat`, use `--refine-effort` to change only the first phrase pass. With `--method repeat --effort high --refine-effort xhigh`, direct and line use high, refine uses xhigh and repeat returns to high. You can also set `--direct-effort` independently. The line edit, alignment, repeat pass and any source audit use the base `--effort`. Without overrides, every stage uses that setting.

For `finish` and `reconcile` only, `--finish-effort` overrides the effort of the finish stage. For example, `--method reconcile --effort high --finish-effort xhigh` uses xhigh for finish and high for alignment, economy, anchored, direct, reconciliation and any source audit. Without the override, all stages use `--effort`. Available effort names are `medium`, `high`, `xhigh` and `max`. Choose a level supported by your model and CLI.

Add `--audit` for extra [source fidelity checks](FIDELITY.md). You can add it later by repeating the same command with that flag. It screens changes against the source and can request independent verification. The audit cannot approve changes or guarantee correctness. A failed audit leaves the proposed copy available for inspection.

## Review the output

Start with the [offline concerns report](CONCERNS.md). Expand findings to compare numbered passages against Chinese. The command selects the report filename from the audit records on disk, including any saved on a prior visit.

| File | Coverage |
| --- | --- |
| `concerns.html` | Editorial and mechanical checks before a source audit |
| `concerns-audited.html` | Includes the saved source audit, which can contain unresolved findings |
| `concerns-incomplete.html` | A replay without `--audit` found an interrupted audit with no final records |

Adding `--audit` on a later visit preserves the original report and writes the audited one separately. Replaying without `--audit` uses existing audit records without making new audit calls.

Open **`comparison.html`** locally. Compare each passage with the original, expand the Chinese context and check alignment notes. Partial alignments have literal source anchors but may include neighboring clauses. **`proposed.txt`** retains the English file's indentation, whitespace between paragraphs, line endings and optional byte order mark. Make your own separate working copy before editing.

- `summary.json` records changes, partial alignments and continuity counts. Check `continuity/continuity.jsonl` for [warnings](CONTINUITY.md). A clear result only means no warning fired.
- `alignment/review.html` shows numbered English and Chinese text with suggested ranges. `alignment/cases.jsonl` contains the aligned passages. Each editing stage keeps its own `proposals.jsonl`.
- For line, splice, selective, refine or repeat, compare `direct/proposals.jsonl` with the final method’s proposals. Selective, refine and repeat also keep `line/proposals.jsonl`. Check paragraph decisions in `selective/proposals.jsonl` or exact phrase changes in `refine/proposals.jsonl`. Refinement offsets refer to the line draft. Offsets in `repeat/proposals.jsonl` refer to the refined draft. Both passes have separate receipts and can resume independently.
- For restore, anchored, finish or reconcile, compare the working draft in `economy/proposals.jsonl` with the final method’s proposals. Review withheld suggestions in `anchored/proposals.jsonl`. For scene, check `scene/interpret/notes.jsonl` against the Chinese. A matching cue cannot establish that the interpretation is correct.
- With `--audit`, inspect `audit/audit.jsonl` and `audit/summary.json` for findings, disagreements and unresolved cases. The main summary stays independent of this optional stage.
- Each model stage has a request plan, private call receipts and, once complete, a usage summary. Keep the entire directory private, including reports that open offline.

## Resume or recover

Repeat the command with the same files, output directory, method, batch size, model and effort. Repeat any explicit `--finish-effort`, `--direct-effort` or `--refine-effort` setting exactly. Omit overrides for runs created without them, including older runs. You may change workers. The run checks both input files byte for byte, including whitespace. It revalidates saved results and can recreate missing review copies. A different existing review copy is never overwritten.

| Situation | Recovery |
| --- | --- |
| Stopped between calls | Repeat the command. Completed matching calls are reused. |
| Recorded CLI failure | Inspect the private failed receipt. After fixing the cause, repeat with `--retry-failed 1`. Keep that flag on future replays. Each increment permits one more verified previous failure per request. Fresh failures stop immediately. |
| Running, damaged or mismatched receipt | Check whether a worker is still active. Do not edit or delete receipts. Preserve the directory and use a fresh `--out` if recovery is impossible. A fresh run incurs new model calls. |
| Unsupported or uncertain alignment | Editing stops. Read `alignment/review.html` and `alignment/response.json`. Verify the chapters correspond and correct the input pairing or layout before a fresh run. |
| Unsupported scene notes | Check `scene/interpret` for missing Chinese cues. Editing stops if any passage has no supported note. Preserve the run and use a fresh directory to try again. |
| Invalid edits | Check the affected method's `review.html` for valid passages and labeled original fallbacks. For missing or mismatched response IDs, consult the stage receipts and numbered alignment review. No complete reading copy is issued. A completed but unusable response requires a new run. |

The command never guesses missing ranges, automatically publishes prose or adopts revisions. Run the synthetic tests from this study directory with `python3.11 -B -m unittest test_revise`.

## Inspect the corrections

The private `review.json` lists passage and paragraph counts, partial source matches, continuity warnings, terminology warnings and withheld replacements. Inspect `terminology/terminology.jsonl` for lost expressions and possible substitutions. `withheld.jsonl` is empty when nothing was withheld. For the anchored method, it records a proposed replacement and either the protected phrase it would lose or an unsupported Chinese citation. The proposed copy retains the first-pass wording for that paragraph. For an explanation of the limits, see [protecting expressions](ANCHORED.md) and [terminology review](TERMINOLOGY.md).

For line, splice, selective, refine, repeat, finish and reconcile, `withheld.jsonl` collects suggestions in stage order. Each entry has a `stage` identifying its origin and a chapter paragraph number. Several passes can withhold different suggestions for the same paragraph. Check each against the final text. A later supported correction can still change that paragraph. For splice, refine and repeat, `before` and `suggestion` are fragments within the paragraph. A selective decision marked uncertain retains the direct paragraph. A finishing suggestion can also be held for changing double quotation marks. The `withheld` count in `review.json` totals suggestions across all passes, with separate counts in `withheld_by_stage`. Each stage keeps its own evidence and suggestions in its `proposals.jsonl`.

Resume with the same method and settings to reuse the completed drafts after a failed final pass. Use the retry option above for a recorded failure. Switching from a standalone anchored run to finish requires a fresh output directory.
