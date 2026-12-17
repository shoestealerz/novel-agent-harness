# Reading the numeric reports

Start with the [held-back results](../RESULTS.md) and [preregistration](../PREREGISTRATION.md). The reports contain aggregates only. Manuscripts, generated text, identifiers, private seeds, reviewer comments and raw model responses stay outside Git.

## Main analyses

| Files | Contents |
| --- | --- |
| [Overview](overview.json) | Costs, [line evidence coverage](../COVERAGE.md) and step-by-step [edit activity](../TRAJECTORY.md) |
| [Final](final.json) and [second reviewer](final-reviewer.json) | Twelve fresh chapters with two passages each |
| [Earlier edition](transfer.json) and [second reviewer](transfer-reviewer.json) | One passage per early chapter in a different English edition of the same novel |
| [Development](development.json) and [second reviewer](development-reviewer.json) | Ten chapters used to search for methods |
| [Qualification](qualification.json) and [second reviewer](qualification-reviewer.json) | Six different chapters consulted repeatedly for promotion decisions |
| [Whole chapters 1567](full-1567.json), [1572](full-1572.json) and [1573](full-1573.json) | Overlap with development. They show behavior across full chapters. [Demo](demo.json) covers the additional CLI audit check for 1573 |
| [DITING](diting.json) and [factual controls](facts.json) | The right-hand reference is the higher-rated English or the intended fact. These measure the reviewers |
| [WMT editing](wmt.json) and [professional comparison](external.json) | Calls and proposals, then reference comparisons on the same 120 documents. See [limitations](../EXTERNAL.md) |

Within each file, `pairs` uses the form `rubric-left-right`. In `prose-direct-fourth`, right is the fourth phrase treatment. `counts` partitions the full sample. Stable net preference is a fraction, positive for right. Multiply by 100 for percentage points. `ci95` uses chapter resampling. Identical inputs generate no presentation. Ties, identicals, order disagreement and abstentions stay in the denominator. The [scoring guide](../BLIND.md) distinguishes an opposite vote from a split tie. Each [joint table](../JOINT.md) has prose on rows and fidelity on columns. A win is a stable choice for right.

In `edits`, changed counts compare the final proposal of that stage to the original. The overview trajectories compare each step to its own input. `checks` flag passages for inspection. A flag may be benign. In `audits`, `introduced` and `repaired` include allegations. Use the [confirmed counts](../FIDELITY.md) for corroborated material or critical issues. Unresolved passages include disputed or dismissed findings. These separate screens can miss different errors.

## Additional comparisons

File names are local experiment labels. A standard control may be an existing proposal reused under a different name. All model calls use high reasoning effort unless marked otherwise. The second reviewer uses GPT-6.2 Astra. Other calls use GPT-6.3 Astra.

| Question | Reports |
| --- | --- |
| Does extra effort early in editing help? | [Compute](compute.json) includes xhigh direct, economy and anchored. Later line and phrase stages remain high. [Line effort](line-effort.json) and [second reviewer](line-effort-reviewer.json) compare versions that differ on the initial direct pass. [Qualification effort](qual-line-effort.json) repeats the comparison. |
| What if the last stage of the competing workflow uses more effort? | [Last pass](lastpass.json) and [second reviewer](lastpass-reviewer.json), [maximum](maximum.json), [all stages at xhigh](allhigh.json) and [mixed vs all xhigh](highduel.json) |
| How do these alternatives compare to direct or line? | [Matched](matched.json), [all xhigh matched](allmatched.json), [max vs direct](maxcheck.json), [max vs line](maxline.json) and [strong direct](strongdirect.json) |
| Does timing affect image restoration? | [Layer comparison](layercheck.json), [order](order.json) and [matched control](ordermatched.json) |
| Does extra effort carry to qualification? | [Qualification xhigh](qualification-xhigh.json), [second reviewer](qualification-xhigh-reviewer.json) and [mixed effort](qualification-mix.json) |
| Does more compute help phrase editing? | [xhigh refinement](refine-effort.json) and [a stronger first draft](strong-refine.json) |

The [development history](../DEVELOPMENT.md) and [design](../DESIGN.md) document the search. Do not combine repeated judgments of the same passage as independent samples. Each report counts the attempts made in that directory. Shared inputs and prerequisite generations are counted where first produced. See [accounting](../ACCOUNTING.md) for the cost of an entire workflow.
