# Finding contradictions across paragraphs

[Registered test](REFERENCE-PROTOCOL.md) · [Original bilingual cases](REFERENCE-CASES.md) · [Counts](results/reference.json)

The checker found the right pair and the faulty English paragraph in all twelve deliberately corrupted scenes. It suggested the intended alternative in eleven. **The known problem in a complete novel chapter was harder.** The checker identified the exact connection but pointed at its unchanged end. It could offer no replacement there.

## Automatic checks

Each of the twelve authored scenes had a clean reading, a harmless rephrasing and a fluent contradiction. The [scanner](REFERENCE-AUDIT.md) and verifier saw only the text, with no labels, correct versions or answer locations. Only verified targets could trigger a [comparison](REFERENCE-CHOICE.md) against the control.

| Group | Readings | Confirmed | Exact pair and target | Correct suggestion |
| --- | ---: | ---: | ---: | ---: |
| Same chapter, error | 6 | 6 | 6 | 6 |
| Previous chapter needed, error | 6 | 6 | 6 | 5 |
| Clean readings | 12 | 0 | — | — |
| Benign variations | 12 | 0 | — | — |
| Same six previous-chapter errors, earlier context withheld | 6 | 0 | 0 | 0 |

There were no additional targets or unresolved automatic scans. On the remaining positive example, a kinship correction, one order raised a separate issue common to both readings. The conflict blocked the suggestion. The matched removal of context tests whether the link survives in the available evidence. A system requiring two references cannot establish a link to an absent passage. Fault position and chapter distance are confounded by this set's construction.

## If the reader is told where to look

A second set of 24 independent comparisons used the known changed paragraph number. The reader preferred the control on all twelve errors. On the harmless variants ten tied, one favored the control and one favored the rephrasing. One choice concerned whether the opening noun had to specify a clock's mechanism for the later event to make sense. The other concerned whether repeating a particular inscription preserved an emotional echo. Even the authored harmless labels are debatable. Keep the extra target information out of the automatic score.

## Full chapters

- On 216, two possible links went to verification. The verifier dismissed a difference in an honorific. It agreed about the recurring object at English 47 and 56 and Chinese 50 and 58. It blamed 56. Since 56 was identical in both versions, the system did not inspect the alternative at 47. Count this as a **localization and repair failure**.
- On 217, the reader identified a cross-chapter risk in interpreting an expression of grief as a literal claim about a person's age. The comparison with six stages tied. This is a reason to examine both texts, with no independent human finding.

All 126 controlled requests and seven live chapter requests replayed offline. The [review](CONTINUITY-REVIEW.md) added one warning in each chapter and left the initial English untouched. At three browser widths, exporting each existing choice reproduced the corresponding chapter. No new grade was assigned to either original proposal. The [follow-up design](DESIGN.md#when-the-fault-lies-at-the-other-end) checks both ends of a confirmed link and retains these first results unchanged.
