# Frozen confirmation protocol

17 December 2026 · [Design P8a](DESIGN.md) · [Commitments](freeze.json)

## Question

Does the selected revision improve the English of held-back passages of *Mirror Legacy* over a strong direct edit while preserving the Chinese? This file and the method and input hashes are committed before generating any confirmation or transfer edit. Development and qualification have been used adaptively. They are outside these estimates.

- **Primary** is the fourth phrase edit after direct → line (six editing stages in total).
- **Secondary** is the two-stage direct → line editor. It tests a different tradeoff. Its results cannot replace the primary analysis.
- Controls are the unchanged supplied English and a direct bilingual line edit. All methods see the same input, focus, neighbors and available term evidence. Reuse the direct draft and each shared stage exactly once. The reviewers receive no editorial explanations or scores.

## Inputs and execution

Use Python 3.11, the signed-in Codex CLI build in the lock, GPT-6.3 Astra at high effort for alignment, edits and primary reviews. Use fresh ephemeral calls with no tools. The CLI sends the text remotely. Keep all transcripts, drafts, alignments and keys private. Use batches of up to four for the editing stages and five for the ballots and source checks. Independent stages and calls can run in parallel.

1. Primary sample consists of chapters 1583–1594 from the pinned paired files. Apply cases.py to select one eligible window in each half by the existing deterministic digest. Keep all 24 passages. The chapter manifest defines breaks. Align against the full Chinese chapter before editing. Include earlier glossary matches as implemented. Allow partial overlaps with literal endpoints. An uncertain or unsupported match stops editing. Check only correspondence before any edit, record any necessary correction of boundaries, never replace a sampled passage.
2. Keep [transfer](TRANSFER.md) separate. Its 12 prespecified passages in chapters 1–40 of another English edition have already been aligned, including three partial overlaps. No glossary. This checks another era and edition of the same book.
3. Use the registered programs and prompts. Resume only identical requests. After inspecting a recorded failed call allow up to four same-request retries of execution failures with separate receipts. Never regenerate a completed answer for quality. Keep withheld suggestions, explicit fallbacks, identical passages and malformed batches in the counts. Use the evaluator's whole-batch abstention option for bad ballot coverage or blank reasons. An incomplete run is reported as incomplete. Never drop an example to produce a score.

## Comparisons and decision

For both samples compare fourth with direct and unchanged, and line with fourth and direct. Run each pair through an English-only prose ballot and a separate source-fidelity ballot. Use a fresh private seed for each comparison and rubric. Present each distinct pair in both orders, with opaque keys and separately shuffled cards. Repeat direct vs fourth on both axes with GPT-6.2 Astra at high effort. This is a sensitivity check within a model family.

Count a win or loss only when the two presentations agree. Report wins, losses, explicit ties, identicals, disagreements and abstentions. Net preference in percentage points is 100 times the difference between stable wins and losses, divided by the full passage count. Include stable English wins with source losses. Resample whole chapters with replacement 10,000 times with seed zero for descriptive 95% percentile intervals. Twelve chapters yield coarse intervals. No pooling, multiple-test correction or claim of a population effect.

Run an additional source audit of direct, fourth and line against unchanged. It screens for discrepancies and checks disputed facts with separate anonymous readings and literal cues. Count confirmed material or critical introductions and repairs separately, list unresolved cases in aggregate and inspect adverse results. A clean screen cannot certify correctness. This audit sees original and revision roles at screening.

The practical target is a net stable prose preference of at least +5 points vs direct on the primary sample, a source net no worse than −10 points vs direct and no extra confirmed material or critical introductions. Any critical introduction prevents recommendation. Also require positive primary prose and nonnegative fidelity against unchanged. Report whether the interval includes zero, the direction under the second reviewer and any tension between axes. A miss remains a miss. Do not continue tuning on these results.

Publish aggregate results and costs only. Include known tokens, failed attempts with missing usage, runtime summed across calls, and separate costs of editing, review and upstream stages. WMT distance, DITING calibration and controlled errors are separate diagnostics.
