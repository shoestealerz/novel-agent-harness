# Recorded model usage

[D9d](DESIGN.md#final-evidence-and-user-guide) · [Machine-readable counters](results/accounting.json) · [Verification rules](RECORDS.md)

The experiment directories recorded **4,313 attempts** for 4,294 completed requests. Nineteen failed attempts were retried. The totals include known usage on those failures. All 392 started inference stages reconciled with their ledgers. No model requests were left running or queued. Completing a request does not establish a valid grade, and checks never started are absent from these counters.

| Activity | Attempts | Retries | Input plus output tokens |
| --- | ---: | ---: | ---: |
| Development including selector pilot and clean draw | 1,806 | 11 | 23,543,796 |
| Qualification | 566 | 4 | 7,448,799 |
| Last-pass ablations | 210 | 0 | 2,607,805 |
| Public human-label calibration | 508 | 3 | 8,254,541 |
| External literary criteria | 191 | 0 | 2,612,984 |
| Pair search and confirmation checkpoint | 586 | 0 | 8,561,048 |
| Operational intake, chapters and continuous readings | 242 | 1 | 3,479,212 |
| Omission checks and controls | 66 | 0 | 1,004,808 |
| Reference checks and later repairs | 138 | 0 | 1,573,022 |
| **Study** | **4,313** | **19** | **59,086,015** |

There were 55,944,600 input tokens, including 15,454,903 cached input tokens, and 3,141,415 output tokens, including 2,144,709 reasoning tokens. Do not add the included fields again. These are model counters. They do not establish an invoice or a subscription balance.

Three separate live synthetic setup requests used 29,590 input and 127 output tokens. Including setup, the harness logged **4,316 attempts and 59,115,732 tokens**. Exclude 38 duplicated historical receipts used for offline replay. Their file hashes matched previously recorded attempts. Code authoring, orchestration, research and the conversation are outside these harness counters.

## Boundaries

- The physical totals count shared drafts once. Cumulative recipe totals in comparison tables already include their dependencies. The extra control and fresh substitution produced five additional requests across the two operating chapters.
- The 586 confirmation-related attempts comprise 72 for failed initial correspondence, 27 for location and 487 for the recovered sample. The last group includes 32 alignment requests, 341 editorial calls, 100 ballot calls and 14 original-relative screens. The screens replayed from saved receipts after stopping before verification. No source issue count is inferred from them.
- The [external test](EXTERNAL-RESULTS.md) includes a malformed original grade. The preliminary omission experiment and the excluded selector pilot also remain in the totals. Offline verification made no new inference requests.
- The summed duration of study attempts was 86,861 seconds. Many ran concurrently. This is not elapsed research time.
