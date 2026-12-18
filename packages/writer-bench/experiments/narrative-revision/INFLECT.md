# Resolve a difference without displacing the voice

Use two independent checks on the chapter edit. [Witness](WITNESS.md) gives the working English. [Reprise](REPRISE.md) supplies a competing reading. Both must be valid proposals against the same cases.

```sh
umask 077
python3.11 -B inflect.py --cases "$run/cases.jsonl" --chapters "$data/chapters.jsonl" \
  --draft "$run/witness/proposals.jsonl" --upstream witness \
  --alternative "$run/reprise/proposals.jsonl" --out "$run/inflect" --workers 3
```

Only disputed paragraphs are eligible. For each proposed change the editor must name a concrete distinction at stake and cite literal Chinese within the focus. The full Chinese chapter is available for interpretation. Missing explanations, unsupported cues and broken expression locks withhold a change. The explanation test requires some alphanumeric content. It cannot establish that the explanation is true. Nothing is sent for a passage when the two readings are identical.

Keep every file outside Git. The private `facts.json` retains proposed differences including rejected changes. `bindings.jsonl` ties the readings and the source to each case. Review the resulting words in `proposals.jsonl` alongside the source and the two prior versions. Each active passage uses one extra high effort call in addition to the shared and branching work of both upstream methods.
