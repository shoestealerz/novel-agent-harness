# Synthesis from two revisions

[Design P7b](DESIGN.md#p7-search-after-the-first-development-outputs) · [Prepare the cases and upstream proposals](DEVELOPMENT.md#reproduction)

The final editor reads the Chinese in context, locates the dramatic turn and checks the facts behind it. The existing English supplies paragraph boundaries and continuity with neighboring prose. The two other readings can suggest a better line, but they can also share a mistake. The editor may keep the original, choose either reading or write a fresh passage. The brief asks for distinct speech, precise images, deliberate repetition and room for what a character leaves unsaid.

## Run

Use one matched set of cases and its two completed proposal files. Keep inputs, receipts and results in private directories outside Git.

```sh
umask 077
d="$study/development"
python3.11 -B synthesis.py --cases "$d/cases.jsonl" \
  --voice "$d/voice/proposals.jsonl" --source "$d/source/proposals.jsonl" \
  --out "$d/synthesis" --batch 4
```

Shared `--model`, `--effort` and `--workers` options apply to this pass. Python callers can use `process(cases, args, runner=None)` with both proposal paths in the argument namespace. The CLI publishes the resulting `synthesis` rows to `proposals.jsonl`. Run `python3.11 -B -m unittest test_synthesis` for synthetic tests.

## What to check

- Both files must cover every case exactly once. The loader checks method, case digest, paragraph and line-break structure, status and changed count before inference. Unchanged proposals are valid. Invalid or withheld upstream proposals stop the run. Resolve them explicitly before comparing a complete set.
- The editor receives new opaque IDs, the standard bilingual evidence and two arrays of proposed English. No upstream method, grade, model, reviewer notes or status fields enter the prompt. Sorting case IDs by a separate digest and alternating which draft comes first balances exposure within a case set. File row order does not determine the assignment. Changing the set can change it.
- Each answer must cover the requested IDs exactly. The standard renderer retains the original with an explicit invalid status on a malformed paragraph map. Format checks cannot establish speaker continuity, quotation placement or semantic accuracy. Review those separately with the [source audit](FIDELITY.md) and compare English quality on [blinded ballots](BLIND.md).
- Report costs across the two drafting passes and this pass. The local `usage.json` covers only synthesis. Shared authorship or shared mistakes in the drafts can bias the result. Agreement alone is weak evidence of fidelity.
