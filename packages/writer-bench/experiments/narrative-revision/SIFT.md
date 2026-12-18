# Select paragraphs from the recovered draft

[D6s](DESIGN.md) tests how much of [reprise](REPRISE.md) survives two independent English readings and a bilingual check. The working copy is the [six-stage draft](BASELINE.md) labeled `fourth`. Only the alternative changes relative to [audition](AUDITION.md). Both experiments use the same prompts, schemas and bounded context.

Run from this directory using authorized private inputs. The command sends passages to signed-in Codex. Choose a dedicated owner-only output folder outside Git.

```sh
umask 077
python3.11 -B sift.py --cases "$CASES" --chapters "$CHAPTERS" \
  --draft "$CONTROL/fourth/proposals.jsonl" --upstream fourth \
  --alternative "$REPRISE/proposals.jsonl" --out "$OUT"
python3.11 -B -m unittest -v test_audition test_sift
```

The defaults are GPT-6.3 Astra high, two passages per request and the [workshop](WORKSHOP.md) context budget of 3,000 characters. Each English reader sees the passage with paragraph alternatives in opposite orders. Only a paragraph selected from reprise both times reaches the bilingual editor. The editor can accept or decline that exact paragraph. A substitution still needs a literal Chinese focus cue and must respect protected expressions, dialogue boundaries and line breaks. Unchanged passages skip the calls and retain a decision record.

## Inspect and replay

- `draw.json` binds the private seed to `sift-1`, the validated drafts, context cards, model, effort and batch size. A previous audition run cannot be resumed as Sift.
- Keep the active `forward/`, `reverse/` and `check/` plans, receipts and usage together. Replay with the same command. A missing receipt under a completed stage stops the run.
- `decisions.jsonl` binds each case to both input proposals and the digest of the resulting `sift` proposal. Count `applied` choices to measure substitutions relative to fourth. In `proposals.jsonl`, `changed` counts differences from the original translation.

The selection decisions belong to the editor. Use fresh independent reviewers for the comparison with fourth.
