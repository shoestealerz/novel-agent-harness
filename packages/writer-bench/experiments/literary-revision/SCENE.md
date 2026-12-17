# Interpret a scene before editing it

[Design P7i](DESIGN.md#p7g-onward-balancing-voice-and-meaning) · [Prepare matched cases](DEVELOPMENT.md#reproduction)

The first reader encounters the Chinese before any English phrasing can influence the interpretation. A separate editor then decides how to carry that reading into the draft. This tests whether separating close reading from composition helps retain particulars without explaining away the scene.

## Run

Use an owner-only output directory outside Git.

```sh
umask 077
d="$study/development"
python3.11 -B scene.py --cases "$d/cases.jsonl" --out "$d/scene" --batch 4 --workers 3
```

Both stages use the shared model, effort and [explicit retry options](INFERENCE.md). Python callers can use `process(cases, args, runner=None)`. The CLI publishes the standard `scene` proposal rows in `proposals.jsonl`. Run `python3.11 -B -m unittest test_scene` for synthetic tests.

## Follow the evidence

1. **Interpret.** The first session sees only an opaque ID, the Chinese focus and nearby Chinese paragraphs. It identifies a few features that shape the reading, such as an implied speaker, deference in an address, the cause of a change or the return of an earlier image. Each brief Chinese note cites a phrase from the focus.
2. **Check the notes.** Keep up to five distinct notes in order. Each needs a nonempty cue of at most 40 characters found literally in one focus paragraph and a nonempty reading of at most 100 characters. Trim outer whitespace. Record the number excluded from each passage in private `interpret/notes.jsonl`. The interpretation receipts retain raw responses. Stop before editing if any passage lacks a supported cue. Literal presence locates the phrase but cannot establish that the reading is correct.
3. **Edit.** A fresh session sees the notes with the usual bilingual evidence, names and neighboring prose. It checks the readings against Chinese and revisits details outside the notes. The editor may retain good lines and use natural English syntax while preserving purposeful repetition, silence and register. Neither stage receives grades, method labels, other proposals or alignment commentary.

Both stages require exact ID coverage per batch. The renderer preserves original paragraphs and marks malformed output maps invalid. Review the result separately for [continuity](CONTINUITY.md) and [source fidelity](FIDELITY.md). Include both `interpret/usage.json` and `edit/usage.json` when comparing costs.
