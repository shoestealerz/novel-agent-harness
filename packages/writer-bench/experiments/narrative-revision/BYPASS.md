# Reconstruct the English suggestions before source approval

[D8h](DESIGN.md) is the offline comparison in the [ablation plan](ABLATION.md). It asks what the same English suggestions would have changed if only the mechanical checks applied. Use the 24 development passages and 24 qualification passages separately. Keep the confirmation set sealed from this analysis.

## Run offline

Supply an existing [proofread](PROOFREAD.md) run with all prerequisite stages, the same case and chapter files, and a separate output directory outside the run. Use owner-only records outside Git. Run from this study directory.

```sh
umask 077
python3.11 -B bypass.py --cases "$run/cases.jsonl" --chapters "$chapters" \
  --run "$run" --out "$study/bypass"
python3.11 -B -m unittest test_bypass
```

The command always works offline. It copies the required stages and any existing pipeline manifests to a private temporary directory and runs the [pipeline](PIPELINE.md) in offline mode for proofread. This rebuilds the exact requests, decisions and results from the original receipts. A standalone run without a pipeline manifest can therefore be verified without adding files to that run. Missing or altered evidence stops reconstruction.

For each verified [reprise](REPRISE.md) paragraph, the tool repeats the exact span checks on the screened suggestions in `proofread/spans.jsonl`. It requires the recomposed paragraph to match the saved text. The original layout, protected expressions including inherited locks, and sequence of quotation marks must survive. Only those substitutions enter the diagnostic. The original source decisions explain the differences after these checks. Every applied proofread edit must be present verbatim. The tool creates no cue or approval.

## Read the counts

The CLI prints one JSON object. Python callers can use `bypass.run(bypass.parser().parse_args([...]))` for the same counts.

| Field | What it counts |
| --- | --- |
| `n` | All input passages, including unchanged passages |
| `discarded` | Suggestions rejected by the initial span screen |
| `proposed` | Screened substitutions, equal to `blocked` plus `mechanical` |
| `blocked` | Screened substitutions that fail a mechanical check on the complete paragraph |
| `mechanical` | Substitutions in bypass relative to reprise |
| `applied` | The subset actually applied by proofread |
| `bypass_only` | Additional substitutions in bypass, equal to `veto` plus `missing_evidence` |
| `veto` | Additional substitutions the bilingual reader declined |
| `missing_evidence` | Additional substitutions that lacked usable source evidence despite a positive decision |

`mechanical_passages`, `applied_passages` and `bypass_only_passages` count passages with at least one substitution of the specified kind. A passage can contribute to several counts. A lost expression or changed quotation takes precedence over any source decision when assigning a blocked substitution.

## Private records and limits

`proposals.jsonl` uses the standard proposal format and the method label `bypass`. Its `changed` count compares with the original translation. `bindings.jsonl` records the per-case counts and digests of the original case, source context, pipeline receipt, reprise draft, screened spans, decisions, proofread proposal and diagnostic result. Keep both files private. Repeating the command verifies existing files byte for byte and can complete a missing file after an interruption. It never replaces an existing file.

The mechanical checks cannot certify meaning or literary quality. A veto can prevent harm or forgo a useful edit. The paired readings and source audits in the ablation plan examine these possibilities. This reconstruction introduces no new editor into the chapter workflow and produces no reading copy.
