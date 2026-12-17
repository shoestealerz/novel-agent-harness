# Checking a fluency reviewer against DITING

[D6b of the study design](../DESIGN.md) tests one question. When two English renderings of a webnovel sentence have clearly different manual fluency ratings, does the reviewer prefer the higher-rated rendering **in both orders**?

This is a local diagnostic derived from the [public DITING export](https://huggingface.co/datasets/NextGenWhu/DITING). It covers six reference sentences. The [published study](https://aclanthology.org/2026.emnlp-main.1959/) describes larger corpora and broader tasks. This subset cannot reproduce its scores or establish literary quality, source fidelity or performance on long chapters.

## Prepare and score

Run from this directory with Python 3.11 and its standard library. Preparation checks the exact file hash before creating a new directory outside Git. Keep the download, packet, key, votes and report private.

```sh
umask 077
private=$(mktemp -d)
curl -fLsS https://huggingface.co/datasets/NextGenWhu/DITING/resolve/682056ef302b5181f9dd05a25e6004a13490e315/data.json \
  -o "$private/diting.json"
python3.11 -B diting.py prepare --input "$private/diting.json" --out "$private/calibration"
python3.11 -B -m unittest -v test_diting.py
```

The input SHA-256 is `563e473f01671a9fccfad955f68bbceb6bb535f663c63d6b856d2e8a8ea5f865`. The expected `pairs.jsonl` SHA-256 is `3bb59248466c36b28968e10e1361211493d88d0e36fe7ac0e7610cff90e075cb`.

Use only `pairs.jsonl` in a separate reviewer process. Each line has `id`, `a` and `b`. Give the reviewer the two texts as quoted data in a fresh context per line, with the same fluency question and decoding settings. Keep IDs in the caller. Save one JSON object per completed presentation in `votes.jsonl`, for example `{"id":"<original id>","preference":"a"}`. Allowed preferences are `a`, `b`, `tie` and `abstain`. Extra fields are ignored. Omit missing responses, which remain in the planned denominator. Malformed lines, unknown IDs and duplicate votes fail analysis. The script makes no model calls.

```sh
python3.11 -B diting.py analyze --key "$private/calibration/key.json" \
  --votes "$private/votes.jsonl" > "$private/report.json"
```

## How the comparisons were constructed

- The [authors’ rubric](https://github.com/whunextgen/DITING/blob/1ede8784fe64d6f58592166aa9ba0d8bf68fb0f5/README.md#L41-L55) and [Table 7 of the paper](https://aclanthology.org/2026.emnlp-main.1959.pdf#page=20) put more fluent language higher. Two points indicate smooth usage, one point indicates minor awkwardness and zero indicates a disruptive problem. The export uses `fluency` alongside terminology fields across all six groups. Treat that field as an ordinal signal. The paper defines different criteria by task, so this alone cannot isolate English style.
- Of 129 outputs, 28 have one manual rating and 101 have two distinct raters. The latter agree exactly on 94 (93.1%), with 40 unanimous zeros, 39 ones and 15 twos. We discard all seven disagreements and three consensus rows containing model notes. This agreement describes the export. The raters and sentences recur.
- Strip surrounding whitespace, a leading `Answer:` marker and one surrounding pair of square brackets. Keep punctuation and residual source characters. Reject identical cleaned candidates. Group by exact `data.ground_truth`. No reference text, instructions, model names or ratings enter the packet.
- Order candidates within each score by SHA-256 of the version and row ID. In each group pair one unanimous two and three unanimous ones with four distinct unanimous zeros. Repeat once, cycling through available candidates and avoiding duplicate pairs. This yields 12 two-point and 36 one-point gaps. Each pair has the same underlying task instruction. These directions are **inferred from separate ratings**. The exported annotations contain individual ratings. Only eight of the 48 pairs share exactly the same two raters on both sides.
- One group has only four consensus candidates above zero. The first block across groups (`disjoint_core`) has 24 pairs with 48 distinct outputs. The full 48 pairs use 79 outputs, 17 of them twice. Two orientations yield 96 presentations. Hash each ordered pair of texts with the version for its opaque ID and sort by that ID. Keep `key.json` separate from the reviewer. Its checksum detects accidental changes.

## Reading the report

| Field | Meaning |
| --- | --- |
| `strict_success` | Primary diagnostic. Pairs correct in both orders divided by all scheduled pairs. Missing, undecided, position-dependent and consistently wrong pairs earn no credit. |
| `directional_agreement` | Correct presentations divided by decisive A or B votes. Always report this with `decisive`, `presentations` and the separate tie, abstention and missing counts in `choices`. |
| `reversal_stability` | Among pairs with two decisive votes, the fraction choosing the same underlying candidate twice, whether right or wrong. `always_a` and `always_b` count pairs where the preference follows position. |
| `stable_agreement` | Correct among stable, decisive pairs only. Report its denominator as `both_correct` plus `both_wrong`. An empty conditional denominator produces `null`. |

A reviewer always choosing A scores 50% directional agreement and zero strict success. A reviewer consistently favoring the worse text scores perfect stability and zero strict success. Compare the full result with `disjoint_core`, `by_gap` and `without_han`, which excludes the ten pairs containing a character in U+3400–U+9FFF. This sensitivity check tests for an obvious visual cue. Examine `by_group` and the range of strict success after dropping each group in turn. Interpret that range as a sensitivity check on six references. The sample is too small for a precise estimate of generalization. The sample deliberately excludes ties and one-versus-two preferences, so success here provides limited evidence about subtle changes to polished fiction.
