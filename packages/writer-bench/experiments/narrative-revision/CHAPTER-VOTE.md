# Does the whole chapter change a fidelity preference?

A focus may leave a word or action unresolved. A line elsewhere in the chapter can settle the question. The same English pair gets a new, independent source reading with the complete current Chinese chapter. Treat the result as a sensitivity check. A different sample of reasoning or a new order can also change a verdict. The model may read a later detail back into an earlier moment.

## Run

Start with the same private cases, paired chapters and two proposal files as the [focus comparison](../literary-revision/BLIND.md). Keep the same left and right roles. Example for the extended cadence check, where `run` and `data` are separate owner-only directories outside Git.

```sh
umask 077
python3.11 -B chapter_vote.py --cases "$run/cases.jsonl" --chapters "$data/chapters.jsonl" \
  --left "$run/fourth/proposals.jsonl" --right "$run/cadence/proposals.jsonl" \
  --out "$run/chapter-fourth-cadence" --focus "$run/fidelity-fourth-cadence"
```

Use `--offline` on a completed run to check the exact original requests and responses without new inference. Model, effort and any retry allowance must cover the original receipts. The command can operate without `--focus` if no comparison with earlier votes is needed. A single changed passage uses two isolated requests. All chapters must fit the 40,000-character source bound. If the source or the working English disagrees with the case mapping, the run stops.

Each card contains the entire Chinese chapter broken into three arrays, an opaque identifier and the competing English readings. The second session reverses A and B and changes the identifier. The chapter text and the boundaries enter the private digest. Identical outputs need no votes. A missing or duplicate vote or empty rationale produces an abstention for that order. Comparison with the first reviewer is computed after sealing the second set of ballots.

## Interpret the records

The private `transitions.json` matrix has original outcomes on rows and full-chapter outcomes on columns. A flip requires stable opposite choices. Newly decided means a tie, order disagreement or abstention became a stable preference. Newly inconclusive means the reverse. Identical pairs stay identical. The other outputs preserve original count definitions, chapter intervals and votes. See the [analysis plan](DEVELOPMENT.md) and the [verification records](RECORDS.md).
