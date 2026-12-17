# One additional span pass

[P7ao](DESIGN.md) checks whether the exact phrase editor still improves a reading after [refinement](REFINE.md). The only new input is the already refined English. The pass uses the same [span prompt and safeguards](SPLICE.md) as before. It has no access to earlier reviewer judgments.

[P7ar](DESIGN.md) extends the command through the fourth pass. [P7az](DESIGN.md) tests the fifth and sixth passes, each against the fourth. Supply the original aligned cases and exactly one input file. Each invocation applies a single pass and writes a separate owner-only output directory outside Git.

| Input flag | Required proposal method | Output method | Span pass |
| --- | --- | --- | --- |
| `--refine` | `refine` | `repeat` | Second |
| `--repeat` | `repeat` | `third` | Third |
| `--third` | `third` | `fourth` | Fourth |
| `--fourth` | `fourth` | `fifth` | Fifth |
| `--fifth` | `fifth` | `sixth` | Sixth |

```sh
python3.11 -B repeat.py \
  --cases "$run/cases.jsonl" \
  --refine "$run/refine/proposals.jsonl" \
  --out "$run/repeat" --batch 4 --effort high
python3.11 -B repeat.py --cases "$run/cases.jsonl" --repeat "$run/repeat/proposals.jsonl" \
  --out "$run/third" --batch 4 --effort high
python3.11 -B repeat.py --cases "$run/cases.jsonl" --third "$run/third/proposals.jsonl" \
  --out "$run/fourth" --batch 4 --effort high
python3.11 -B repeat.py --cases "$run/cases.jsonl" --fourth "$run/fourth/proposals.jsonl" \
  --out "$run/fifth" --batch 4 --effort high
python3.11 -B repeat.py --cases "$run/cases.jsonl" --fifth "$run/fifth/proposals.jsonl" \
  --out "$run/sixth" --batch 4 --effort high
```

The Python entry point is `process(cases, args, runner=None)`. It verifies the selected input method, IDs, case digests, status, change counts, layout and inherited expressions before adapting a local copy for the span editor. The numbered English is the immediately preceding reading. The earlier translation, neighboring prose, Chinese and eligible terms remain unchanged. Only the working text and applicable locks carry forward from the previous proposals.

This stage makes one additional request per batch. Count the direct reading, line edit and each span stage through the comparison point once each. The registered trial uses high effort throughout. Keep each stage's [receipts](INFERENCE.md) separate.

The private `proposals.jsonl` carries the output method shown above. The change count compares the resulting text with the original English. An empty edit retains the working text. Accepted offsets refer to the input for this invocation, and evidence and withheld suggestions cover this pass alone. A matching Chinese cue establishes a location for review. It cannot establish that meaning survived repeated editing.

Run `python3.11 -B -m unittest test_repeat` for synthetic checks.
