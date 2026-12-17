# Chapter terminology review

[P7n](DESIGN.md) checks a proposed reading against the **original English**. It works offline and independently of the editor. A term lost during a first pass can still be flagged when a later editor leaves that paragraph untouched. The report cannot tell which pass introduced a difference. Run it separately on intermediate proposals if attribution matters.

```sh
python3.11 -B terminology.py \
  --cases "$run/cases.jsonl" \
  --proposals "$run/restore/proposals.jsonl" \
  --out "$run/restore/terminology"
```

Use one method and the exact cases used for editing. Choose a private output directory outside Git. The command writes `terminology.jsonl` with private records and `summary.json` with aggregate counts. Only counts go to standard output.

## Reading the flags

Use the chapter and one-based English paragraph number to locate the passage in the [reader](READER.md). Check the proposed wording against its Chinese source, the story's usage and the speaker. A flag identifies a place to investigate. It does not establish that the text is wrong. Counts depend on the available chapters and passages and are unsuitable as quality scores.

1. Count capitalized multiword expressions in the original English, including supplied neighboring context. Count each chapter position once even when windows overlap. Sampled passages can contribute evidence across gaps within the same chapter. Unseen paragraphs never contribute. No external glossary or other chapters are consulted.
2. Keep phrases joined by spaces or hyphens and a few short connectors such as “of the”. Skip common pronouns, articles and discourse words at phrase boundaries. Include supplied multiword terms even when lowercase. Compare normalized whole words, ignoring case, apostrophe style and possessive endings.
3. Inspect changed focus paragraphs for fewer mentions. Retain recurrent expressions, supplied terms, longer title-case phrases, compounds containing likely title or technique words and possible substitutions by other capitalized compounds. Omit isolated two-word losses without such evidence. Moving an expression inside a paragraph usually produces no warning.
4. Look for new capitalized compounds in the changed span from a word-level diff. A short literal replacement can also appear when the edit replaces exactly the whole expression. These are candidates for review, never automatic corrections. An exact replacement beginning with a pronoun gets a caution instead. Double quotation marks anywhere in the original paragraph add a speech caution.

A character can naturally switch from a name or title to a pronoun or a form of address. Quotation marks can also delimit thoughts or titles. Relocated names, overlapping names, adjacent capitalized words and extensive rewrites can produce misleading matches. Lowercase terms without supplied evidence, single words, names resembling common English words and a wrong referent with the same spelling can escape detection.

## Python interface

`inspect_terms(cases, proposals)` validates identities, case digests, change counts and paragraph references and returns one record per case in input order. Each record includes the case ID, chapter, input and proposal digests, status and flags. Invalid or withheld proposals are `unavailable`. The other statuses are `review` when flagged and `clear` otherwise. A flag carries the term, paragraph, observed chapter frequency, glossary membership, possible substitutes and cautions.

`summarize(records)` counts passages by status and flags by attribute. Recurrent, substitution, speech and pronoun counts may overlap. Run `python3.11 -B -m unittest test_terminology` for synthetic checks.
