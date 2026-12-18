# Prepare displaced chapter pairs for confirmation

[D8a2](DESIGN.md#confirmation-pairing-failure) applies the [registered correspondence rule](PAIRING.md#correspondence-recovery) to a completed search. The command makes no model calls. It checks the pairing evidence before any sampler or editor uses the text.

## Verify and export

Use the two private [edition inventories](EDITIONS.md) used by the [locator](LOCATE.md). Keep each full range and its locator search separate. The files and search directory must be owner-only and outside Git. Choose a dedicated output directory outside Git. Run here with Python 3.11.

```sh
umask 077
python3.11 -B pair_runs.py --english "$EDITIONS/english.jsonl" --chinese "$EDITIONS/chinese.jsonl" \
  --matches "$SEARCH/matches.jsonl" --out "$PAIRS"
python3.11 -B pair_runs.py --english "$EDITIONS/english.jsonl" --chinese "$EDITIONS/chinese.jsonl" \
  --matches "$SEARCH/matches.jsonl" --out "$PAIRS" --offline
```

Supply one complete search of English and Chinese 111–195. Only if the first range falls short after alignment, run the procedure independently for 259–378. Each fits in one locator inventory. The command cannot establish that the first alignment fell short or authenticate the original EPUB bytes. Keep the [input commitments](PREREGISTRATION.md#inputs) and the original selection records.

The verifier checks both edition digests, member digests, the exact range, search settings, eligible candidates and opaque IDs. It reconstructs each batch of up to three English chapters with radius 18. It checks the GPT-6.3 Astra high request hashes, [receipts and usage](RECORDS.md), and the recorded assessments and evidence. Saved execution failures permit up to four matching retries. Every final match needs the original answer. A disagreement between the records stops publication.

## Interpret the private files

- `bindings.json` binds both inventories, the search configuration, match rows and the two output lists.
- `mapping.jsonl` records every English `chapter`, its exact Chinese `source` or null, `status` (`selected` or `excluded`) and `reason`. Selection here means the pair is available to the sampler. It can still fail window selection or alignment.
- `chapters.jsonl` gives the selected English chapter numbers and the two original paragraph arrays in order. Empty output means no qualifying run. Never concatenate the ranges to fill a gap.

An exact source must be unique within the permitted search, with separate literal opening and closing evidence in both languages. Exact pairs must advance strictly in both editions. The program checks the text of the quotes. The locator judged whether the events correspond.

| Reason | Meaning |
| --- | --- |
| `missing`, `absent`, `partial`, `unsupported` | Preserve the locator's exclusion |
| `same_number` | Same-number pairing was rejected in 111–195 |
| `shift_gap` | Drop the first pair of an adjacent run after a jump in Chinese numbering |
| `short_run` | Fewer than three consecutive pairs remain |
| `context` | Retain the first pair solely as predecessor context |
| `candidate` | The preceding English and Chinese numbers form the immediately preceding selected pair |

Suppose English 114–116 maps to Chinese 115–117 and English 117–120 maps to Chinese 119–122. Discard 117 to separate the runs. Retain 118 as context for 119. If the second run ended at 119, just two pairs would remain after the discard and neither would qualify.

The aggregate output counts `examined`, `exact` before exclusions, retained `runs`, `selected` including context, `candidates` before alignment and `exclusions` by reason. Use the [original sampler](SAMPLE.md) with `--split confirmation --start 112 --end 195 --count 32` on the first range. If needed use `--split custom --start 260 --end 378` with only the remaining count in a separate directory. The English chapter number and text stay fixed, preserving the deterministic windows. Keep all accepted observations and their existing alignment receipts.

Repeat the export command to finish an interrupted publication. Existing files must agree byte for byte. A missing earlier file under a later result stops the run. `--offline` requires all outputs and performs no writes. Run `python3.11 -B -m unittest -v test_pair_runs` for synthetic checks.
