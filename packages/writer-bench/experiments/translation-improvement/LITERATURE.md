# How to evaluate an edit to translated fiction

Study D2 · 17 December 2026 · [Design and private splits](DESIGN.md)

**The primary control is a good direct edit of the same passage by the same model.** Keep the unchanged English alongside it. A new method must show what it fixes, what it damages, and what it costs. A polished draft can have very little room for improvement.

Start with three distinct questions.

| Question | Evidence available | Appropriate claim |
| --- | --- | --- |
| Does the English read better while keeping the same story? | English draft and revision, with preceding context | English revision quality and preservation of the supplied account |
| Did the editor correct the translation? | Independently checked Chinese context, English draft and revision | Which source meanings were recovered, lost or left unresolved |
| Does the method repair known problems without damaging clean prose? | Paired clean and deliberately corrupted passages written for the test | Repair and preservation rates for the tested phenomena |

These questions map to *Reverend Insanity* 1–700, the bilingual *Mirror Legacy* sample, and synthetic controls respectively. Without the Chinese text, a reviewer cannot confirm the translator’s choice of referent or idiom. The two novels differ in more than source availability. Estimate the effect of Chinese evidence by running **the same Mirror Legacy passage with and without it**.

## What to try first

1. **Edit a small passage with enough context to resolve it.** [Tan et al., ACL 2026, §§3–5](https://aclanthology.org/2026.acl-long.268.pdf) compared nine combinations of translation and revision granularity. Drafting a document and then asking for general improvements one segment at a time worked well, with stronger gains in fluency than accuracy. None of their seven directions end in English, so the effect needs testing here. Hold the available evidence fixed and vary the size of the editable span. Keep whole-chapter trials to catch repetition, truncation and gradual changes in voice.
2. **Compare simple revision with targeted correction.** [Ki and Carpuat](https://aclanthology.org/2024.findings-naacl.265/) found post-editing gains including Chinese → English, with mixed returns from more detailed error feedback in prompts. [Diagnose, Then Repair](https://aclanthology.org/2026.acl-industry.115.pdf) reported gains from a two-stage system that restricted changes to diagnosed spans in e-commerce translation from English. Test a specific, evidence-backed change against general revision. Charge the diagnostic pass to the method. An independent reviewer can then [compare each proposed repair to its unchanged passage](https://aclanthology.org/2025.coling-main.374/).
3. **Allow the editor to leave good writing alone.** In [three English → Dutch short stories](https://aclanthology.org/2024.ctt-1.7/), ChatGPT varied vocabulary more, fixed fewer errors and introduced more problems than professional editors. A [professional literary workflow study](https://aclanthology.org/2022.eamt-1.13/) also found different kinds of changes during post-editing and later monolingual revision. Keep source repairs and optional stylistic changes distinguishable. Score the effect of each pass.
4. **Test whether context changes the right decision.** [Paragraph-level literary MT](https://aclanthology.org/2023.wmt-1.41/) reduced errors relative to sentence-by-sentence translation across 18 directions, including Japanese → English. Omissions persisted. In a [study of omitted referents in Chinese fiction](https://www.mdpi.com/2078-2489/17/12/1264), errors concentrated where the antecedent lay outside the sentence. Only one truly ambiguous case survived adjudication, and the estimated benefit of context depended on the statistical analysis. Include both recoverable and deliberately unresolved subjects. A longer prompt alone proves little.
5. **Treat a term as a decision about a specific book.** [Ryogawa’s account of translating Chinese web fiction](https://www.wuxiaworld.com/page/every-word-by-hand-a-qa-with-ryogawa) illustrates how two authors can use Daoist vocabulary differently. [Wuxiaworld’s terminology revision](https://www.wuxiaworld.com/announcements/gateway-of-immortality/term-changes) shows how an editorial decision can affect earlier chapters. In a chronological test, retain the decision available at that point, flag uncertainty and record later corrections as a separate operation. Never consult future chapters to score an earlier decision.

## Where existing benchmarks help

The following resources answer different questions. The access notes describe the versions checked for this review. Keep upstream data separate from this repository. Treat repurposed translation tasks, changed prompts and subsets as [local diagnostics](../../BENCHMARK_DESIGN.md).

### Closest matches for Chinese web fiction

| Resource | What to borrow | Boundary and access |
| --- | --- | --- |
| [GuoFeng v1, WMT literary task](https://www2.statmt.org/wmt24/literary-translation-task.html) | Chinese → English professional translations. The 22,567 training chapters cover 179 novels. Its two test conditions distinguish unseen chapters of familiar books from entirely different books. | This is a translation task. Some sentences have no alignment. The task page specifies registration and noncommercial research use. A held-out chapter in this study tests the familiar-book case. |
| [BWB annotated test set](https://aclanthology.org/2023.acl-long.435/) and [BlonDe](https://github.com/EleanorJiang/BlonDe) | 80 Chinese → English test chapters with discourse annotations. Track the speaker of a quotation, who a pronoun refers to, the entity being discussed and the term used for it. | The splits keep books separate. A name count can survive a speaker swap. [BWB terms](https://github.com/EleanorJiang/BlonDe/blob/main/TERMS_OF_USE) specify education and research. Distinguish the corpus from the MIT code. |
| [DITING, EMNLP 2026](https://aclanthology.org/2026.emnlp-main.1959/) | Chinese → English web fiction. Separate idioms, ambiguous word senses, terminology, tense, omitted pronouns and culturally sensitive renderings. Omitted pronouns remained difficult even for strong systems. | Sentence-level. Public materials have substantial coverage limits detailed below. Use these phenomena to write new cases. |
| [NAtIveLong](https://huggingface.co/datasets/IndexTeam/NAtIveLong) | Chinese → English at five source lengths from 4K through 64K tokens. Report completed cases, finish reasons and quality separately by length. | 84 cases per corpus drawn from BWB and GuoFeng training books. Project-specific held-out books. Public indices and scoring code require separately sourced text. |
| [Liaozhai](https://aclanthology.org/2025.emnlp-main.1744/) | Compare what professional translators explain outside the story. Their choices varied, and translator notes helped comprehension. Preserve an allusion in the prose and route an optional explanation separately. | Chinese classics → English. [Annotations](https://github.com/sherrieshen/liaozhai) and [CC BY-NC-SA 4.0 terms](https://github.com/sherrieshen/liaozhai/blob/main/LICENSE). Evaluate a note only if the task asks for one. |
| [DANMEI-EPV](https://aclanthology.org/2026.findings-emnlp.512.pdf) | Test when English wording makes speakers sound alike, weakens a loaded expression or removes a hedge. | Deliberately selected hazards. The hedge subset comes from public statements. Its proportions do not estimate rates in fiction. The [linked repository](https://github.com/deblinaml/EMNLP-danmei-epv) was empty when checked. |

**Check the book list before claiming independence.** The [HSC Wuxia 200K card](https://huggingface.co/datasets/hsilvosa/hsc-wuxia-200k) lists *Reverend Insanity* among three sources. Exclude it as fresh confirmation here. A private split protects against tuning in this study. Prior exposure during model training remains unknown.

**Check the downloadable artifact before budgeting a run.** The [final DITING paper, footnote 4 and ethics section](https://aclanthology.org/2026.emnlp-main.1959.pdf) describes over 18,000 pairs and a 1,440-pair MetricAlign evaluation. It withholds the original novel text. The [repository summary](https://github.com/whunextgen/DITING) still describes 300 MetricAlign pairs. We inspected the [pinned GitHub sample](https://github.com/whunextgen/DITING/blob/1ede8784fe64d6f58592166aa9ba0d8bf68fb0f5/data/data-sample.json) and [Hugging Face dataset](https://huggingface.co/datasets/NextGenWhu/DITING) at revision `682056ef302b5181f9dd05a25e6004a13490e315`. The GitHub sample and Hugging Face `data.json` parsed to the same 129 records with 23 model names, seven distinct instruction strings, six distinct `ground_truth` strings and 230 annotation entries. Instructions point to book, chapter and sentence locations. Several outputs share the same source. Count them together when estimating uncertainty. At most, use the sample to prototype a judge that can work with those fields.

### Controls for revision and transfer

| Resource | Useful comparison | Interpretation |
| --- | --- | --- |
| [Collaborative Translation Collection](https://aclanthology.org/2024.wmt-1.110/) | Chinese → English drafts, human edits, model edits and human error annotations. The [release](https://github.com/google-research/google-research/blob/master/collaborative_tr_collection/README.md) supports the audit below. | Closest public match for the operation. News, reviews and manuals lack the literary setting. The README links a download and citation. Keep text upstream. |
| [Korean discourse challenge](https://aclanthology.org/2025.coling-main.110/) | Korean → English. We checked all six [JSONL files](https://github.com/minseye/korean-english-context-aware-translation-dataset) at `c378f89be4a085d51bc8b1c538683d6b56749be2`. Each has 100 cases. Give the editor `source` plus one fixed draft field such as `zeroShot`. Withhold `humanTranslation`, competing translations and category. | [CC BY 4.0](https://github.com/minseye/korean-english-context-aware-translation-dataset/blob/main/LICENSE). Test slang, implication, figurative language, idioms, polysemy and omitted arguments. An independent human version may use a different but valid phrasing. |
| [Lost in Morphology, WMT26](https://aclanthology.org/2026.wmt-main.89/) | Korean → English, 3,536 items. Check evidentiality, stacked particles and endings even if the basic event survives. Validate each judge on the contrasts it will score. | A linguistic challenge suite. Borrow the test design. The paper reports one candidate judge could barely discriminate on wordplay. |
| [NICT QE/APE](https://paraphrasing.org/~fujita/resources/NICT-QEAPE.html) | Japanese → English is one of three available directions. It provides actual draft grades and human post-edits. Compare unchanged and corrected drafts in the same domain. | Public ZIP under CC BY-NC-SA 4.0. Travel and hospital speech from a phrase-based system. Useful for validating the evaluation pipeline. |
| [Japanese discourse challenge](https://aclanthology.org/2020.lrec-1.457/) and [Style25](https://aclanthology.org/2026.wat-1.3/) | Contrast two preceding turns that change an omitted Japanese subject in English. Separately vary deference, directness or emotion and inspect the effect on voice. | The [NTT license](https://github.com/nttcslab-nlp/discourse-mt-test-sets/blob/main/LICENSE.txt) limits use. [Style25](https://aclanthology.org/2026.wat-1.3.pdf) uses subtitle material. Write original dialogue tests. |
| [EditEval](https://aclanthology.org/2024.conll-1.7/) and [reading comprehension for meaning preservation](https://aclanthology.org/2024.tacl-1.24/) | English-only. Separate coherence, fluency and paraphrase tasks. Ask the same answerable questions before and after an edit. Include questions that should remain unanswerable. | [EditEval code](https://github.com/facebookresearch/EditEval) downloads component datasets separately. The reading study concerns simplification. Neither measures Chinese fidelity. |

**Language direction matters.** The [WMT24 quality-informed post-editing task](https://www2.statmt.org/wmt24/qe-subtask3.html) covers English → Hindi and Tamil. [LITEVAL](https://aclanthology.org/2025.naacl-long.548.pdf) includes English → Chinese, with German → English as its only English target direction. Both inform the protocol. [LiTERatE](https://literate.readomni.com/methodology) covers all three target directions of interest but supplies terms derived from the human version and some following context. Those conditions would leak information here.

## Public data audit before a model run

An editor can legitimately leave many sentences unchanged. To estimate how much that matters, we inspected the published variants in [Liu et al.’s release](https://github.com/google-research/google-research/blob/master/collaborative_tr_collection/README.md). A separate comparison in [their Table 3](https://aclanthology.org/2024.wmt-1.110.pdf) shows why draft strength matters. The average human error penalty for the mid-ranked system fell from 3.98 to 2.45 after LLM refinement. The top-ranked WMT system went from 2.22 to 1.94. The larger gain still left a weaker final translation.

The Chinese → English files contain 1,976 aligned lines. The human Multidimensional Quality Metrics (MQM) table covers 1,175 positions across 179 documents. Joining by document and within-document position yields 676 review, 376 news and 123 manual segments. Using `globalSegId` as a row number selects the wrong raw text.

| Initial draft | Exact copies after one professional edit | Exact copies after LLM refinement |
| --- | ---: | ---: |
| New professional translation | 585 / 1,175 | 950 / 1,175 |
| Top WMT system | 345 / 1,175 | 1,043 / 1,175 |
| Mid-ranked WMT system | 169 / 1,175 | 769 / 1,175 |

These counts reflect the released drafts and revisions. They measure how much text survived untouched, without evaluating whether a change helped.

**Even an identical passage can receive different labels.** The top WMT draft and its LLM revision were identical on every released line of 95 documents. Across their 545 reviewed positions, the annotations differed 62 times on the presence of a minor or major target error and 27 times on the presence of a major error. Treat this as variation in one release. The rater identifier matched within each pair. Count identical outputs as ties for preference. Use hidden repeats to measure judgment noise and preserve disagreement for audit.

<details>
<summary>Reproduce the counts with Python 3 and the upstream ZIP as the first argument</summary>

Read the archive in place. Use exact English strings after splitting lines. Only the source alignment check removes markup, escaping and whitespace. Split on the first nine tabs only. In this release 102 lines contain additional tabs after the severity field. Exclude attention checks and source issues from the target error flags.

```python
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import re
import sys

path = Path(sys.argv[1])
assert sha256(path.read_bytes()).hexdigest() == "f990cf9938dcaef1d96f3b027ca43f6fbdaf75205b4a79328aac4e71e74312a8"
archive = ZipFile(path)

def lines(name):
    return archive.read("wmt23_collaborative_collection_release/" + name).decode().splitlines()

def clean(text):
    if text.startswith('"') and text.endswith('"'):
        text = text[1:-1].replace('""', '"')
    return re.sub(r"</?v>|\s+", "", text)

docs = defaultdict(list)
for i, row in enumerate(lines("data/zh-en.metadata")):
    docs[row.replace("\t", "_") + ":zh-en"].append(i)
sources = lines("data/generaltest2023.zh-en.src.zh")
flags = defaultdict(set)
raters = defaultdict(set)
for row in lines("mqm/mqm_generalMT2023_zhen.tsv")[1:]:
    system, doc, segment, _, rater, source, _, category, severity, _ = row.split("\t", 9)
    i = docs[doc][int(segment) - 1]
    assert clean(source) == clean(sources[i])
    if severity == "HOTW-test":
        continue
    raters[system, i].add(rater)
    errors = flags[system, i]
    if category != "Source issue" and severity in ("major", "minor"):
        errors.add(severity)

reviewed = {i for _, i in flags}
assert len(reviewed) == 1175 and len(flags) == 11 * len(reviewed)
for name in ("Google", "best-wmt", "mid-wmt"):
    draft, human, machine = [
        lines(f"data/generaltest2023.zh-en.ref.ref-{name}{suffix}.en")
        for suffix in ("", "-edited", "-llmrefine")
    ]
    assert len(draft) == len(human) == len(machine) == len(sources) == 1976
    print(name, [sum(draft[i] == candidate[i] for i in reviewed) for candidate in (human, machine)])
    if name == "best-wmt":
        same = [ids for ids in docs.values() if all(draft[i] == machine[i] for i in ids)]
        ids = {i for group in same for i in group if i in reviewed}
        assert all(raters["best_wmt_mt", i] == raters["best_wmt_LLMRefine", i] for i in ids)
        pairs = [(flags["best_wmt_mt", i], flags["best_wmt_LLMRefine", i]) for i in ids]
        print(len(same), len(pairs), sum(bool(a) != bool(b) for a, b in pairs),
              sum(("major" in a) != ("major" in b) for a, b in pairs))
```

</details>

For an external comparison, sample **documents** before selecting judged rows. Give the editor only the selected draft and appropriate source context. Hide all alternative versions, ratings and span markers. Compare against a direct edit on the same rows. The supplied MQM labels describe the released outputs. New revisions require new judgments.

## Probes worth adding to a xianxia evaluation

An original example illustrates the limits of terminology checks.

> 据说三长老未必肯借出第二枚印。
>
> Word was that the Third Elder might be unwilling to lend the second seal.

“The Third Elder refused to lend the second seal” retains the rank, object and ordinal. It turns a rumor into a fact and uncertainty into a completed refusal. A useful review asks who vouched for this, whether a decision has already happened and which seal is at stake. The report has no named source, no decision is established and the object is the second seal.

| Probe | Construct a difficult pair | Measure |
| --- | --- | --- |
| Speaker and subject | Keep the same names but reverse who owes a debt. In another case either actor could have spoken. | Correct actor when recoverable, unjustified disambiguation when unresolved |
| Scope and status | Change “at most three” to “three,” an ordinal to a quantity, a proposed promotion to an achieved rank, or a borrowed item to a gift. | Errors introduced or repaired per opportunity, including units and modality |
| Terms and aliases | Include a rank used as direct address, its formal name in narration and an ordinary use of the same word. Add an irrelevant glossary entry as a distractor. | Retrieval coverage on applicable occurrences, then correct use given retrieval and false substitutions elsewhere |
| Voice and imagery | Pair intentional ritual repetition with accidental duplication. Contrast an insult, a deferential request and neutral narration. | Clean cases left intact, changed force or imagery, actual reader preference |
| Omission and invention | From one clean passage, remove one meaningful condition or insert one plausible unsupported condition. Also make a faithful shorter alternative. | Judge detection by error type, false alarms on compression, repair without collateral change |
| Long chapters | Put a necessary event near each boundary and in the middle. Include a dialogue callback in a later passage. | Completion by position, duplicated and missing events, cross-window repetitions, consistency with previously available facts |

These probes separate mechanisms that can otherwise produce the same score.

- **Finding terms and using them are different operations.** [WMT26 terminology](https://aclanthology.org/2026.wmt-main.51/) separated dictionaries from bilingual examples. [Traditional Chinese → English](https://www2.statmt.org/wmt26/terminology.html) participated only in the example-based finance track. For fiction, compare approved terms with no terms and with relevant earlier passages. [TermJudge](https://aclanthology.org/2026.wmt-main.6/) provides a useful pattern for reviewing valid variation when exact matching fails.
- **Coverage starts from the input.** Check each supported proposition against the output, then reverse the check for unsupported additions. [QEbreak](https://aclanthology.org/2026.wmt-main.109/) found that both reference-based and reference-free learned metrics could underweight omissions. [ACES](https://aclanthology.org/2025.cl-1.4/) shows that metric failures depend on error type. Validate the evaluator using independent contrasts before trusting a gain.
- **Alignment is a separate source of error.** For bilingual review, work from a complete scene or align groups of sentences, retain unmatched spans and check both ends manually. [SEGALE](https://aclanthology.org/2025.emnlp-main.1645/) illustrates scoring across different sentence boundaries. Treat suspicious gaps as candidates for inspection. An English paragraph can legitimately merge several Chinese turns. Enforce stable English paragraph IDs when the revision contract requires them.
- **Use automatic diagnostics for questions they can answer.** [xCOMET](https://aclanthology.org/2024.tacl-1.54/) can suggest suspicious translated spans with a source. Its [XL checkpoint](https://huggingface.co/Unbabel/XCOMET-XL) is gated and carries CC BY-NC-SA 4.0 terms. Pin model, precision, segmentation and software versions for any such run because [configuration affects comparability](https://aclanthology.org/2024.wmt-1.121/). Comparing the revision to the draft with a text overlap score measures similarity. Both a perfect copy and an elegant mistranslation can score well.

## How to decide what survives

Use two independent review passes. In the first, present unlabeled English A and B in randomized order with the same preceding context. Ask which version a reader would continue reading and where they stumbled. In the second, let a bilingual reviewer see the aligned source where available and point to specific errors in either version. Record severity, affected passage and supporting evidence. Distinguish ties from insufficient evidence. Reserve chapter-level reading for pacing, scene transitions and voice drift that small excerpts hide.

This combines the [document-level error comparison in WMT26](https://aclanthology.org/2026.wmt-main.48/) with a simpler preference task. [LITEVAL](https://aclanthology.org/2025.naacl-long.548/) found that evaluator expertise and task complexity matter. In [LAIT](https://aclanthology.org/2026.findings-emnlp.2138/), readers favored the published human version in 522 of 772 close comparisons across Japanese, French and Polish fiction translated into English. The longer reading comparison was descriptive, 19 of 30. Automatic judges failed to reproduce that preference. [LAIT’s public tools](https://github.com/Yves575/lait) omit protected source and human translation text. A [separate study of creativity](https://aclanthology.org/2026.eamt-1.43/) also found poor agreement between automated scores and professional evaluation.

Before validation, freeze the minimum useful gain and tolerated damage by category in the study protocol. Report these outcomes separately.

- **Repair** counts verified defects fixed over all available defects. Also count fixes that introduce a different error.
- **Preservation** counts new substantive errors on clean controls and previously sound material. Flag unsupported shifts in agency, rank, certainty or causality for review even when English improves.
- **Preference** reports wins, ties, losses and abstentions against each control. Keep human and model results distinct. Audit reversed presentation and duplicated pairs. Weight chapters equally, regardless of how many windows each contains.
- **Operations** reports scheduled and completed cases, no-change decisions, fallback copies, retries, time, tokens and known cost. Retain failed attempts. An editor returning the input after a parse failure needs a different label from one that judged it already good.

Use paired chapter-level confidence intervals and show raw counts when there are few chapters. Contiguous chapters can share an arc, so inspect whether one sequence drives the result. When evidence supports safer structure or fewer seeded errors alone, claim exactly that. A gain in literary quality requires independent blinded reader evidence.
