# Read the working translation as a scene

[D6b](DESIGN.md) is a single literary pass over the six-stage control. The editor sees a [bounded window](CONTEXT.md) from the original bilingual chapter. It checks the movement of a thought or an action, the moment a detail becomes clear and the speaker's relationship to the listener. Keep effective lines and reject proposed changes without local evidence. See [shared checks](WORKSHOP.md).

Run from the study folder with authorized data, signed-in Codex and private paths outside Git. Set `d` to the finished baseline directory, and `chapters` to the paired chapter JSONL. Review the prior and proposed readings together. The newest stage's withheld entries cover only its own suggestions.

```sh
umask 077
python3.11 -B cadence.py --cases "$d/cases.jsonl" --chapters "$chapters" \
  --draft "$d/fourth/proposals.jsonl" --upstream fourth --out "$d/cadence"
python3.11 -B -m unittest test_cadence
```

A paragraph cue establishes a source location. It cannot show that a stronger verb or shorter answer preserves the scene. Check the speaker and source in context and examine order-reversed readings separately.
