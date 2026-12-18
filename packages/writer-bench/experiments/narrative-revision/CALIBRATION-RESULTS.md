# What the source reviewer can detect

[Panel selection and upstream release](EVIDENCE.md) · [Extraction](MQM.md) · [Offline reconstruction](CALIBRATION.md) · [Issue matching](CONCORDANCE.md) · [Aggregate data](results/calibration.json)

The public [WMT MQM data](https://github.com/google/wmt-mqm-human-evaluation) give us human judgments on real translation errors. This check uses Chinese news from 2020. It tests our model reviewers against those labels. It gives no direct score for editing a novel.

## Which translation did the reviewer prefer?

The positive panel pairs a version that all three raters approved with a different one that all three flagged for at least one major accuracy problem. They need not agree on which problem. The clean panel pairs two approved versions from disjoint documents. One example per document. Only choices that survive an order reversal count as wins. In the clean panel the first system in lexicographic order takes the reference slot.

| Panel | Model at high effort | Reference | Other | Tied | Split | Abstained |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Major issue, 29 | GPT-6.3 Astra | 26 | 1 | 0 | 2 | 0 |
| Major issue, 29 | GPT-6.2 Astra | 27 | 1 | 0 | 1 | 0 |
| Subset without fluency or style flags, 16 | GPT-6.3 Astra | 14 | 1 | 0 | 1 | 0 |
| Subset without fluency or style flags, 16 | GPT-6.2 Astra | 15 | 1 | 0 | 0 | 0 |
| Both approved, 29 | GPT-6.3 Astra | 4 | 4 | 19 | 2 | 0 |
| Both approved, 29 | GPT-6.2 Astra | 6 | 7 | 9 | 7 | 0 |

Both model versions stably preferred the approved version in the same 26 positive cases. On the clean panel the newer model still expressed a stable preference in eight pairs, the other in thirteen. Treat a relative preference as weak evidence of an actual error.

## Did the audit find the problem?

GPT-6.3 Astra separately screened and verified issues. It flagged 24 material or critical introductions across 22 of the 29 positive examples. GPT-6.2 Astra compared each finding with each of the three raters' category and span annotations. The table counts a passage once if any single finding matched the indicated number of raters.

| Positive panel | Any confirmed issue | At least one match | At least two | All three | Unresolved audit |
| --- | ---: | ---: | ---: | ---: | ---: |
| All 29 | 22 | 22 | 20 | 15 | 2 |
| Subset of 16 | 11 | 11 | 10 | 9 | 0 |

An independent close reading of the 24 objections found meaningful distinctions between errors in a single sentence. In one case the audit identified who could develop a business, while two raters marked the description of that business. In another it identified which title a team could defend, while two marked the unit used for another match. Neither counted at the two-rater threshold. Some omission marks have no explicit span. Inferring which fact they refer to is particularly uncertain. The table retains the model's original matches.

Among the 29 clean pairs, the audit found one material introduction and one repair. The introduction concerned whether work was unpaid. A human approval can coexist with a defensible objection. Conversely a successful comparison can miss the main reason a translation was marked down.

These enriched groups cannot estimate prevalence, unconstrained precision, literary creativity or safety in a new book. The published human labels, the model judgments of the anonymous pairs and the model matching step are different sources of evidence. The selection, scoring, and matching used 77 model calls in total, all with known usage. All original panel bindings, votes and matching outputs were replayed before reporting.
