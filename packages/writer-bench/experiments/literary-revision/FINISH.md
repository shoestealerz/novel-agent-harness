# Read the working copy aloud

[P7q](DESIGN.md#p7o-final-development-challenges-before-qualification) asks whether an independent literary editor can improve a passage after its [terminology and accuracy pass](ANCHORED.md). The editor reads for cadence, speaker identity and the specific word or image doing the work. It can leave the whole passage alone. Chinese remains the authority for meaning.

## Run

Use the original matched cases and their completed anchored proposals in a private directory outside Git.

```sh
umask 077
python3.11 -B finish.py --cases "$d/cases.jsonl" \
  --anchored "$d/anchored/proposals.jsonl" --out "$d/finish" --batch 4 --workers 3
```

The shared model, effort and [retry options](INFERENCE.md) apply to this pass. Use `process(cases, args, runner=None)` for Python callers. Run `python3.11 -B -m unittest test_finish` for offline tests. Include the economy and anchored stages when comparing total costs. Each has its own usage summary.

## Review decisions

The editor sees local paragraph numbers, the working English, earlier English, Chinese focus, neighboring prose, terminology and opaque passage IDs. Prior suggestions, evidence notes, ratings and method names stay out of the request. The loader checks exact case coverage and validates the upstream method, case digest, text structure, status and number of changed paragraphs.

Each changed paragraph needs a verbatim cue from one Chinese focus paragraph. The renderer retains the working paragraph and records the suggestion privately if its cue is unsupported, a protected expression disappears or the sequence of double quotation marks changes. Other supported changes survive. Invalid or duplicate addresses, blank replacements and broken line layouts invalidate the passage and return the original English under the standard invalid status.

Inspect `proposals.jsonl` alongside both earlier passes. The standard status and change count compare the assembled copy to the original input. The `evidence` and `withheld` arrays cover this pass alone and use chapter paragraph numbers. The `protected` array uses local numbers and includes inherited expressions, recognized title-case phrases and exact glossary terms in the working paragraph.

A protected phrase can survive with the wrong referent. A literal cue can accompany an inaccurate reading. The double-quote check can also withhold a valid repair or miss a shift in speaker. Use the [source audit](FIDELITY.md) and inspect the text before accepting a change.
