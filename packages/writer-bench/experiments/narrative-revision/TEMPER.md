# Keep the details through a literary edit

[D6m](DESIGN.md) gives the [six-stage draft](BASELINE.md) one more edit with the complete Chinese chapter in view. The [development comparison](DEVELOPMENT.md#registered-recovery-trials) tests whether the editor can preserve the English gains of [folio](FOLIO.md) while keeping the small actions, images and changes of emphasis that can disappear in revision.

Use the original paired chapters and cases, plus the corresponding `fourth` proposals. The command sends authorized passages and full Chinese chapters to signed-in Codex. Choose a dedicated owner-only output directory outside Git.

```sh
umask 077
python3.11 -B temper.py --cases "$CASES" --chapters "$CHAPTERS" \
  --draft "$CONTROL/fourth/proposals.jsonl" --upstream fourth --out "$OUT" --workers 3
python3.11 -B -m unittest -v test_temper
```

The defaults are GPT-6.3 Astra and maximum reasoning effort. Each request covers exactly one passage. The editor may reshape a sentence for rhythm, then silently compare what each reading implies against the Chinese. Later events can clarify a phrase without giving the reader information early. Only paragraph corrections and their literal cues are requested.

Every case must agree with its original paired chapter. Chapters above 40,000 Chinese text characters stop the run before any request. The [workshop budget](WORKSHOP.md) still limits neighboring English and earlier term hints. A correction must cite a phrase inside the focus. Changes with unsupported cues, lost protected expressions or altered quotation marks are withheld. Missing answers and invalid paragraph addresses stop publication.

Keep the `chapter/` plan, receipts and usage with `proposals.jsonl`. Repeat the same command for exact replay. Changed request content requires a fresh directory. Compare proposals against `fourth` to measure this pass because proposal change counts refer to the original English. Literal evidence and intact layout alone cannot establish that a revision kept the meaning.
