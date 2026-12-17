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
| `voice` | Dialogue, viewpoint and rhythm |
| `source` | Source-first reading of meaning, imagery and agency |
| `economy` | Selective paragraph replacements |
| `synthesis` | Generate voice and source drafts, then ask a fresh editor to combine or improve them |
| `restore` | Revise an economy draft to recover source details, requiring a Chinese cue for each correction |
| `anchored` | Recheck an economy draft against the Chinese and original English, withholding corrections that drop protected expressions |
| `finish` | Run economy and anchored, then give the working English a [final pass for rhythm and diction](FINISH.md) against the Chinese |
| `scene` | [Interpret the Chinese first](SCENE.md), then give a fresh editor those notes and the bilingual passage |

The defaults are `--model gpt-6.3-astra`, `--effort high`, `--batch 4` passages per editing request and `--workers 3` concurrent requests per stage. Use fewer workers to reduce concurrent account use. Synthesis and finish each add two stages. Restore, anchored and scene each add one stage. The command runs all prerequisites and keeps separate receipts for each. Custom chapters do not import the study glossary. Check names and established terms separately.

Add `--audit` for extra [source fidelity checks](FIDELITY.md). You can add it later by repeating the same command with that flag. It screens changes against the source and can request independent verification. The audit cannot approve changes or guarantee correctness. A failed audit leaves the proposed copy available for inspection.

## Review the output

Open **`comparison.html`** locally. Compare each passage with the original, expand the Chinese context and check alignment notes. Partial alignments have literal source anchors but may include neighboring clauses. **`proposed.txt`** retains the English file's indentation, whitespace between paragraphs, line endings and optional byte order mark. Make your own separate working copy before editing.

- `summary.json` records changes, partial alignments and continuity counts. Check `continuity/continuity.jsonl` for [warnings](CONTINUITY.md). A clear result only means no warning fired.
- `alignment/review.html` shows numbered English and Chinese text with suggested ranges. `alignment/cases.jsonl` contains the aligned passages. Each editing stage keeps its own `proposals.jsonl`.
- For restore, anchored or finish, compare the working draft in `economy/proposals.jsonl` with the final method’s proposals. Review withheld suggestions in `anchored/proposals.jsonl`. For scene, check `scene/interpret/notes.jsonl` against the Chinese. A matching cue cannot establish that the interpretation is correct.
- With `--audit`, inspect `audit/audit.jsonl` and `audit/summary.json` for findings, disagreements and unresolved cases. The main summary stays independent of this optional stage.
- Each model stage has a request plan, private call receipts and, once complete, a usage summary. Keep the entire directory private, including reports that open offline.

## Resume or recover

Repeat the command with the same files, output directory, method, batch size, model and effort. You may change workers. The run checks both input files byte for byte, including whitespace. It revalidates saved results and can recreate missing review copies. A different existing review copy is never overwritten.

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

For `--method finish`, `withheld.jsonl` collects suggestions in stage order. Each entry has a `stage` identifying its origin and a chapter paragraph number. Two passes can withhold different suggestions for the same paragraph. Review both against the final text. A later supported correction can still change that paragraph. A finishing suggestion can also be held for changing double quotation marks. The `withheld` count in `review.json` totals suggestions across all passes, with separate counts in `withheld_by_stage`. Each stage keeps its own evidence and suggestions in its `proposals.jsonl`.

Resume with `--method finish` and the same settings to reuse the economy and anchored drafts after a failed final pass. Use the retry option above for a recorded failure. Switching from a standalone anchored run to finish requires a fresh output directory.
