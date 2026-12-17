# Follow paragraph changes across editing passes

[P7at](DESIGN.md#p7aq-diminishing-returns-from-repeated-small-edits) measures how much each pass changes and how often a later pass returns to earlier wording. A retained edit can still be wrong. Use [paired evaluations](VERIFY.md) and [source checks](FIDELITY.md) to assess quality separately.

## Run offline

Supply the original cases once. Repeat `--proposals` in chronological order. The first comparison starts with the original English in the cases file. Each later comparison starts with the preceding file.

```sh
python3.11 -B trajectory.py --cases "$d/cases.jsonl" \
  --proposals "$d/direct/proposals.jsonl" \
  --proposals "$d/line/proposals.jsonl" \
  --proposals "$d/refine/proposals.jsonl" \
  --proposals "$d/repeat/proposals.jsonl"
```

The command prints one JSON array of counts. It reads files without modifying them or making model calls. The Python equivalent, `trajectory(cases, proposals)`, accepts a list of case records and an ordered list of proposal lists. It matches each file by case ID, checks input digests, method consistency within each file, paragraph and line-break structure, change counts and status. Only completed `edited` or `unchanged` proposals qualify. Invalid fallbacks could resemble reversions, so incomplete or inconsistent data stops the report.

The caller supplies the sequence. A method may recur. The tool cannot prove that one run actually used another as input. Keep the ordered list of paths privately. The output identifies steps only by position.

## Read each step

Every count uses whole paragraphs at the same case ID and paragraph position. Case, punctuation and whitespace matter. A paragraph can contain several changed phrases but contributes once to each applicable count.

| Fields | Interpretation |
| --- | --- |
| `step`, `passages`, `paragraphs` | One-based file position and the fixed passage and paragraph denominators. |
| `changed`, `unchanged` | Different from or equal to the immediately preceding text. Together they cover every paragraph. |
| `first_edits`, `re_edits` | First change at that position or a further change. They sum to `changed`. A return to the original does not reset the history. |
| `reversions` | Re-edits that restore any previously seen wording, including the original. |
| `reversions_to_original` | The subset of reversions that restore the original exactly. |
| `retained` | Unchanged since the previous step and still different from the original. |
| `net_changed` | All paragraphs currently different from the original. This equals `retained + changed - reversions_to_original`. |

For a single paragraph moving from A to B to C to B to A, the last two transitions both count as re-edits and reversions. Only the last returns to the original. An additional pass that leaves A intact counts as unchanged.

Run `python3.11 -B -m unittest test_trajectory` for synthetic checks.
