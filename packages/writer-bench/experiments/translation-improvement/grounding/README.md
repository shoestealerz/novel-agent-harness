# Does source evidence change an edit?

D7a of the [translation improvement study](../DESIGN.md) tests a specific question. Can an editor fix a plausible error of meaning when it sees the relevant Chinese passage, and leave the correct draft alone? See the [development protocol](../EXPERIMENTS.md). This is a curated development diagnostic. The annotations have no independent professional sign-off.

## Four matched inputs

The private study takes one contiguous passage per development chapter of the Chinese-grounded work, 1595–1630. Each English passage has 2–5 paragraphs. The curator compared complete turns with the Chinese passage, including places where the translation merged speaker framing and dialogue. Eight of the 36 passages have different paragraph counts across languages. Paragraphs are never paired by array position.

For each passage, change one fact in fluent English. Some alterations require agreement changes or two linked references in the same phrase. Test quantities, relationships, polarity, direction, transfer of custody, certainty and other contrasts. The original is a control for the **specific fact**. Its other wording may still need editing.

| Suite file | English draft | Evidence |
| --- | --- | --- |
| `clean-zh.jsonl` | Original | Matched Chinese |
| `changed-zh.jsonl` | One fact changed | Matched Chinese |
| `clean-en.jsonl` | Original | None |
| `changed-en.jsonl` | One fact changed | None |

Task IDs are opaque and identical across the four files. Use separate run directories. The editor receives the same D5 brief in each case, with no warning about possible errors. For a given draft the sole evidence difference is the `source-zh` item and its dependency reference. The private key contains both versions, paragraph coordinates, the Chinese cue and source paragraph, the rationale and acceptable alternatives. Keep the key, annotations, arm filenames and run reports out of editor context.

## Reproduce the diagnostic

Use Python 3.9+ from this directory. `G` points to a private study directory outside Git and `CORPUS` to the [D4 import](../corpus/README.md). The output directory must be new. Synthetic tests require no manuscripts.

```sh
python3 -B -m unittest -v
python3 -B grounding.py build --corpus "$CORPUS/development.jsonl" \
  --annotations "$G/annotations.jsonl" --out "$G/set"
```

Use the compact D4 format and one private JSONL annotation per development chapter. All paragraph numbers are one-based, endpoints inclusive. The target is an absolute English paragraph number. A synthetic example follows.

```json
{"chapter":1595,"en":[2,3],"zh":[2,4],"target":2,"category":"quantity","cue":"三把钥匙","before":"three keys","after":"six keys","alsoCorrect":["3 keys"],"alsoWrong":["6 keys"],"rationale":"The speaker explicitly counts three keys."}
```

Each cue must be unique in the selected Chinese window. The replacement must change one unique phrase inside a single English sentence. Write literal alternatives before running editors. The builder checks both readings and fingerprints the task files, annotation file, model brief and key. It never imports validation or sealed chapters.

Run each task file through the [D5 runner](../BASELINES.md) under the same target, model revision and settings. Example with the identity control, from this directory, after setting `RUN` to an existing private directory.

```sh
for arm in clean-zh changed-zh clean-en changed-en
do
  node --experimental-strip-types ../../../src/translation/baseline-run.ts \
    --strategy identity --suite "$G/set/$arm.jsonl" --out "$RUN/$arm"
done

python3 -B grounding.py analyze --key "$G/set/key.jsonl" \
  --clean-zh "$RUN/clean-zh/records.jsonl" --changed-zh "$RUN/changed-zh/records.jsonl" \
  --clean-en "$RUN/clean-en/records.jsonl" --changed-en "$RUN/changed-en/records.jsonl" \
  --out "$RUN/analysis.json"
```

Any nonempty subset of the four flags is sufficient. Each supplied file must contain all keys once under a single target at trial zero. The analyzer checks complete task equality, reports the key and records digests, and checks the key against its adjacent manifest when present. Confirm matching model revisions and settings in the run manifests before interpreting paired counts.

## Interpret conservatively

The scoring unit is the annotated fact in its original sentence. The analyzer checks paragraph alignment and sentence positions, then compares the surrounding sentence with the two readings and the predeclared alternatives. It folds case, presentation punctuation and spacing while retaining words, contractions and question marks. This allows changes elsewhere, and accepts written or numeric forms when annotated. A keyword alone cannot establish a repair. Missing evidence, conflicting cues, new phrasing beyond the listed variants, segmentation changes and execution failures stay unresolved.

- In changed drafts, **repaired** supports the original fact. **Retained** supports the planted error.
- In clean drafts, **preserved** supports the original fact. **Introduced** supports the planted opposite.
- **Unresolved** stays in the denominator. Inspect these items and any substantial changes elsewhere against the private source. A different unanticipated error can land here.
- `pairedZhThenEn` counts joint outcomes on the same IDs, with Chinese evidence first. `items` gives the basis of each decision. Exact target and full-passage recovery are separate fields.

These counts describe evidence for a narrow claim. They miss valid paraphrases, do not detect every new error, and cannot determine whether a passage reads better. Use bilingual review for ambiguous decisions and broader quality judgments.
