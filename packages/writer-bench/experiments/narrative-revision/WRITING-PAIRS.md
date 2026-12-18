# English preference panels

[D6e5](DESIGN.md#external-english-reading-calibration) prepares two private samples from [WritingPreferenceBench](https://huggingface.co/datasets/m-a-p/Writing-Preference-Bench/tree/676d7114ce37ad5d8eff5b39f3648b855730bf77). See the [registered selection](PROTOCOL.md#external-prose-reviewer-check) for the authors, exact release hashes and tags. The original ratings consider more than the prose. Agreement on these English stories can help assess a reviewer, but cannot establish a gain in translation quality.

Set `DATA` to the directory containing `WP_bench_english-1.json` and `WP_bench_english-2.json` and `OUT` to a private directory outside Git. The command runs offline. It verifies each file's SHA-256 digest and 600-row count before publishing either sample.

```sh
umask 077
python3.11 -B writing_pairs.py --data "$DATA" --out "$OUT"
python3.11 -B -m unittest -v test_writing_pairs
```

| Folder | Selection | Pairs | Prompts | Chosen longer |
| --- | --- | ---: | ---: | ---: |
| `genre` | All xianxia, wuxia and xuanhuan pairs | 70 | 21 | 64 |
| `matched` | Twelve other tags, longer response at most 110% of shorter | 37 | 32 | 19 |

## Private file contract

Read file 1 followed by file 2, preserving release order. Count words by Python's whitespace split and include the exact 110% boundary in either direction. Each response remains a single string with CRLF converted to LF. Different stories can have different numbers of paragraph breaks. Each panel requires distinct response texts, a one-to-one prompt and UUID mapping, and strictly higher scores on the chosen side.

- `cases.jsonl` contains the chosen English response in a one-element list. Each prompt gets a chapter number starting at one in first-occurrence order within its panel. The case ID is `digest([position, chosen, rejected, tag])[:20]`, using the one-based position in the combined 1,200 rows, the two normalized texts and the original Chinese tag. Empty Chinese evidence uses `chinese=[]`, `zh_start=1` and `zh_focus=[1,0]`.
- `reference/proposals.jsonl` holds the chosen responses with status `unchanged` and zero changed documents per row. `contrast/proposals.jsonl` holds the rejected responses with status `edited` and one changed document per row. Both are bound to the complete case digest.
- `key.jsonl` records only `id`, `chapter`, `genre`, `chosen_words`, `rejected_words` and `gap`. Genre is `xianxia`, `wuxia`, `xuanhuan` or `other`. Gap is the chosen score minus the rejected score.

For the [blind prose task](../literary-revision/BLIND.md), supply contrast on the left and reference on the right, one pair per request in both orders. Keep the key separate. No generation prompts, writer identities, scores, labels or word counts belong on reviewer cards. Retain both panels for exact replay. A rerun refuses to replace different output.
