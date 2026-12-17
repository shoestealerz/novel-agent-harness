# Local split accounting

[P7j](DESIGN.md) summarizes one private split at a time. Run from the study directory with Python 3.11 or newer. Set `SPLIT` to the directory containing `cases.jsonl` and its sibling run directories.

```sh
python3.11 -B accounting.py --root "$SPLIT"
python3.11 -B accounting.py --root "$SPLIT" --aggregates-only
python3.11 -B -m unittest -v test_accounting
```

The CLI prints one JSON object. Python callers can use `accounting.report(root, aggregates_only=False)`. Neither form makes model calls or writes to the split.

## Reading the report

- `totals` sums each model stage once. `calls` counts recorded attempts, including numbered retries. `receipts` counts the corresponding files. An interrupted attempt with a running receipt is counted even if the CLI never finished. `failed_attempts` includes recorded failures. An ongoing run can have more failures than retries.
- `seconds` sums call durations, so concurrent work can exceed elapsed wall time. Token totals include failed attempts with known costs. Cached input and reasoning tokens are already included in input and output tokens respectively. Nonzero `unknown_usage` or `unknown_seconds` means the relevant total is a lower bound.
- `local_replays` is null. The runner emits local cache hits to its progress stream without persisting a replay counter. A repeated read of an existing receipt adds no invocations. Provider-side cached tokens have a separate count.
- `runs` contains per-stage costs, validated edit volume in `counts`, and aggregate comparison or diagnostic results in `summary` where applicable. Word counts use whitespace splitting. Stable preference `net` is right minus left over all passages. Discordant votes contribute zero. Audit screen and verification costs appear only in their own stages.
- Check `incomplete_runs`, each run's `issues` and `unrecognized_directories` before quoting totals. Missing or inconsistent artifacts can still yield partial counts. The report takes a live inventory. Run it again after all stages finish. A directory never created cannot be inferred from the inventory.

Default mode checks receipt checksums and reconciles costs against each stage's usage file. It counts missing or corrupt receipts as an inventory problem. If no receipts remain but a valid usage file does, the report carries its costs with a mismatch warning. Default mode also checks proposal IDs, case digests, method and change counts against the supplied cases. It never emits source text, model answers, IDs, individual votes or paths.

`--aggregates-only` uses file inventory plus `usage.json` and `summary.json` exclusively. It omits edit volume, relies on stored stage aggregates and cannot verify receipt contents or recover individual failed costs from interrupted stages. When usage is absent, all observed attempts in the stage have unknown costs.

## Run layout

The split root accounts for alignment when there is a plan, calls directory or usage file. Independently supplied transfer cases need no alignment calls. Known method directories use one edit stage except for the unchanged original and the two-stage scene editor. Audits use `screen` and optional `verify`. Continuity checks and all-identical ballots cost no model calls. Parent rollups are excluded. Synthesis and restoration show only their own additional costs. For end-to-end comparisons, also include the upstream voice and source stages for synthesis and the economy stage for restoration. The split total already includes those stages once.

Register additional methods in `accounting.METHODS` and give new multistage methods an explicit stage mapping. Labels for prose and fidelity pairs, audits and continuity are derived only from that list. Unknown directories and symlinks are excluded and counted without exposing names. Keep private study inputs outside Git.

A `standard` control in the compute comparison is the existing high-effort anchored proposal with only its method label changed. Its generation costs remain in development. `reference` and `contrast` denote pre-existing calibration examples. `finish` gives the cost of the extra editing pass. Include the prerequisite economy and anchored generations once each when comparing end-to-end costs for that workflow.

For proof include all three prerequisite stages. For the final-pass compute trial the standard reference is the high-effort finishing pass on the same two upstream drafts. Each editor reports its own withheld suggestions, never the proposed wording. A separate terminology report has no generation costs. Its flags can overlap. When available, `discarded` records counts of malformed review batches and individual ballots. Two discarded ballots can concern the same pair. The main paired denominator always includes those cases.

For reconciliation include the direct edit, the three finishing stages and reconciliation. Texture consumes a finished copy. Detail consumes an anchored copy. Refinish consumes detail. In the comparison between two xhigh configurations, standard represents mixed effort, with only the last stage at xhigh. The challenger uses xhigh throughout. These labels are local to their comparisons. Cross-directory comparisons carry only the cost of additional reviews.

Line and splice each add one stage to direct editing. Selective adds a decision stage to the two input versions. Include all distinct upstream stages once, counting a shared direct draft only once. Joint comparison reports in [JOINT.md](JOINT.md) revalidate both sets of ballots without spending more model tokens.

Refine adds an exact span pass on top of the direct and line stages. For the first-stage effort comparisons standard is the existing two-pass high-effort line revision, while line is the result of using xhigh for the first pass only. Original generation costs stay in the trials that produced those versions.

Repeat is a single additional span edit of the existing refinement. Its full workflow includes direct, line, refine and repeat. Failed connection attempts with no CLI usage information are identified as unknown. Report total tokens as a lower bound in their presence.

Third and fourth count one span stage each after repeat. To price a third span pass include direct, line, refine, repeat and third. For the fourth include all five earlier stages plus fourth. The [trajectory](TRAJECTORY.md) counts paragraphs touched in each stage against its immediate input. Proposal totals measure net differences from the original.

Precision adds one factual pass directly to line. Include direct and line once each for the complete workflow. Leaving all words unchanged still consumes the pass.

Fifth and sixth add one call per batch each to fourth and fifth respectively. The [coverage report](COVERAGE.md) and [trajectory](TRAJECTORY.md) run locally and consume no model calls.
