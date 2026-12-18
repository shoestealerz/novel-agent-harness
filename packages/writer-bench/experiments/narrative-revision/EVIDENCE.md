# Independent evidence for Chinese-to-English revision

[Design, D4](DESIGN.md#diff-plan) · Release checks on 18 December 2026 UTC · [Previous benchmarks](../literary-revision/BENCHMARKS.md)

**Two tests are feasible without registration.** DiscoX supplies 27 expert checks across two Chinese fiction excerpts. From a separate WMT release we selected 29 pairs of English news translations where three professionals agreed on a major difference in accuracy. Use the first test to examine specific editing decisions and the second to check whether a bilingual reviewer detects real mistakes.

We verified the public files and the selections below. This audit did not run an editor or reviewer. Keep these examples out of prompt development. Freeze the methods before running them, keep the upstream text private and publish only aggregate results. Public examples could have appeared in model training.

## Can an edit meet an expert’s requirements for a literary passage?

[Zhao et al.](https://proceedings.iclr.cc/paper_files/paper/2026/file/d6b903d62b6a8fb40df8c1dec037ed12-Paper-Conference.pdf) describe how experts identified translation challenges and refined their criteria after testing models. In the [ByteDance-Seed DiscoX release](https://huggingface.co/datasets/ByteDance-Seed/DiscoX), `reference_list` contains those criteria. The release omits English drafts and scores for individual translations. The dataset card lists [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [code repository](https://github.com/ByteDance-Seed/DiscoX) lists Apache 2.0 separately.

Of 200 tasks, five carry the fiction label `小说`. Three start in English. Use the two below for Chinese → English. Score the three Chinese essays (`散文`) separately.

| Genre | Prompt ID | Nonblank source lines | Numbered criteria |
| --- | ---: | ---: | ---: |
| Fiction | 26 | 28 | 9 |
| Fiction | 79 | 24 | 18 |
| Essay | 1 | 4 | 5 |
| Essay | 51 | 11 | 14 |
| Essay | 86 | 12 | 7 |

1. Give an independent translator only `ori_text` and a fixed brief to produce a first English draft with stable paragraph boundaries. Retain the complete draft even if it looks unusually good or poor. Log this translation cost separately. An unusable draft counts as a failure.
2. Run the incumbent and candidate on that same draft with the same available Chinese evidence. Include the unchanged draft as a control. Hide the rubrics from every drafting, editing and selection step.
3. After freezing outputs, have a blinded bilingual reviewer check each numbered criterion against the complete source and each version. Allow *met*, *missed* and *uncertain*. Require passage evidence and distinguish a required rendering from a suggested example. Record a repair only for *missed → met* and a loss only for *met → missed*. Keep unresolved transitions visible. Report the full table per excerpt.
4. Review prose quality and changes in meaning outside the rubric separately. If the scorer is a model, describe the result as model assessment against expert criteria. These are two deliberately difficult excerpts. The 27 checks share context and cannot establish an average effect across books.

<details>
<summary>Verify the literary counts with Python 3</summary>

Supply the pinned [discox.json](https://huggingface.co/datasets/ByteDance-Seed/DiscoX/resolve/f6d3d51d0c37ed9052ff65e78bf6cd55b815c2aa/discox.json) as the first argument. The script prints metadata only.

```python
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

raw = Path(sys.argv[1]).read_bytes()
assert sha256(raw).hexdigest() == "ed6c553b35149e7dcd8bed800bc0c87d99758fe8d1aef43c5af0fe90924bc643"
items = {row["prompt_id"]: row for row in json.loads(raw)}
assert len(items) == 200
for i in ("26", "79", "1", "51", "86"):
    row = items[i]
    assert row["prompt"].startswith("翻译，中文翻译成英文")
    points = row["reference_list"].splitlines()
    numbers = [int(re.match(r"考点\s*(\d+)", p)[1]) for p in points]
    assert numbers == list(range(1, len(points) + 1))
    print(i, row["Secondary_Domain"], sum(bool(p.strip()) for p in row["ori_text"].splitlines()), len(points))
```

</details>

## Can the bilingual reviewer detect a known error in meaning?

[Freitag et al.](https://aclanthology.org/2021.tacl-1.87.pdf) had professional translators mark errors in document context. The Chinese-to-English WMT 2020 news release has 2,000 positions in 155 documents. Each position has eight machine translations and two human versions assessed by the same three raters. This is different material from the [2023 post-editing sample](../translation-improvement/transfer/README.md).

Use the [release with annotator edits removed](https://github.com/google/wmt-mqm-human-evaluation/commit/2fec9a7c61158fdcf6f2a10ee6b153fb46a6a706). Remove span markers, exclude human translations and skip the 50 source positions flagged in the source-error file. For a pair to qualify, all three raters must have recorded no error for one translation and at least one major accuracy error each for the other. We infer the preference from those separate assessments.

| Selection | Positions remaining |
| --- | ---: |
| After excluding source issues | 1,950 |
| Both unanimous conditions met on the same source | 38 |
| Same conditions hold wherever the chosen text recurs among systems at that position | 34 |
| First eligible position per document | **29** |

The duplicate check matters. A system can receive unanimous approval while a second system producing the same segment receives a major error flag. Other parts of the translated document can differ. Keep the lowest eligible position number in each document, then the alphabetically first qualifying system on each side.

The final panel has 29 different sources and 58 distinct English texts. Raters agree on at least one major accuracy subtype in 26 pairs, comprising 22 mistranslations, three omissions and one addition. In three pairs they disagree on the subtype. **16 of the 29** flawed translations received no fluency or style flags. The approved output is longer in 12 pairs, shorter in 12 and the same length in five, using whitespace-delimited words.

Present only the unmarked Chinese and two English versions in both orders, with opaque labels. Count stable agreement, stable reversal, ties, order disagreement, abstention and failure over all 29 pairs. Show the 16 without fluency or style flags separately. Reviewers see less context here than the professionals did. These deliberately stark news contrasts say little about choosing between two fluent literary versions.

For a separate test of editing, run both editors on each version independently without the competing translation or labels. Measure exact preservation on the approved side. For changes on either side, use fresh blinded bilingual review of repairs and new errors. The original judgments apply only to the released text. Neither textual similarity nor an edit count can certify a repair.

<details>
<summary>Reproduce the 29 pairs with Python 3</summary>

Use the [MQM table](https://raw.githubusercontent.com/google/wmt-mqm-human-evaluation/29acd6999aaea3586378c9dcb58d8cc4820cede3/newstest2020/zhen/mqm_newstest2020_zhen.no-postedits.tsv) and [source issues](https://raw.githubusercontent.com/google/wmt-mqm-human-evaluation/29acd6999aaea3586378c9dcb58d8cc4820cede3/newstest2020/zhen/mqm_newstest2020_zhen.source-errors.tsv) as the first and second arguments. The [upstream repository](https://github.com/google/wmt-mqm-human-evaluation) carries an [Apache 2.0 license](https://github.com/google/wmt-mqm-human-evaluation/blob/main/LICENSE). The selector prints counts only. The key combines `doc` with the integer `doc_id` column, which numbers positions within the document.

`panel` holds the private selection. The digest fixes the ordered document, position and two system IDs. `source[k]` and `target[k, name]` hold unmarked text. Shuffle and mask identities before presentation.

```python
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import sys

def read(path, digest):
    raw = Path(path).read_bytes()
    assert sha256(raw).hexdigest() == digest
    for line in raw.decode().splitlines()[1:]:
        yield line.split("\t")

def unmark(s):
    return s.replace("<v>", "").replace("</v>", "").strip()

mqm = read(sys.argv[1], "10ae3522e3a675b42171d2e00de3c00e7faad670cd6b526456ddd468f62b4961")
issues = read(sys.argv[2], "86a9a321bc56b97078a250a56e3dcc2229e4a0c8096db64ed202407cfde8efce")
skip = {(row[1], int(row[2])) for row in issues}
source, target = {}, {}
votes = defaultdict(lambda: defaultdict(list))
for name, doc, pos, _, rater, zh, en, category, severity in mqm:
    k = doc, int(pos)
    if k in skip or name.startswith("Human-"):
        continue
    source.setdefault(k, unmark(zh))
    target.setdefault((k, name), unmark(en))
    assert source[k] == unmark(zh) and target[k, name] == unmark(en)
    votes[k, name][rater].append((category, severity))

machines = {name for k, name in votes}
assert (len(skip), len(source), len(machines), len(votes)) == (50, 1950, 8, 15600)
panel = {}
raw_pairs = stable_pairs = 0
for k in sorted(source):
    assert len({tuple(sorted(votes[k, n])) for n in machines}) == 1
    labels = {}
    for name in machines:
        reviews = votes[k, name].values()
        assert len(reviews) == 3
        clean = all(r == [("No-error", "no-error")] for r in reviews)
        major = all(any(c.startswith("Accuracy/") and s == "Major" for c, s in r)
                    for r in reviews)
        labels[name] = (clean, major)
    raw_pairs += all(any(side) for side in zip(*labels.values()))

    def candidates(side):
        veto = {target[k, n] for n in machines if not labels[n][side]}
        return sorted(n for n in machines if target[k, n] not in veto)

    good, bad = candidates(0), candidates(1)
    if good and bad:
        stable_pairs += 1
        panel.setdefault(k[0], (k, good[0], bad[0]))

manifest = "".join(f"{d}\t{i}\t{g}\t{b}\n" for (d, i), g, b in panel.values())
assert sha256(manifest.encode()).hexdigest() == "fee48d0505ba6d08c656766a81c33a151ad23c887a8c34b96b718a7ecec942be"
print(raw_pairs, stable_pairs, len(panel))
```

</details>

## When is context worth testing?

[Bissenbayeva et al.](https://www.mdpi.com/2078-2489/17/12/1264) studied omitted referents in two Chinese novels and a short story. Their [Zenodo release](https://doi.org/10.5281/zenodo.24049992) lists [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and provides coded judgments. Its [README](https://zenodo.org/records/24049992/files/README.txt) explains why the full source, English versions and model translations are absent. The records support a reanalysis of the published counts. Running an editor requires the underlying texts.

We regrouped the [847 annotation rows](https://zenodo.org/records/24049992/files/zero_anaphora_annotations%20%285%29.csv) by how much evidence the isolated sentence contained. We kept rows with `primary=True`, `translator=model` and `acc` other than `missing`, then paired the sentence and paragraph conditions by `case` and `model`. Only `correct` counts as success. Excluding three incomplete pairs left 354 comparisons across 119 cases.

| Antecedent in the sentence (`iso`) | Complete pairs | Both correct | Context fixed | Context broke | Both failed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Present | 304 | 302 | 1 | 1 | 0 |
| Partial | 12 | 5 | 3 | 1 | 3 |
| Absent | 38 | 28 | 10 | 0 | 0 |

The 38 pairs with an absent antecedent cover only 13 distinct source cases. The authors selected difficult examples and several cases shared a model request. They studied translation from scratch. For a revision test, fix the draft and vary access to surrounding text. Track repairs where an actor was recoverable only in context, new errors where the sentence already supplied the actor, and unjustified certainty where even the longer passage permits several readings.

## A closer chapter test with additional permissions

The [BWB documentation](https://github.com/EleanorJiang/BlonDe/blob/af187136c6451a32fba0b93d17c960d3a76e4af1/README.md#annotation-format) describes Chinese source (`chs_re.txt`), machine draft (`mt_re.txt`), professional post-edit (`pe_re.txt`), reference (`ref_re.txt`) and error annotations (`an.txt`). [Jiang et al.](https://aclanthology.org/2023.acl-long.435.pdf) report discourse annotations on 80 chapters drawn from six web novels. The [corpus terms](https://github.com/EleanorJiang/BlonDe/blob/af187136c6451a32fba0b93d17c960d3a76e4af1/TERMS_OF_USE) restrict use to education and research, treat use as acceptance and flag separate rights in crawled material. We checked documentation only. The corpus contents and alignment remain unverified here.

With authorized access, first verify document identities, book overlap, file coverage and sentence alignment. Reserve whole books and edit only the machine drafts with Chinese context. Hide the professional edits and annotations until scoring. Use marked ellipsis and ambiguity cases to locate potential repairs, and check speaker attribution across turns. Have independent readers adjudicate valid alternatives and new errors. Report by book, since chapters of one novel can share the very terms under test.

[GuoFeng’s conditions](https://github.com/longyuewangdcu/GuoFeng-Webnovel#copyright-and-licence) require registration, specify noncommercial research and restrict modification and redistribution. We did not register or use that corpus.
