# Which changes have a Chinese cue?

[P7ax](DESIGN.md#p7au-final-source-challenge-and-review-safeguards) measures how much of the final English revision has a local citation from the [line edit](LINE.md). This is an offline diagnostic. It cannot establish that a cited phrase supports the edit or that the rest of the paragraph is accurate.

## Run

Supply the same aligned cases, their direct draft and the corresponding line edit.

```sh
python3.11 -B coverage_report.py --cases "$d/cases.jsonl" \
  --direct "$d/direct/proposals.jsonl" --line "$d/line/proposals.jsonl"
```

The command prints one JSON object of integer counts. It makes no model calls and writes no files. The Python function `coverage(cases, direct, line)` takes three lists of loaded records. It checks case coverage, methods, case digests, paragraph layout, change counts and completion status. The caller supplies the draft used by the line editor. A shared case digest alone cannot establish that dependency.

## Interpret the counts

`paragraphs` counts distinct English paragraph positions within chapters. `changed` counts those whose final text differs exactly from the original. A return to the original contributes zero changes. Overlapping windows count once when all three readings agree. Conflicting readings at one position stop the report.

Read the following two breakdowns separately. Each sums to `changed`.

| Field | What it counts |
| --- | --- |
| `inherited` | Changed paragraphs carried through verbatim from direct. |
| `line_edited` | Changed paragraphs that also differ from direct. |
| `with_evidence` | Changed paragraphs with at least one qualifying entry in the line proposal’s evidence list. |
| `without_evidence` | Remaining changed paragraphs, including any inherited changes without a qualifying cue. |

A cue qualifies if it includes a Unicode letter or number and occurs verbatim within one Chinese focus paragraph for that passage. Neighboring context, withheld suggestions and direct-stage metadata provide no credit. Repeated cues for one paragraph count once. A cue can refer to only one of several changes. Use the [source audit](FIDELITY.md) and bilingual reading for meaning checks.

Run `python3.11 -B -m unittest test_coverage_report` for synthetic checks.
