# Review a chapter’s flagged changes

[P7y and P7ak design](DESIGN.md) · Python 3.11+ · Offline HTML

Run from this directory after the [chapter command](USAGE.md). Use the completed run directory as `--root` and choose a **new** HTML filename outside Git in an owner-only directory.

```sh
python3.11 -B concerns.py --root "$run" --out "$run/concerns.html"
```

Open the file directly in a browser. It contains private manuscript text, including rejected suggestions and reviewer notes. The report has no scripts, external assets or network requests. Building it makes no model calls and never edits the source, proposal or saved diagnostics. Existing destinations are refused.

## How to read the report

The navigation bar counts **entries**, so one passage can appear in more than one section. Expand **Compare English … and Chinese …** to see each original and proposed paragraph, highlighted changes, the independently numbered Chinese focus, adjoining text and alignment notes. For an uninterrupted read use the chapter command’s `comparison.html`.

- **Possible regressions** lists source objections to the proposal. Start with consequential changes to the actor, recipient or speaker. A second reviewer’s opinion is labeled separately. Cue numbers locate exact occurrences within the focus. Repeated cues can match multiple paragraphs.
- **Continuity** starts with unpaired double quotation marks. Check nearby speakers before assuming an error. The checker also reports changed numbers and substantial repetition across paragraphs.
- **Terminology** shows possible losses and substitutions. A pronoun in dialogue can legitimately replace a name.
- **Withheld suggestions** starts with proposed changes to quotation boundaries. Check which pass held a replacement. Different passes can withhold different changes to the same paragraph. The expanded comparison shows the final text. The suggested line was withheld in the indicated pass.
- **Other concerns** includes partial source boundaries, unresolved reviews, pre-existing problems and dismissed objections. Reviewers can disagree about whether a change is an improvement.
- **Possible repairs** lists claims about problems in the original English separately from potential damage to the revision. Check the second reading and the Chinese before accepting a repair.

Missing checks appear in the overview. The source audit is optional. To request it, repeat the original chapter command with `--audit`, which sends text to signed-in Codex, then generate a new report. Zero entries only describes the available records. No automatic check establishes literary quality or certifies a translation.

## Read withheld alternatives

- **Line** and **Selective** show a complete proposed paragraph. An uncertain selection keeps the working text. Compare the alternative in context before deciding whether the distinction matters. An empty cue on an uncertain choice is expected.
- **Splice** and **Refine** show two fragments. The submitted fragment is the wording the editor tried to locate in that pass. The proposed fragment is the replacement. A submitted phrase can be absent or occur more than once. The expanded comparison shows the final passage, which may differ from that working draft.
- Check for split words, quotation boundaries and lost mentions of protected terms. A group of overlapping substitutions can be withheld together. Length, count and coverage limits keep local edits small. A missing exact source cue means the requested evidence was absent or could not be located within the Chinese focus.

Explanations use fixed descriptions of recognized reasons. Unrecognized reasons appear as unavailable. Older reports retain their original formatting for replay.

## Integration and checks

`concerns.build(root, out)` writes the new report and returns integer entry counts keyed by `meaning`, `continuity`, `terminology`, `withheld`, `uncertainty` and `repairs`. It checks chapter coverage, proposal identities, case and proposal digests on diagnostics, and withheld records against their originating proposals. A missing optional file is labeled unavailable. Inconsistent records stop generation. Keep the run directory private, intact and free of symbolic links.

Run `python3.11 -B -m unittest test_concerns` for offline synthetic tests.
