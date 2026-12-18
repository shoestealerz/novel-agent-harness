# An English read-through and a bilingual repair

[D6r](DESIGN.md) starts with [temper](TEMPER.md). Use the shared [workshop inputs](WORKSHOP.md) and a private destination outside Git. This command sends authorized passages to the signed-in model runner. It uses one passage per request and extra high reasoning effort.

```sh
umask 077
python3.11 -B aloud.py --cases "$d/cases.jsonl" --chapters "$chapters" \
  --upstream temper --draft "$d/temper/proposals.jsonl" --out "$d/aloud"
```

## Reading and revision

The first reader receives the numbered working English and its English neighbors. Han characters embedded in those texts are masked. The reader can identify up to three places where the prose loses a beat or a speaker's idiom, with no suggested wording.

Each concern must name a local paragraph and quote a unique, continuous stretch of whole words from it. The account must use 5–36 words, mention wording from the quote and add information beyond common filler or a generic complaint. These lexical checks can miss good observations or admit weak ones. Keep the first eligible concern in each paragraph. Empty passages after masking need no reader. A passage with no retained concerns needs no second call.

The bilingual novelist receives the complete Chinese chapter, the working passage with context, protected expressions, tentative term evidence and the surviving concerns. The earlier translation, previous editorial notes and discarded concerns stay out. Every retained concern requires its own decision. The editor can keep the wording, mark the concern uncertain or supply text for the exact quoted span. The unmarked prefix and suffix remain intact.

A repair needs an exact lexical cue from one Chinese focus paragraph. The shared safeguards withhold unsupported changes and protect quotation boundaries and required expressions. Structural errors such as mismatched concern IDs, wrong paragraph numbers or a malformed replacement prevent publication. The original English paragraph map remains fixed.

## Private replay

Retain `inputs.jsonl` with the case, working copy and context bindings, `concerns.jsonl` with accepted and discarded observations, and `decisions.jsonl` with the decisions and resulting proposal digests. Count `applied` to distinguish actual changes from proposals blocked during validation. The `changed` field in `proposals.jsonl` compares against the original translation.

Keep `read/` and `repair/` when active. Replay uses the same inputs, output path, settings and [verified receipts](../literary-revision/INFERENCE.md). Run `python3.11 -B -m unittest test_aloud` for synthetic checks without external inference.
