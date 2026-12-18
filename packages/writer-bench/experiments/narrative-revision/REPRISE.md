# A second look at rewritten paragraphs

[Trial design](DESIGN.md) · [Chapter edit](FOLIO.md) · [Shared safeguards](WORKSHOP.md)

Reprise checks the changes between the six-stage editor and folio against the Chinese. It asks which details a reader of the new English can still reconstruct and tries to restore what was lost while keeping the new sentence rhythm. A later incident can help interpret an earlier term. It cannot justify revealing the incident to the reader early.

Run after both drafts have been saved for exactly the same cases. Keep all data in owner-only directories outside Git.

```sh
umask 077
python3.11 -B reprise.py --cases "$run/cases.jsonl" --chapters "$data/chapters.jsonl" \
  --upstream folio --draft "$run/folio/proposals.jsonl" \
  --control "$run/fourth/proposals.jsonl" --out "$run/reprise" --workers 3
```

The default is one request at extra high effort per changed passage. The model sees the full current Chinese chapter, numbered working English with local neighbors, terms and protected expressions. It gets the earlier wording of changed paragraphs only. It receives no ballot, issue list or English text from the original focus. An unchanged passage costs no additional calls. Every passage stays in the output. A proposed correction to an unchanged paragraph fails the run.

Inspect `bindings.jsonl` for changed paragraph numbers and digests including skipped cases. The `restore` directory contains the private requests' receipts. Final evidence and withheld changes are in `proposals.jsonl`. A literal source cue records a location. It cannot establish the correctness of a reading or guarantee that other nuances survived.
