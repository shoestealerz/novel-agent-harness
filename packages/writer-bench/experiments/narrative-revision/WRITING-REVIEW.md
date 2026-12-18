# Comparing prose preferences with response length

[D6e6](DESIGN.md) checks one complete [English panel](PROTOCOL.md#external-prose-reviewer-check) and one review at a time. Run separately for each panel and reviewer. The command reads private files offline and prints numeric aggregates.

```sh
python3.11 -B writing_review.py --panel "$panel" --reviews "$reviews"
python3.11 -B -m unittest test_writing_review
```

The Python equivalent is `writing_review.report(panel, reviews)`. The panel directory holds `cases.jsonl`, `key.jsonl`, `contrast/proposals.jsonl` and `reference/proposals.jsonl`. The reviews directory holds the original [blind scorer](../literary-revision/BLIND.md) output with contrast on the left, reference on the right, and `--rubric prose --batch 1 --abstain-invalid-batch`. Use GPT-6.3 Astra or GPT-6.2 Astra at high effort. Preserve both presentation orders, the invalid-batch log and [all receipts](RECORDS.md).

Each response occupies one string with its own paragraph breaks. The check verifies the case and proposal bindings, prompt groups, label and word-count coverage, panel totals and matched-panel length rule. It reconstructs the anonymous requests, ballots, abstentions and decisions from the stored seeds and receipts. Check the original labels by replaying panel extraction from the pinned files before reporting. Scores and prompt identities cannot be independently recovered from prose alone.

## Reading a result

The `all` group covers the panel. The `genre`, `length` and `gap` groups break down the same pairs separately. `other` covers the length-matched genres. Length compares the published choice with the rejected response using whitespace word counts. Gap compares a one-point human score difference with larger differences. The `discarded` counts show how many invalid batches and ballots became abstentions.

| Fields | Interpretation |
| --- | --- |
| `n`, `prompts` | Response pairs and distinct generation prompts in this group |
| `wins`, `losses` | Both presentation orders selected the human-preferred response or both selected its rival |
| `ties`, `disagreements`, `abstentions` | Two ties, conflicting orders including a single tie, or at least one abstention |
| `human_agreement`, `net` | Wins divided by all pairs, and wins minus losses divided by all pairs |
| `order_agreements`, `order_agreement_n`, `order_agreement_rate` | Consistency between orders, counting stable ties and excluding pairs with an abstention |
| `longer_selected`, `shorter_selected` | Stable choices among unequal-length pairs |
| `length_only` | Always choose the longer response. Equal lengths give a tie and stay in the agreement denominator |
| `agreement_minus_length` | Reviewer agreement minus the length baseline's agreement on the same pairs |

Rates and differences are fractions. The `ci95` field covers net. Other interval names identify their estimates. Descriptive 95% intervals use 10,000 whole-prompt bootstrap samples with seed zero. Each draw retains all pairs in the sampled prompt within the group. The difference uses paired observations. Empty denominators and intervals with fewer than two prompts give null.

The published ratings cover aspects of writing beyond the English reading task. The compared texts can tell different stories. Agreement on these selected examples cannot establish a translation gain or isolate a causal effect of length.
