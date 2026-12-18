# Checking private study records

[D5c](DESIGN.md) provides two offline checks in [evidence.py](evidence.py). Both read existing private files. Neither invokes a model or writes results. A failed check raises a generic `ValueError`. The CLI keeps paths, request contents, method names, IDs, model names and answers out of its output and diagnostics.

## Count the work

Run from this directory against one owner-only study root outside Git.

```sh
python3.11 -B evidence.py --root "$study"
```

The same aggregate is available from `inventory(root)`. Use one copy of each run. Walk the tree by phase records, regardless of the method names or depth. A phase contains the [runner's](../literary-revision/INFERENCE.md) `plan.json`, numbered attempts under `calls/` and a final `usage.json` when all jobs succeed. Replaying a saved call leaves its receipt in place and adds no cost. Separate attempts with matching prompts still count separately. Keep backups and standalone smoke tests outside this tree.

| Fields | Meaning |
| --- | --- |
| `stages`, `incomplete_stages` | Planned phases and those awaiting one or more successes |
| `requests`, `pending` | Planned jobs and jobs with no attempt yet |
| `calls`, `receipts`, `retries` | Physical attempts, the same count of verified receipts and the subset of attempts after a recorded failure |
| `complete`, `failed_attempts`, `running` | Mutually exclusive attempt states, including all earlier failures |
| `input_tokens`, `output_tokens` | Known totals, including failed attempts when reported |
| `cached_input_tokens`, `reasoning_output_tokens` | Subsets of input and output respectively |
| `seconds`, `unknown_seconds` | Sum of recorded attempt durations rounded to milliseconds and count still missing a duration. Concurrent durations overlap |
| `unknown_usage` | Failed attempts without token data plus running attempts. Nonzero means the token cost is a lower bound |
| `proposal_only`, `proposal_only_rows` | Directories with proposals and no phase in their subtree, and their row count. These include copied controls. No inference is charged here |
| `automatic_reviews` | Reviews with no phase, empty ballots and every pair reported identical |

Read a settled snapshot. A partial phase may contain running or failed attempts and unstarted jobs. A missing receipt inside a numbered attempt, a final usage file on an incomplete phase, or missing usage after every job has succeeded fails the check. A live writer may be between atomic updates. Retry the read after it settles.

The inventory checks private modes, strict JSON, receipt checksums, contiguous retry sequences, matching request settings, state-specific fields, token subsets and stage totals, including the runner's two rounds of duration rounding after retries. Symlinks, orphan receipts and linked record files are rejected. It validates proposal structure without assuming that a copied control includes its cases. The plan hashes the prompt and schema. The receipt also hashes the invocation arguments. Without the original prompt, inventory can check repeated bindings for consistency but cannot derive one hash from the other.

## Verify an actual comparison

Use `pair(cases, left, right, prose, fidelity)` with five paths. The first three point to the original case file and the two proposal files. The last two point to the saved evaluation directories in the corresponding rubric order. Keep the original left and right order. Any method labels are accepted if they are distinct and consistent across the files.

1. [Verify the original paired readings](../literary-revision/VERIFY.md) against the saved seeds, hidden keys, decisions, status counts and both directions. Require complete proposals and preserved paragraph layout.
2. Recreate the frozen [evaluator's](../literary-revision/evaluate.py) cards and batches. Infer the batch size from the plan. Check each prompt and schema digest and the corresponding version-one CLI request hash. This check targets the original two rubrics. Different review prompts require their own reconstruction.
3. Rebuild ordered ballots from the raw answers, including exact reasons. A schema-valid batch with bad coverage or a blank rationale must match a recorded whole-batch abstention. Check the discarded-batch details. Identical pairs generate no cards.
4. Return only fixed-key numeric results. The joint table uses prose rows and fidelity columns. Each rubric adds `net`, `ci95`, agreements, agreement denominator and rate, and discarded batch and ballot counts. Net is stable right wins minus stable left wins divided by **all** passages. Multiply by 100 for percentage points. The 95% interval uses 10,000 chapter resamples with seed zero. The interval is null for a single chapter and the agreement rate is null when no pair is eligible.

These checks establish consistency among the supplied records. They cannot authenticate a writer, find an entirely omitted run, or judge the quality of a reason. Keep the independent input freeze and receipts. Run `python3.11 -B -m unittest test_evidence` for synthetic tests of the runner, reconstruction, tampering and redaction.
