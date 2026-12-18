# Chapter workflow verification

[D7f](DESIGN.md) exercises the full [user command](USAGE.md) for all three qualification candidates. It tests whether a reader gets the right text, with the evidence they need to check it. It does not assess the quality of real writing.

## Automated integration test

Run from this experiment directory with Python 3.11.

```sh
python3.11 -B -m unittest test_workflow
```

The test injects a synthetic stream of signed-in CLI events at the process boundary. The event parser, request records, alignment, six control passes, extra editing passes, checks and chapter publication still execute. No live calls are needed.

- Start with a bilingual pair, both preceding files and a deliberate gap. Request all checks. Run reprise, council and proofread against the same private folder.
- Check the exact English proof bytes against the expected replacement. The optional translation must appear in the review and stay out of the default proof. Verify that the control retains its independent wording.
- Replay all three recipes in a different order with remote calls disabled. Compare every file byte for byte.
- Start an independent Python process to replay proofread offline. Remove a required intermediate edit receipt in the test copy and repeat. Require failure, unchanged publication and no manuscript or private path in the captured output.

## Browser exercise

A local Chromium session opened a self-contained [review page](DESK.md) with a synthetic two-window chapter and a suggested insertion. At phone and desktop widths from 320 to 1,366 pixels, navigation, switching the highlighted reference and turning differences off and back on worked without horizontal page overflow. Choosing each input paragraph reproduced the exact original, including separators. Selecting the six-stage alternative changed only the requested paragraph. A suggested paragraph appeared after explicit selection, disappeared on undo and returned after restoring the saved choices. The test captured browser downloads in memory.

The package entry point also replayed two recorded six-stage runs offline. The browser exercise checks one browser engine and synthetic data. Multiple engines, a screen reader and human editorial decisions remain outside this test.
