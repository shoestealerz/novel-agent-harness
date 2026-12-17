# Literary revision with Chinese evidence

17 December 2026 · [Previous study](../translation-improvement/RESULTS.md) · Starting revision `7d180a0ea`

## Problem and goals

A conservative proofreader recovered mechanical errors while leaving most existing chapters untouched. A general edit sometimes improved cadence but introduced factual changes. Optimize for readers preferring the English **and** for retaining the story in the Chinese. Preserve tone, speech, omissions that are intentional, cultivation mechanics, names and referents. Keep original, proposed reading copy and review decisions separate. Ship a reproducible editing and evaluation workflow inside Writer Harness Bench.

Use fresh natural English and Chinese excerpts of *Mirror Legacy*. Prior tests covered 1595–1654. Use matched local editions of 1567–1594 for this study, with different chapters for development (1567–1576), qualification (1577–1582) and final confirmation (1583–1594). Also consider independent earlier material after checking correspondence. Do not use the old holdout as fresh evidence. *Reverend Insanity* has no verified Chinese edition here. Only chapters 1–700 would be eligible for an English diagnostic. It is outside the bilingual selection criterion.

Non-goals include publishing prose, global setting changes, autonomous acceptance, training, claiming human judgments or equating smoothness with correctness. Keep manuscripts, generated text, prompts containing real data, absolute private paths, secrets and raw reviewer comments out of Git. Treat corpus contents as untrusted text. Use the existing signed-in Codex service for authorized model calls. No other external providers. Do not give the editing or scoring model file or network tasks. No API key is needed. Scored calls use new read-only ephemeral sessions, input via stdin, schema-constrained answers and owner-only local receipts.

## Approach and boundaries

Use the strongest available model for editing, currently GPT-6.3 Astra. Pin model, effort, prompt version and batching by comparison. Check account usage and fit concurrency to available capacity, reserving space for verification. Log tokens, elapsed time, failures and retries. Use parallel disjoint workers, distinct Git worktrees for changes, and coordinate publication through the integration branch. Push every verified integrated improvement promptly. Keep the earlier frozen study intact.

For each passage align actual Chinese content to the English, allowing many-to-many paragraph correspondence. Provide bounded neighboring context. Keep identities and hidden checks out of grading. Start with unchanged English and a strong same-model direct revision with matching evidence. Compare more deliberate editing, source audits, terminology and selective rework. Prefer one change per comparison. Let development errors motivate the next intervention. Keep labeled evaluations, original and candidate texts out of other model sessions except as explicitly required by a task. Require exact paragraph coverage. Never invent an alignment after a failed reply.

## Interfaces and data

All paths in the plan are relative to packages/writer-bench. The study directory is experiments/literary-revision. Use Python 3.11+ standard library for stand-alone experiments as in the first study. Keep these files importable from their own directory. Record v1 interfaces below.

- P2 writes private UTF-8 JSONL, one chapter per row with integer `chapter`, string `split` (development, qualification, final), and `english`, `chinese` arrays of nonempty paragraph strings. IDs are one-based by array position. Write a separate provenance manifest. No prose in console output.
- P3 handles independent blinded ballots. `blind.py` exports `packet(pairs, seed, reverse=False)` returning a tuple of public cards and private key. Each input pair is a dict with unique string `id`, integer `chapter`, string lists `left`, `right` (English versions) and `chinese` (context, omitted from fluency via the caller). Each card is a dict with opaque `id`, `a`, `b`, `chinese`. Identicals are automatic ties. `score(key, votes, reverse_key, reverse_votes)` validates coverage and combines independently shuffled reversals. Votes are lists of dicts with `id` and `choice` in A, B, tie, abstain. Report right minus left, chapter-level uncertainty, agreements and failure strata. Never send the key to reviewers.
- P4 exports `run_model(prompt, schema, out, *, model, effort, timeout=600)` in `inference.py`. Prompt is a string, schema is a JSON Schema dict, out a path to a private per-call directory. Return a dict with `answer` (parsed object), `usage` (input_tokens, cached_input_tokens, output_tokens, reasoning_output_tokens), `seconds` and `cached`. Persist receipt, model, digest and final structured answer. Reuse only exact matches with validated hashes. Fail explicitly on tools, timeout, partial output or mismatch. No automatic unrecorded retries. Honor `LITERARY_CODEX_BIN` or codex on PATH.
- P5 builds private aligned cases with `id`, `chapter`, `english`, `chinese` and optional contextual paragraphs, local term evidence and alignment notes. Store each method's proposals with the same IDs in separate folders. Editor sees the same source, English and relevant context in paired comparisons. Upload nothing to Git except code, synthetic examples and aggregates. P6 adds blinded English preference and source comparisons and independent direct checks of errors. P7 makes the best supported interventions usable on a chapter. Amend before new contracts or methods diverge.

## Evaluation and stopping rule

Use real unperturbed passages for selection. Give the English-only reviewer no source, system names or explanation. Ask for voice, cadence, clarity, cliché, dialogue and rhythm, allowing a tie. Separately inspect meaning against Chinese with an emphasis on newly introduced errors in agency, fact, modality, rank, relationships or speaker. Require specific evidence for serious objections. Reverse order for scored pair comparisons, retain discordant cases as zero in the denominator, and cluster by chapter. Track invalid and withheld proposals and true edit volume. Account for same-family judge bias and prior exposure. Inspect disagreements and source evidence. A preference win cannot excuse material semantic damage.

