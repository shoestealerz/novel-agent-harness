# Select between two English readings

[P7ag design](DESIGN.md) · Python 3.11+ · One selection stage

Use this method when an alternative draft improves some paragraphs but risks losing a detail elsewhere. The editor can keep the direct paragraph or select the alternative exactly as written. It cannot compose another version. The direct draft remains the fallback whenever the benefit or the Chinese support is uncertain.

## Run

Use the exact aligned cases, a `direct` proposal file and one candidate file from `line`, `splice` or `finish`. Choose an owner-only output directory outside Git. The signed-in Codex service processes the selected passages remotely.

```sh
umask 077
python3.11 -B selective.py \
  --cases "$d/cases.jsonl" \
  --direct "$d/direct/proposals.jsonl" \
  --candidate "$d/line/proposals.jsonl" \
  --out "$d/selective" --batch 4 --workers 3
```

The [shared model, effort and explicit retry options](INFERENCE.md) apply. Python callers use `process(cases, args, runner=None)`. Use `edit.publish(args, rows)` to save the returned proposal rows. The CLI already calls it.

Both proposal sets must cover the same unique IDs as the cases. Before any request, the selector checks case digests, method consistency, statuses, paragraph maps, embedded line breaks, change counts and protected expressions. It skips identical passages during inference and retains them in the result. A completely identical input pair records an empty plan and zero usage. Include the separate costs of generating both drafts and any prerequisites when comparing methods. Count shared work once.

## Decisions and limits

Each request contains the Chinese focus and neighboring text, earlier English, the numbered working draft, the differing alternatives and local terminology. It uses anonymous passage IDs. Prior scores, explanations, audit records and withheld suggestions stay out of the request. For every differing paragraph the editor chooses one action.

| Choice | Effect |
| --- | --- |
| `keep` | Retain the working paragraph when the alternative offers no clear gain. |
| `take` | Use the complete alternative if the editor identifies a real gain with equal or stronger source support and all checks pass. |
| `uncertain` | Retain the working paragraph and record the alternative for inspection. |

A selected change needs a nonblank cue copied literally from a single Chinese focus paragraph. An unsupported cue, a lost protected expression or a change to the sequence of double quotation marks withholds that change alone. Missing, duplicate or foreign decisions stop assembly. The selector never guesses paragraph addresses.

In private `proposals.jsonl`, `decisions` pairs the requested choice with the paragraph actually selected, `working` or `alternative`. `evidence` records accepted cues. `withheld` preserves uncertain alternatives and changes blocked by safeguards. These three lists use one-based chapter paragraph numbers. The `protected` list uses local paragraph numbers. Standard status and change counts compare the assembled reading to the original input English.

A literal cue establishes that words occur in the source. It cannot prove that an interpretation is correct. Check paragraph joins for changes in referents, voice and repetition, and inspect the direct reading for errors shared by both drafts.

Run `python3.11 -B -m unittest test_selective` for synthetic tests.
