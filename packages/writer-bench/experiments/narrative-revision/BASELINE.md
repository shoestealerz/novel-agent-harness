# Run the confirmed six-stage control

Start from aligned cases in an owner-only folder outside Git. See [selection](PROTOCOL.md) and [the previous control](../literary-revision/PREREGISTRATION.md). This command sends private text to signed-in Codex. Use only authorized material.

```sh
umask 077
python3.11 -B baseline.py --cases "$d/cases.jsonl" --out "$d" --workers 4
python3.11 -B -m unittest test_baseline
```

The study uses GPT-6.3 Astra high, batch four. The original control has no model cost. Other folders contain each successive draft and receipts. Cases and proposals are immutable. Keep the entire folder on resumption. Inspect any failed receipt before allowing one more attempt with `--retry-failed 1`. Retain that limit on further replays. Completed stages refuse missing receipts. Editing fails if the format, identity or paragraph structure is invalid. Local suggestions that fail a stage's checks remain withheld and visible in the private record. A valid paragraph map does not certify an accurate translation.
