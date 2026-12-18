# Check the release decision offline

[D8i](DESIGN.md#measuring-the-contribution-of-the-last-two-calls) independently recomputes the [qualification order](PROTOCOL.md#selecting-a-small-qualification-field) and the [registered promotion decision](PREREGISTRATION.md#decision) from public aggregates. Use Python 3.11 from this directory. The checker reads JSON and prints JSON. It needs no manuscripts, model access or network.

```sh
python3.11 -B decision.py
python3.11 -B decision.py --confirmation "$confirmation"
python3.11 -B -m unittest test_decision
```

The first command uses [the public qualification matrix](results/qualification.json) and [the freeze](freeze.json). To use a separate copy, pass `--qualification PATH --freeze PATH`. Keep the exact qualification bytes. The checker matches their SHA-256 to the freeze and checks its study size, reviewers and treatment names. Without `--confirmation`, it reports only the qualification decision.

## Read the result

The output reports signed vote margins. A margin is stable right wins minus stable left wins. The right side is the challenger in each comparison against fourth. Multiply the margin by 100 and divide by `n` to get percentage points. The denominator includes explicit ties, identical texts, order disagreements and abstentions.

In qualification, all three candidates met the gates. Proofread and council both had a smaller English margin across readers of +10 out of 24. The smaller local fidelity margin was +4 for proofread and +3 for council. That single vote decided the [published ranking](QUALIFICATION.md). Lower cumulative editing tokens and then alphabetical order break any remaining tie. The check requires complete, comparable candidate token totals at selection.

For confirmation, supply the public report for 64 passages from 32 chapters. It must contain the direct versus fourth comparison for context, fourth versus proofread for the decision, both original-relative audits and an integer `passed` flag. The direct comparison has no influence on the winner. The checker never reranks the candidates on confirmation.

| Entry in `failed` | Cause |
| --- | --- |
| `primary_prose` | The primary English margin falls below five percentage points. Passing needs at least +2 votes in qualification and +4 in confirmation. |
| `primary_fidelity` | The primary local source margin is negative. |
| `secondary_prose` | The second reader’s English margin is zero or negative. |
| `secondary_fidelity` | The second reader’s local source margin is negative. |
| `chapter_fidelity` | The primary reader’s full-chapter source margin is negative. |
| `change_material`, `change_critical` | The [direct change audit](CHANGE-AUDIT.md) confirmed a material introduction. A critical introduction also receives the second flag. |
| `material_increase` | Proofread has more confirmed material introductions than fourth against the supplied English. |
| `critical_introduction` | Proofread has a confirmed critical introduction against the supplied English. |
| `incomplete_work`, `incomplete_proposals` | The public records show unfinished requests or unavailable proposals. |

The two original-relative gates apply only at confirmation. The [audit](../literary-revision/FIDELITY.md) counts introduced issues, even when several affect the same passage. Critical introductions are a subset of material introductions. Either reviewer can assign critical severity. Repairs cannot offset introductions. Unresolved findings remain in the evidence and do not automatically fail a gate.

A consistent report returns exit status zero. A failed comparison has `passed` equal to 0, lists the reasons and keeps fourth as the recommendation. A pass has `passed` equal to 1 and recommends proofread for human review. A missing field, contradictory count, inconsistent net, false pass or false failure rejects the report with exit status 2. No input paths or file contents appear in diagnostics.

## Scope

Python callers can pass dictionaries to `qualification(data)` and `confirmation(data)` separately. Use `run(parser().parse_args(argv))` for the combined check, including the freeze. All three raise `ValueError` for invalid evidence.

The checker reconciles sample sizes, votes, identities, joint wins, reader agreement, chapter transitions, audit totals and [work records](RECORDS.md). It cannot authenticate the files, establish that private proposals or comparisons replayed, reconstruct chapter intervals, detect omitted runs, or judge the accuracy of a reader or audit. Those checks require independent evidence. Passing these gates cannot establish a human preference or justify automatic publication.
