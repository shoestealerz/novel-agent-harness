# Compare two readings before settling a line

After the same six-stage control, [folio](FOLIO.md) gives the scene a literary edit and [temper](TEMPER.md) emphasizes the exact sense of each detail. Duet reads the complete Chinese chapter and settles disputed paragraphs. It can retain the working text, choose the second reading, or write another solution.

```sh
umask 077
python3.11 -B duet.py --cases "$run/cases.jsonl" --chapters "$data/chapters.jsonl" \
  --upstream folio --draft "$run/folio/proposals.jsonl" \
  --alternative "$run/temper/proposals.jsonl" --out "$run/duet" --workers 3
```

Use a private directory outside all Git checkouts. Each changed passage gets one request at extra high reasoning effort with no grades, method names or book identifiers. Where the readings agree the original working words must survive. Where they differ every change must have a literal Chinese focus cue. The asymmetric presentation treats the first text as a working draft. It is an editing technique, so neither the decisions nor their frequency provides a blind evaluation.

The private `bindings.jsonl` covers every input including skipped passages. In `choices.jsonl` each final paragraph is classified as shared, working, second, or new using the labels `same`, `working`, `second`, and `new`. These record the actual output after structural checks and withholding. See [shared safeguards](WORKSHOP.md). The two upstream readings share the same source and model family and can agree on an error.
