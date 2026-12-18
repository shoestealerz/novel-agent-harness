# Check what a reader would infer

[D6c](DESIGN.md#d5d-studying-the-scene-as-well-as-the-sentence) tests a second bilingual reading of the six-stage control. The first reader identifies possible differences in meaning. A fresh editor sees the quoted evidence and makes an independent decision before proposing a repair. Both use the same [scene and expression checks](WORKSHOP.md).

## Run the comparison

From this study directory, set `d` to the private [baseline](BASELINE.md) directory and `chapters` to the corresponding paired chapter JSONL. Use only authorized material outside Git. The example uses two passages per batch and up to 3,000 characters of context.

```sh
umask 077
python3.11 -B scrutiny.py --cases "$d/cases.jsonl" --chapters "$chapters" \
  --draft "$d/fourth/proposals.jsonl" --upstream fourth --out "$d/scrutiny"
```

## What reaches the editor

The first reader can raise up to four concerns per passage. Each needs a local working paragraph number, a category, a Chinese excerpt, an English excerpt and a brief statement of how the two readings differ.

- The Chinese quote must occur verbatim inside a single focus paragraph. The English quote must occur in the specified working paragraph at word boundaries. Both require a letter or number. A phrase found only in the earlier English or a neighboring paragraph cannot qualify.
- Reject unknown paragraph numbers, empty contrasts and repeated evidence. For the same paragraph and two excerpts, ignoring outer spaces for comparison, the first supported concern survives.
- Keep the first reader’s interpretation private. The second editor receives only a local risk index, paragraph number, category and paired quotes alongside the standard card. Passages without a surviving concern keep their working text and skip the second call.

The editor marks each surviving risk `confirmed`, `dismissed` or `uncertain`. A correction needs the exact Chinese cue and paragraph number of a confirmed risk. Several problems in one paragraph can share one complete replacement citing a confirmed cue. The editor may leave even a confirmed discrepancy unrepaired if a safe change is unclear. The program enforces evidence location, expression locks, quotation marks and layout. A fresh reader must still check that a change fixes the intended detail and leaves unrelated wording intact.

## Private records and failures

- `challenge/risks.jsonl` links each case to its working draft digest and opaque card ID. The `accepted` list identifies concerns that passed the quote checks. The `discarded` list preserves rejected concerns with the reason for each.
- `challenge/` and, when needed, `resolve/` contain independent immutable plans, usage records and [call receipts](../literary-revision/INFERENCE.md). Match decisions to accepted risks by card ID and risk index. A decision to confirm a risk is distinct from an accepted repair.
- `proposals.jsonl` includes every case. `evidence` and `withheld` refer only to this pass. A correction with no matching confirmed risk appears under `withheld` with `reason=no_confirmed_cue`. The overall change count compares with the original translation.

Malformed outputs, incomplete or duplicate IDs or risk decisions, invalid correction addresses and broken layout stop publication. Existing receipts survive. Resume with identical requests. A missing receipt in a completed stage stops replay. Use a fresh private directory for a changed experiment. Run the synthetic tests without a model using `python3.11 -B -m unittest test_scrutiny`.
