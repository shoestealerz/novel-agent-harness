# Select and align paired windows

[D5a](DESIGN.md) implements the [sampling protocol](PROTOCOL.md). Run the [paired extractor](PAIRED.md) first, starting one chapter before the first candidate. Keep each split in its own owner-only directory outside Git. The sampler sends authorized text to the signed-in Codex CLI. Tests use a synthetic runner.

For development, extract chapters 40–74 into `PAIRS`. Set `OUT` to the private sampling directory.

```sh
umask 077
python3.11 -B sample.py --chapters "$PAIRS/chapters.jsonl" --split development \
  --start 41 --end 74 --count 12 --out "$OUT" --workers 3
python3.11 -B -m unittest -v test_sample
```

The registered split names are `development`, `qualification` and `confirmation`. Use the inclusive limits and chapter targets in the protocol for the study. For another novel, `--split custom` accepts a positive inclusive range and a positive chapter count. The same predecessor and alignment checks apply. Only the registered splits exclude chapter 51 by number.

## Selection

Candidates are visited in numeric order. Both the candidate and its immediate predecessor must exist as paired rows. A candidate also needs one eligible English window in each half under the original [pick rule](../literary-revision/cases.py). A predecessor can supply context even if it lacks eligible windows. Its prose stays out of the alignment request.

Each block requests exactly as many eligible chapters as are still needed, or all remaining candidates if fewer are available. One request per chapter uses both windows and the complete numbered Chinese chapter. Answers are matched by ID. Each source interval must be in range and both cues must occur in their named paragraphs. Clear and partial matches are eligible. An uncertain match or an unsupported endpoint excludes **both windows**. The next block fills only the shortfall. Selection ends as soon as the target is reached.

## Private records and recovery

- `sample.json` binds the ordered input digest, split, range, count, model and effort.
- `blocks/0000`, `blocks/0001` and subsequent directories preserve trial plans, call receipts and completed usage totals. The first request in each block is `calls/0000`.
- `selection.jsonl` has one entry per examined chapter. It reports `selected`, `excluded`, `missing`, `missing_previous`, `no_windows`, `uncertain` or `unverified`. Requested chapters include zero-based block and request indices plus counts of partial, uncertain and unverifiable windows. Both failure counts are retained when uncertainty and failed verification coincide. Consult the original extraction inventory for missing pairs.
- `cases.jsonl` contains two original-format aligned cases per selected chapter, with empty term lists. If the range runs out, the command saves the selection record and exits with an error without publishing a short sample.

Transport, schema and identity failures stop selection. Preserve all plans and receipts. Resume with the same inputs and output directory. The runner verifies existing receipts against the requests and refuses to replace a missing receipt under a completed block. After inspecting a recorded execution failure, use `--retry-failed 1` for one additional attempt and retain that setting on replay. The protocol allows at most four retries. Completed answers are reused, including uncertain or unfavorable matches. Investigate systematic exclusions before editing.
