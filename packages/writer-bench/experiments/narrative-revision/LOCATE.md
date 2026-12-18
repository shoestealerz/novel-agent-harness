# Match chapters by their opening and closing events

[D5l](DESIGN.md#d5j-detect-chapter-drift-before-editing) is a content check before full alignment. It consumes the two private JSONL files from D5k. The [edition checks](PAIRED.md) establish the chapter number within each book. A number shared by two editions can still identify unrelated scenes.

## Run a private block

Follow the [operational extension](PROTOCOL.md#extension-after-original-operational-preflight) for the registered ranges and stopping rule. From this directory set `editions` to the private D5k output and `block` to a new owner-only directory outside Git. Keep every block, including unsuccessful searches.

```sh
umask 077
python3.11 -B locate.py --english "$editions/english.jsonl" --chinese "$editions/chinese.jsonl" \
  --start 205 --end 213 --radius 18 --batch 3 --out "$block"
python3.11 -B -m unittest test_locate
```

Run the next nine English numbers only if needed. Keep the last two matches available when testing for a consecutive triple across blocks. A candidate still needs complete alignment and coverage inspection before editing. Never infer the next match from an observed shift.

## How a match qualifies

1. `edition(path)` checks one ordered, gap-free D5k file of up to 120 records. Failures have just a chapter number and structural status. Successful records require the member SHA-256 and nonempty body paragraphs. Reject unexpected fields and residual numbered chapter headings. D5k is responsible for removing titles.
2. `edges(paragraphs, limit)` joins the paragraph strings with one newline between them and returns the first and last `limit` characters in reading order. Use 450 for English and 240 for Chinese. Short excerpts can overlap.
3. Each English item may use only available Chinese records within the inclusive radius. Hash-derived letter IDs determine the display order on both sides. The reader sees only those IDs, eligible candidate lists and excerpt pairs. At most 45 Chinese candidates share one call. Split the batch when necessary. A larger search for one English chapter uses disjoint candidate groups.
4. `supported(paragraphs, start_cue, end_cue, limit)` checks literal quotes on the correct edges. Each quote must stay within a line and contain at least three English word fragments or four Han characters, respectively. The normalized cues must differ. Their occurrences must be ordered and disjoint, with the opening cue’s midpoint before the center of the text and the closing cue’s midpoint after it.
5. Accept `exact` only when the reader identifies one candidate, both languages pass these checks, and the two Chinese cues together identify that candidate uniquely across the eligible set. In a split search every other group must return `absent`. A repeated name or similar setting cannot establish correspondence. The program checks literal evidence. The reader still judges whether the quoted events mean the same thing.

## Results and replay

`matches.jsonl` contains one row per requested English number in increasing order. Every row has `chapter`, `input` (English member digest or null), `radius`, `status`, `source` and `source_sha256`. Only exact matches have a non-null Chinese number and digest, plus the four literal quotes `en_start`, `en_end`, `zh_start` and `zh_end`.

| Other status | Interpretation |
| --- | --- |
| `missing` | English extraction failed |
| `absent` | No eligible Chinese record or no match reported |
| `partial` | One provisional match without confirmation at both ends |
| `unsupported` | Invalid evidence, ineligible candidate, ambiguity or conflicting answers |

`search.json` binds the edition records, settings and private ID maps. `evidence.jsonl` retains each raw answer and the result of checking it. A malformed response or missing, extra or repeated English ID stops publication. Keep the [plans, usage and receipts](../literary-revision/INFERENCE.md) for exact replay with the same command. A completed search cannot replace a missing receipt. A block without any eligible comparisons needs no model calls. Only counts and execution summaries go to standard output.
