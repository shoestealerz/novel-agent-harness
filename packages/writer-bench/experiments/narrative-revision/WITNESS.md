# What does each English version imply?

[D6o](DESIGN.md) compares the working [folio](FOLIO.md) reading with the [six-stage control](BASELINE.md) before consulting the Chinese. An English difference might represent an improvement, a loss, or an equally valid interpretation. The first reader describes it. A separate bilingual editor decides what the source supports.

From this directory, set `d` to the private baseline directory, `folio` to the completed folio run and `chapters` to the paired chapter file. Use authorized inputs and keep every run in an owner-only directory outside Git.

```sh
umask 077
python3.11 -B witness.py --cases "$d/cases.jsonl" --chapters "$chapters" \
  --draft "$folio/proposals.jsonl" --upstream folio --control "$d/fourth/proposals.jsonl" \
  --out "$d/witness" --effort high --batch 2
python3.11 -B -m unittest test_witness
```

## Two readings

1. **English only.** Keep unchanged paragraphs once. Show both versions of each differing paragraph within the passage, with adjacent English context. A hash of the opaque passage ID determines the side assignment for the entire passage. Mask runs of Han characters embedded in English. Skip passages without a visible difference. The reader describes the two implications of each substantive difference in Chinese, with an exact English quote on each side. For an omission, cite nearby words on that side.
2. **Check the contrast.** Require whole-word evidence in the indicated changed paragraph. Reject a quote containing the mask, two quotes that both occur on both sides, or a pair of readings that are identical after removing punctuation and spacing. Each description must contain Han text and fit in 48 characters. Within a paragraph keep only the first supported occurrence of a pair of quotes or descriptions. Skip the second call if no contrasts qualify.
3. **Return to the Chinese.** The bilingual editor receives the numbered working English, verified quotes and competing descriptions, protected expressions, English neighbors and the full original Chinese chapter. The editor sees which reading is current. Method names, the alternate passage as a whole, the book’s initial translation and prior notes remain hidden. The 40,000-character source cap follows folio. Later information may disambiguate an expression without appearing in this passage.
4. **Check each proposed repair.** Require a finding for every contrast. A replacement must cite a finding marked `repair` in the same paragraph, with at least four English words describing the issue. Several related concerns can share one replacement. A literal lexical cue in the Chinese focus is mandatory. The [shared checks](WORKSHOP.md) protect wording, layout and quotations. A reader still needs to check that the explanation is specific, the cue is relevant and the corrected prose keeps its movement.

## Private records

- `inputs.jsonl` binds each case, both versions and the source context. It lists the visible changed paragraph numbers, the first reader’s opaque ID and the private side assignment.
- `contrasts.jsonl` retains accepted and discarded contrasts with rejection reasons. `decisions.jsonl` records which stages ran, the findings and the resulting proposal digest. Cases skipped by either stage still have records.
- `read/` and `check/` contain separate immutable plans, usage and [receipts](../literary-revision/INFERENCE.md) for active stages only. Repeat the same command to replay completed requests. Changed inputs, missing completed records, malformed or incomplete findings, foreign IDs and invalid paragraph structures stop publication.
- `proposals.jsonl` preserves the working paragraph when a proposed change lacks support. Inspect `withheld` for the proposed text, cue and reason. The overall change count remains relative to the original translation. These findings guide edits and cannot serve as independent evaluation.
