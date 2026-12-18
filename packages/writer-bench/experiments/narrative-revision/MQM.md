# Professional error contrasts

[D4b](DESIGN.md) turns [the verified WMT20 release](EVIDENCE.md) into private controls. The code requires the two pinned files with all reviewer markup. It verifies the digests before selection. Each reference is a machine translation that all three professionals marked error-free. On the positive panel, contrast has a major accuracy error according to all three. On the negative panel both are independently accepted variants. The original review included document context unavailable to our passage reviewers.

```sh
umask 077
python3.11 -B mqm.py --mqm "$news" --issues "$issues" --out "$out"
python3.11 -B -m unittest test_mqm
```

The input paths correspond to the unedited [MQM ratings](https://raw.githubusercontent.com/google/wmt-mqm-human-evaluation/29acd6999aaea3586378c9dcb58d8cc4820cede3/newstest2020/zhen/mqm_newstest2020_zhen.no-postedits.tsv) and [source issues](https://raw.githubusercontent.com/google/wmt-mqm-human-evaluation/29acd6999aaea3586378c9dcb58d8cc4820cede3/newstest2020/zhen/mqm_newstest2020_zhen.source-errors.tsv). Keep both downloads and all outputs outside Git. The script writes two directories, positive and negative, with cases.jsonl, reference and contrast proposals, and a private key containing per-rater major accuracy subtypes and marked spans. Only the unmarked alternatives and Chinese source belong on ballots. Never pass the key to the editor or reviewer.

Use the [predeclared order and checks](PROTOCOL.md#external-controls). A machine finding counts as detection of the professionally identified problem only after checking the actual discrepancy. Omission evidence can have empty marked spans. Distinguish finding a problem from preferring one of two good translations. The 29 positives are selected for agreement and represent a small, unusually clear subset of Chinese news.
