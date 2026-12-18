# A stronger English proposal, with confirmation incomplete

[Design D9c](DESIGN.md#final-evidence-and-user-guide) · [Numeric checkpoint](results/checkpoint.json) · [Frozen decision](PREREGISTRATION.md) · [Stopping rule](DESIGN.md#time-and-inference-limit)

**The primary reader preferred proofread over the six-stage editor by 38–8 on prose and 25–4 on local source fidelity.** Each of 64 passages from 32 new *Mirror Legacy* chapters counted once per question. A stable win required agreement in both orders. Two prose wins were also source losses.

Keep **fourth** as the established review baseline. **Proofread** is a promising experimental option for a reader who can compare the Chinese. Its editing used 2.99 times the recorded tokens of fourth. The run stopped before the second reader, full-chapter comparisons on this sample and required source audits were complete. No promotion decision was made. The complete [qualification decision](QUALIFICATION.md) can be verified independently, but it cannot substitute for confirmation.

## Independent passages

| Candidate vs control | Question | Wins | Losses | Ties | Identical | Split | Net points | Chapter interval |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Proofread vs fourth | English prose | 38 | 8 | 4 | 4 | 10 | +46.9 | +28.1 to +65.6 |
| Proofread vs fourth | Source fidelity | 25 | 4 | 26 | 4 | 5 | +32.8 | +17.2 to +48.4 |
| Fourth vs direct | English prose | 51 | 3 | 1 | 0 | 9 | +75.0 | +60.9 to +87.5 |
| Fourth vs direct | Source fidelity | 50 | 0 | 5 | 0 | 9 | +78.1 | +68.8 to +85.9 |

GPT-6.3 Astra high read the English on its own and separately compared the same translations against the aligned Chinese. Neither rubric had any abstentions. Subtract losses from wins and divide by 64. The descriptive 95% intervals resample whole chapters 10,000 times, seed zero. None includes zero. Batching, one series, neighboring chapters and a model family shared with the editor limit what an interval can tell us about other readers or novels.

The [pairing record](PAIRING.md) explains why the first same-number draw failed. The accepted passages reused the exact English selections with independently matched Chinese chapters. [Input hashes](pairing.json) were published before editing. No development or qualification observations enter this table.

## Where the results differ

- The challenger had a positive English margin in 22 chapters, zero in six and a negative margin in four. The equivalent source counts were 19, eleven and two. Sixteen passages won on both questions.
- On 39 clear alignments the margins were 21–6 for prose and 17–4 for meaning. On the 25 partial boundaries the margins were 17–2 and 8–0. Partial boundaries can obscure omissions and referents.
- Relative to fourth, proofread changed 135 of 359 paragraphs, removing 785 and inserting 957 whitespace-delimited words. The total rose from 10,781 to 10,953. It won prose 30–5 when longer, 6–2 when shorter and 2–1 at equal length. The unequal groups cannot separate a taste for length from an actual improvement.
- The final English pass offered 135 substitutions, of which the bilingual reader refused 45 and the mechanical safeguards withheld another 23. That left 67 applied to the preceding draft. The [matched ablations](ABLATION-RESULTS.md) isolate the tradeoff on earlier material.

### Review these failure modes

The two prose wins with stable source losses made implicit details explicit. One specified the identity of a companion without support in the local wording. Another implied that music had previously stopped. The other two stable source losses weakened a character's uncertainty and removed a crowd's agency. Both orders agreed on these points. Full context could change a reading. They remain recorded objections.

In the English losses, the reviewer sometimes preferred the earlier version's timing of an emotional reaction, a single continuous movement through a crowd or a quicker comic turn. A sentence can be fluent in isolation yet lose a beat. The [separate full chapters](READINGS.md) also revealed a broken reference that the local checks missed.

## Scope and cost

| Editing through | Calls | Input plus output tokens |
| --- | ---: | ---: |
| Direct | 16 | 249,388 |
| Fourth | 96 | 1,655,099 |
| Proofread | 341 | 4,940,587 |

These are cumulative totals for the same 64 passages, excluding alignment and evaluation. Earlier work ran once. Adding the challenger required 245 calls and 3,285,488 tokens. The pipeline and the four complete two-order comparisons replayed offline from the pinned inputs. The six-stage original-relative screen finished its 14 batches. It stopped before independent issue verification. There are no confirmed error rates for this sample. The proofread audit, direct change audit, full-chapter source ballots and second-model comparison remain unrun here. Missing results count as unavailable.

The [external expert criteria](EXTERNAL-RESULTS.md) showed no fiction gain, and the [prose calibration](ENGLISH-RESULTS.md) found limited agreement with a different human writing task. Keep those limits in view alongside the substantial local preference gains. No result here establishes a human preference, a global optimum or safe unattended replacement.