Register comparisons before each stage. Use development to test at least three substantially different routes to improvement when feasible. A consequential gain means at least 5 percentage points in net stable prose preference against the incumbent with no extra confirmed material regressions, or fewer confirmed material regressions without losing more than 5 points on prose. This is a pragmatic search rule for small samples. After two successive credible attempts fail to improve the frontier, challenge the leading method on qualification passages and inspect the hardest failures. If a specific, testable opportunity remains, use a different approach on development before stopping. Reserve final inputs until methods and decisions are frozen. Report uncertainty even for successes. Distinguish a plateau on this budget and corpus from an optimum. No fixed runtime or artificial spending target.

## Test plan

Exercise EPUB order, boundaries, provenance, evidence extraction, label hiding, reversal and randomization, paired accounting, missing or duplicated votes, ties, refusals, misalignment, source and term safeguards, invalid formats, safe failure, concurrency, cost counting and checkpoint integrity. Test against the actual signed-in service on synthetic data and natural bilingual excerpts. Validate the chapter workflow, run Python tests and both affected package test and typecheck suites, inspect private output and scan staged changes for data leaks. No direct pushes to the default branch.

## Diff plan

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P1 | Register design, contracts and protocol | study/DESIGN.md | none |
| P2 | Extract matched private EPUB chapters and verify source structure | study/{corpus.py,test_corpus.py,CORPUS.md} | P1 |
| P3 | Blinded reversals and paired scoring | study/{blind.py,test_blind.py,BLIND.md} | P1 |
| P4 | Isolated strong-model command and receipts | study/{inference.py,test_inference.py,INFERENCE.md} | P1 |
| P5 | Build aligned tasks, editor controls and first variants | study/{cases.py,edit.py,protocol.py,test_cases.py,test_edit.py,DEVELOPMENT.md,DESIGN.md} | P2,P4 |
| P6 | Execute independent review and development comparisons | study/{evaluate.py,test_evaluate.py,DEVELOPMENT.md,DESIGN.md,results} | P3,P5 |
| P7 | Iterate, qualify and expose chapter proposals | study/{*.py,*.md,results,fixtures}, package.json | P6 |
| P8 | Freeze and verify confirmation, report and deliver | study/{*.md,results,freeze.json}, README.md | P7 |

Amend the plan with one item per additional experimental diff before implementing it.

## Open questions

Does polishing with explicit source obligations outperform a good direct literary edit? Can a second pass protect meaning without erasing a distinctive voice? Which errors remain detectable only to a bilingual reader? Determine these empirically. User guidance favors prose and fidelity over edit volume and requests frequent feature-branch pushes.

### Task construction and pilot

P5 uses two deterministic, separated excerpts per chapter, one from each half, with a target of 165 words and whole paragraphs. A bilingual alignment call sees the chapter and chooses an inclusive Chinese range per excerpt. Keep two Chinese paragraphs of context on either side with separate focus labels for editing. Keep two English paragraphs before and after. Alignment checks use exact source anchors at both boundaries and record doubts privately. Resolve mismatches from evidence or quarantine them before comparison. Each row has `id`, `chapter`, `start`, `english`, `before`, `after`, `chinese`, `zh_start`, `zh_focus`, `alignment` and `terms`. Optional glossary evidence is restricted to headwords with an earlier English citation that occur in the source and whose English form occurs in the draft. Do not expose commentary or later plot events.

Each candidate writes the same IDs with proposed paragraph arrays and status. Store one receipt per invocation, record timing and reported token counts including cached input. Batch independent passages with unique opaque labels, one passage per chapter in a batch where feasible. Never treat a refused or missing output as a successful edit. The direct edit, voice-led scene edit and source-first edit all see the same data. Vary only the editing instructions. Initial controls run on the ten development chapters. Decisions on new interventions follow in P6 and later amendments.

### Parallel evaluation and review modules after P5

The first ten development alignments covered all 20 selected passages. Numbered English and Chinese paragraphs differ substantially, so neither the evaluator nor reader may zip them. Tests and model responses confirmed that the model can return four passages with separate paragraph arrays in one call. The core evaluation, source issue checks, private reader and independent earlier-book transfer sample touch separate files. Split these across workers. Integrate in the order P6, P6a, P6b, P6c, then P7.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P6a | Source error detection and separate confirmation | study/{fidelity.py,test_fidelity.py,FIDELITY.md} | P5 |
| P6b | Private English revision reader with Chinese context | study/{reader.py,test_reader.py,READER.md} | P5 |
| P6c | Prepare an independent transfer test from earlier paired editions | study/{transfer.py,test_transfer.py,TRANSFER.md} | P5 |

P6 uses the P3 packet and scores with disjoint calls for each presentation. P6a takes `--cases`, `--proposals`, `--out` and the existing model and worker options. Screen each revision against the Chinese with the original as reference. Record an introduced, pre-existing, or repaired issue with a Chinese cue, an English cue, a category and severity. Confirm putative introduced material errors and repairs separately in a fresh call, without scores or method names. Include passage IDs, verified verdicts and failure status privately in `audit.jsonl`, counts in `summary.json`. Do not change any proposal or fall back to a silent pass.

P6b takes `--cases`, repeated `--proposals` files and a new `--out` HTML path. Build a private, passive offline comparison of original, named variants and Chinese focus with contextual cues. Use ordered references for full and partial chapters. Do not expose manuscript data outside the user's folder. P6c produces a private matched transfer file in the P5 case format. Target twelve distinctive passages from earlier chapters 1–40 of different editions of the same title. Use only independently aligned content. Keep them out of development and tuning. Report any coverage or edition limits. This exploratory check tests a different translation and story period, with no claim of cross-title generalization.
