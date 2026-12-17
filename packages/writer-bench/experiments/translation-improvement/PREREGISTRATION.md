# Final comparison registration

Frozen 17 December 2026 after the [validation decision](EXPERIMENTS.md#validation-decision) and before generating tasks from the final split. The implementation is commit `b950ba0f596192dc352b32b0b0424932f65fde5c`. [freeze.json](freeze.json) pins the code, settings and private input digest. This file registers the held-out comparison only. Development results are visible and informed the selection.

## Final samples

Use [the importer](corpus/README.md) and the frozen sealed split. Do not retune, replace passages or exclude unattractive outputs.

- Main track uses every English chapter from 561 through 700. Generate one deterministic natural window and a matching single-perturbation task where eligible. Count any unavailable probe. Use no other edition, outside chapters or cross-window generation memory.
- Secondary track uses chapters 1643 through 1654 of the two corresponding editions with the same sampling rule. Include 1646 for mechanical measurement only. Do not use this ambiguous pairing for a fidelity claim. The Chinese evidence is a complete chapter and may contain site noise.
- In a separate continuity and review exercise, process every paragraph of English chapters 561–566 and 695–700 and bilingual chapters 1643–1645. These are consecutive runs at the edges of the sample. Use unmodified inputs only, partitioned into the same windows. Count every mismatched or missing paragraph, retain a proposed copy for manual review and inspect the changed lines and seams. This overlaps the sample and does not contribute extra observations to the primary test.

## Frozen intervention

Compare `direct` to `proofread`. Same four-bit Qwen3 4B Instruct 2507 model, loopback MLX runtime, greedy decoding, 1,024 output tokens per call, trial zero, one active request per editor. Direct gets the [general edit](BASELINES.md). The proofreader returns numbered paragraphs under a conservative brief, accepts a fully matching numeric variant, and may retry once with focused sparse output on malformed or incomplete responses. Withhold risky changes and preserve the input on invalid proposals. Never write back to the original. Include both calls' costs. Save first failure, actual final invalid count, retries and normalized IDs. Sequential execution on the same machine can still affect latency. All work is local.

## Decision

Apply the same gates used in validation, evaluated only on the primary English sample.

1. The percentage of planted cases with **every word and punctuation mark restored** must improve by at least 20 percentage points and the 95% chapter bootstrap interval for that difference must lie above zero.
2. The local anchor recovery point estimate must be no more than ten percentage points below direct. Report the full interval. This is a practical guardrail.
3. No increase in the number of cases with changes outside the planted paragraph or with preservation flags on the corresponding natural suite. All proofread windows must preserve paragraph counts. No more than 10% final invalid replies in either suite.
4. Candidate total input plus output tokens including retries at most 1.5 times direct across the two English suites. Report times without a speed gate.
5. Verify identical paired input tasks, model identity and complete trial coverage. Any infrastructure failure must be disclosed and retained. An incomplete run cannot pass.

Use the [D6 measurements](EVALUATION.md) including the 5,000-resample, chapter-weighted percentile interval. Inspect the unaltered passages that the candidate actually changes. No automatic preference gate, literary superiority, semantic equivalence or human parity claim. The transfer and controlled source results remain diagnostics. One novel, one local model and a small set of artificial errors cannot establish the best method for all translated fiction.

## Execution and audit

Use `tasks.ts` with `--split sealed`, a raw corpus identifier and default sample coverage. Derive each probe file with `evaluate-seeds.ts`. For each corpus in English-only then bilingual order, run natural then perturbed tasks, direct then proofread, using `baseline-run.ts` with the same model ID. Evaluate matched records with `evaluate-paired.ts`. For whole chapters also run identity as the exact reading baseline, and use the [reader](reader/README.md) with identity, direct and proofread in that order. Keep all task and response files local. Publish aggregate results only.
