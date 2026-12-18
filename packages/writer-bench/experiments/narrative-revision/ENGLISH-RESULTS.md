# How often does our prose reviewer agree with a published human preference?

[Selection before evaluation](PROTOCOL.md#external-prose-reviewer-check) · [Input checks](WRITING-PAIRS.md) · [Vote reconstruction](WRITING-REVIEW.md) · [All aggregates](results/english.json)

**On the 37 length-matched story pairs, the primary reviewer stably agreed with the published choice in 19 cases. Choosing the longer text would also score 19.** On the more closely related genre pairs, length alone was a much stronger predictor than either reviewer. Treat the novel results as model preferences. Direct human reading of the proposals remains important.

We used the English release of [WritingPreferenceBench](https://huggingface.co/datasets/m-a-p/Writing-Preference-Bench/tree/676d7114ce37ad5d8eff5b39f3648b855730bf77) (Apache 2.0). The [authors](https://arxiv.org/abs/2510.14616) describe calibrated human ratings and agreement criteria. The release contains generated responses to writing prompts. Our blind test gives the judge two complete stories without the prompt. This changes the task. The published labels may reflect prompt fulfillment, originality, completeness and other properties our translation editor is not trying to alter. The two stories can have different plots. Treat this as a diagnostic of judgment under domain shift, with no official benchmark or translation score.

## Identical reading instructions in two orders

The columns show stable agreement, stable opposition and unresolved order differences. Both high-effort reviewers saw the same original text, separately randomized. No explicit ties or abstentions occurred. Every order disagreement stays in the denominator. The simple length policy always selects the version with more whitespace-delimited words. There were no equal counts.

| Panel | Pairs | Distinct prompts | GPT-6.3 Astra agree / oppose / split | GPT-6.2 Astra agree / oppose / split | Longer agrees |
| --- | ---: | ---: | ---: | ---: | ---: |
| Xianxia | 22 | 7 | 11 / 9 / 2 | 9 / 8 / 5 | 21 |
| Wuxia | 22 | 7 | 9 / 13 / 0 | 7 / 10 / 5 | 20 |
| Xuanhuan | 26 | 7 | 15 / 7 / 4 | 14 / 8 / 4 | 23 |
| Combined genre panel | 70 | 21 | 35 / 29 / 6 | 30 / 26 / 14 | 64 |
| Length-matched other fiction | 37 | 32 | 19 / 12 / 6 | 17 / 9 / 11 | 19 |

The 64 of 70 association was known when registering the diagnostic. The matched control restricts the length ratio to at most 1.1 across twelve other fiction tags. It cannot separate length effects from genre shifts. Among the 18 matched cases where humans favored the shorter story, GPT-6.3 Astra stably agreed eight times and GPT-6.2 Astra seven times. Even when both models prefer a draft, these data offer little basis to infer that professional editors will prefer it.

The difference in agreement rates relative to choosing the longer response was −41 percentage points for the primary model in the genre panel (95% prompt bootstrap −55 to −27), and zero points in the matched panel (−21 to +21). For the secondary model the respective differences were −49 (−62 to −35) and −5 (−26 to +15). These intervals describe sampling variability within the selected groups. They do not correct for the large task differences. Using only decisive pairs would inflate the apparent rate of agreement with the published label.

Both pinned files and panel bindings were checked on exact replay. The four evaluations used 428 decisions across 107 pairs, two directions, and two reviewers. Three CLI reconnects required retries with unchanged requests. All 431 attempts have usage records. No human label or preference decision was used in the editing of the novels.
