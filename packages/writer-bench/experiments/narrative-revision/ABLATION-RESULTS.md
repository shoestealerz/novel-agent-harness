# Where the last English gains came from

[D8j plan](ABLATION.md) · [Offline reconstruction](BYPASS.md) · [Replayed counts](results/ablation.json)

The English-only editor made the largest difference to prose. Its most attractive suggestions sometimes changed what the reader could infer. The bilingual check gave up some of that English advantage and recovered much of the local meaning preference. These are model judgments on reused search material.

## Stable preferences

Each pair uses the same 24 passages within its split. Wins and losses refer to the second version. A judgment must agree in both orders. All other results remain in the denominator. Reprise is the input to the English pass. Bypass accepts the same English suggestions subject to mechanical safeguards alone. Proofread also requires the bilingual veto and its source evidence.

| Split | First → second | Different passages | Prose W–L | Source W–L |
| --- | --- | ---: | ---: | ---: |
| Development | Reprise → bypass | 22 | 20–0 | 0–8 |
| Development | Bypass → proofread | 7 | 0–7 | 7–0 |
| Development | Reprise → proofread | 19 | 15–1 | 0–1 |
| Qualification | Reprise → bypass | 23 | 18–0 | 0–11 |
| Qualification | Bypass → proofread | 11 | 0–8 | 9–0 |
| Qualification | Reprise → proofread | 18 | 13–2 | 0–2 |

In development the local source reader favored the veto on all seven affected passages. With full chapter context it favored the veto on three, tied on three and split on one. In qualification both kinds of source reading favored the veto on nine of eleven affected passages, tying on the other two. The English reader split on three and preferred removing the veto on eight.

The material change audits from reprise found zero confirmed material introductions, zero material repairs and zero unresolved passages for either treatment in either split. One development bypass change attracted a minor concern. A source preference can reflect a nuance below the threshold for a verifiable factual error. A screen can also miss an issue. None of these comparisons establishes the correct treatment of a disputed phrase.

## What was accepted

| Split | Offered | Mechanically eligible | Further vetoes | Applied | English tokens | Bilingual tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | 52 | 37 | 9 | 28 | 278,639 | 310,056 |
| Qualification | 47 | 36 | 12 | 24 | 279,105 | 310,518 |

Some vetoes also failed mechanical checks. We count each blocked edit once, putting mechanical exclusions first. Every additional exclusion came from an explicit refusal. No otherwise eligible edit failed solely for missing evidence. The two token columns are input plus output of each stage, including cached input. No editing calls were repeated. The extra judgments and audits used 99 and 111 attempts respectively, with no failed calls.

A passage can contain several substitutions, so passage preferences need not identify which individual change helped. These comparisons used new anonymous draws and do not add arithmetically to the earlier fourth comparisons. The overall result gives a reason to retain an independent meaning check even when English alone would prefer more intervention. The [frozen test](PREREGISTRATION.md) still decides whether to recommend the complete recipe.
