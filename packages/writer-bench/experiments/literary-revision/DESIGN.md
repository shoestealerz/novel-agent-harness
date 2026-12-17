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

### P7 search after the first development outputs

The voice and source briefs grew the same 3,076 words to 3,559 and 3,560 respectively. They changed 96 and 94 of 105 paragraphs. One lost a closing quotation mark. A changed name count can be a useful clarification of a pronoun, so term counts should lead to review. This motivates an economical edit, an independent editor that can select between two genuinely different drafts, and explicit mechanical review. Score the new variants under the same evaluation and compare end-to-end efficiency including upstream calls.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7 | Record the first development observations and search hypotheses | study/{DESIGN,DEVELOPMENT}.md | P6,P6a–P6c |
| P7a | Test concise, cadence-sensitive line editing with the same evidence | study/{economy.py,test_economy.py} | P7 |
| P7b | Synthesize a scene from voice and source proposals, source and draft | study/{synthesis.py,test_synthesis.py,SYNTHESIS.md} | P7 |
| P7c | Account for layout, dialogue, term and neighboring continuity risks in proposed chapters | study/{continuity.py,test_continuity.py,CONTINUITY.md} | P7 |
| P7d | Prepare private chapter input and lossless review copies for a selected method | study/{chapter.py,test_chapter.py,CHAPTER.md} | P7 |

P7a and P7b use identical cases and standard trial flags. Each exports `process(cases, args, runner=None)`, accepts `--cases`, `--out`, `--batch` (default 4) and the shared model options. Both publish proposal rows via edit.publish and edit.render. Method names are `economy` and `synthesis`. P7b takes `--voice` and `--source` proposal paths. It checks identity and completeness, gives the editor the two versions in opaque, deterministic variable order without scores or model names, and allows it to keep the original or improve on all three. P7c exports `inspect_versions(cases, proposals)` returning one dict with id, flags and status per case. It flags risks, never changes a text and never scores literary value. P7d exports `prepare(english_path, chinese_path)` returning a single chapter dict acceptable to cases.pick with integer chapter 1, split custom, english and chinese arrays. Its `write_copy(english_path, cases, proposals, out)` writes a new plain-text file preserving the original non-paragraph whitespace and exact paragraph map. Accept ordinary UTF-8 plain text with one paragraph per nonblank line and corresponding Chinese, reject partial or mismatched coverage and never overwrite originals. Integrate with a single end-to-end package command only after method selection.

All three new engineering modules P7b, P7c and P7d can proceed independently in parallel with P7a. Follow-up items will be registered after measured results. P7a and P7b are a parallel exploratory comparison against the initial controls, not two sequential plateau attempts. Do not infer progress from extra rewriting, lower change counts or agreement with the editor's own assessment.

### P7e reviewer checks

The first development prose ballot preferred direct to unchanged English on both orders in 13/20 cases, unchanged in two and changed its vote in five. On the other comparisons 4/20 and 7/20 judgments reversed. The source screens also report many more repairs than regressions. Check how reliable the two instruments are on controlled comparisons before drawing conclusions.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7e | Reuse independent controls to check the new reviewers | study/{DESIGN.md,DEVELOPMENT.md,calibrate.py,test_calibrate.py} | P6,P6a |

Apply the new reading rubric to the same 48 rating-separated pairs from the earlier public DITING diagnostic. This tests only sentence-level agreement with fluency ratings. Expect shared candidates and only six source groups. For meaning, blind the new fidelity reviewer to the established direction of the 36 development-only Chinese contrasts from the first study. Also run the error detector on clean input with an altered proposal. Distinguish discovering an error, correctly identifying a disputed contrast and spotting natural subtle errors. Never use either set as a clean final evaluation of prose. Reviewers cannot see answer keys. Keep the same model and effort as the main ballots.

### P7f explicit recovery

During parallel model review five completed CLI streams contained an unexpected event. Their answers were rejected. The temporary logs do not establish whether that event involved a tool. The existing check must remain strict. Repeating the entire run would charge for the same successful work. Extend the receipt mechanism to resume only verified, failed entries, at the operator's explicit request.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7f | Add opt-in retries of recorded failures, with separate attempt costs | study/{inference.py,protocol.py,test_retry.py,DESIGN.md,INFERENCE.md} | P7e |

A nonnegative `--retry-failed N` permits moving past at most N already-failed receipts per job in the original directory and numbered retry directories. Never bypass active, damaged, partial or mismatched receipts. Do not retry a fresh failure within the invocation. Count previous elapsed time, calls, tokens and any unavailable costs. Leave the prompt, model, reviewer ordering and inputs unchanged. Keep old contracts and successful receipts compatible.

### P7g onward, balancing voice and meaning

The selective economy edit earned a stable English preference over the three-pass synthesis in 12 scenes and lost two. The source comparison favored synthesis 15 to three. Both improved on the current draft. Direct editing also beat economy for fidelity by 14 to three. The screen for material regressions by itself missed this important difference, much of which involved nuances or missed opportunities rather than new plot errors. Keep the original search rule and report the Pareto tradeoff. Before the next trials add a selection safeguard. Do not recommend a version with a stable source net below −10 percentage points against the direct control as the general default, even if it is the most readable. Compare subsequent candidates on both axes against the strongest eligible incumbent as well. If the estimated fidelity loss is large, treat extra fluency as an unresolved tradeoff. At this stage synthesis is the provisional balanced incumbent. A faithful, similarly appealing, cheaper single pass is a reasonable alternative.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7g | Register the additional source safeguard and follow-up designs | study/{DESIGN,DEVELOPMENT}.md | P7f |
| P7g1 | Restore source particulars in an economical edit | study/{restore.py,test_restore.py} | P7g |
| P7h | Orchestrate a complete bilingual chapter and private outputs | study/{revise.py,test_revise.py,USAGE.md}, package.json | P7g |
| P7i | Test scene-level interpretation before editing | study/{scene.py,test_scene.py,SCENE.md} | P7g |
| P7j | Reconcile total calls, failures, elapsed times and private stage outcomes | study/{accounting.py,test_accounting.py,ACCOUNTING.md} | P7g |
| P7k | Report the comparison and register any remaining trials before qualification | study/{DESIGN,DEVELOPMENT}.md, study/results | P7g1,P7h–P7j |

P7g1 and P7i are independent follow-ups. Test restoration first. Compare subsequent challengers against any new leader before counting a plateau. The editor never gets benchmark comments, votes, labels, planted errors or answer keys. P7g1 consumes `--cases` and `--economy` (proposal path). Its fresh bilingual editor sees the economical draft and Chinese with the source passage and adjacent context, finds missing or distorted details and can replace individual paragraphs. Require a Chinese cue for changes. P7i tests a separate hypothesis. Create a compact source interpretation in an independent call before drafting, capturing speaker roles, images, rhythm and inferential links that English should carry. Use a fresh line editor with those notes and the normal evidence, keeping all guidance grounded and avoiding scene invention. This approach uses the source, draft and neighbors only. Both methods export process(cases, args, runner=None), publish standard proposal rows, use --batch 4 by default and keep costs separate for each stage.

P7h adds `bun run literary` for plain English and Chinese input files, owner-only output and no in-place changes. It supports direct, voice, source, economy and synthesis, with explicit method selection until a decision is reached. Keep a small dispatch function to allow later winners. Use existing chapter, alignment, editor, continuity and reader modules. Preserve trial receipts and make interrupted runs resumable with explicit safeguards. Offer a separate optional source audit. Distinguish a proposal from publication. No manuscript text in console messages.

P7j reads a local split directory containing case, proposal and comparison directories as produced by the study. CLI `python3.11 -B accounting.py --root DIR` prints a JSON object of aggregate costs, counts, blind preferences, source audit and continuity summaries. Output only allowlisted, validated aggregates and safe method labels. Never output paths, raw text, IDs, arbitrary caller metadata, keys or votes. Distinguish receipts and reused calls, and avoid summing screen or verification costs twice. Report incomplete runs, failed attempts and missing usage. No model calls.

Before the final split, exercise whole-chapter processing on development input, including dialogue and verse. Keep a side-by-side personal reading copy. Collect development diagnostics with a second reviewer model where useful. Report both reviewer instability and selection bias. Preserve the previous study's freezes and current input split.

### P7k terminology trial and confirmation rules

The restoration pass improved on economy in source comparisons but changed an established technique name and turned a cultivation term into a literal metal. The same chapter consistently uses the cultivation reading in several places. Neither the source audit nor the glossary counter identified these. One of the glossary citations is from a later chapter and must stay out of generation. A shared English phrase between the original and the working draft provides earlier, weaker evidence.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7l | Test phrase preservation and source repair in the same pass | study/{anchored.py,test_anchored.py,ANCHORED.md} | P7k |
| P7m | Add new methods to chapter orchestration and verify resume | study/{revise.py,test_revise.py,USAGE.md} | P7k |
| P7n | Diagnose title, rank and term substitutions across full chapters | study/{terminology.py,test_terminology.py,TERMINOLOGY.md} | P7k |
| P7o | Compare shortlisted methods on qualification and register a plateau challenge | study/{DESIGN,DEVELOPMENT}.md, study/results | P7l–P7n |

P7l uses the same case and upstream proposal contracts as restore.py. Provide the Chinese, neighboring material, the working copy and the original for reference. Explicitly retain shared title-case phrases and known terms in the same paragraphs. Ask for precise, idiomatic repairs without losing pace. For a replacement that drops a protected expression, keep the working paragraph and record the suggestion for review. Require evidence in the Chinese. Output method `anchored`, standard status based on the assembled version, plus private evidence and withheld changes. No chapter-specific strings, special casing of probes or access to later scenes.

P7m supports `--method restore`, `--method anchored` (both require economy), and `--method scene` in the end-to-end command. Use the same flags and configure stages independently. P7l exports `process(cases, args, runner=None)` and accepts the exact same arguments as restore.py. P7n is a neutral diagnostic, separate from proposal generation. CLI `--cases --proposals --out`, Python `inspect_terms(cases, proposals)` returning private risk records. Detect recurrent English multiword names in the supplied input and lost or newly substituted terms, including losses before pass two. Identify likely false positives, notably speech and pronouns. Do not infer translation quality from these counts.

Continue the two-attempt rule. Compare restore and scene against synthesis and direct independently, and compare scene against restore. Test anchored as a response to confirmed terminology problems. In addition to stable prose and fidelity gains, count preventing a verified consequential terminology error without harming the literary outcomes as a meaningful improvement. Prefer the simpler method when outcomes are indistinguishable. Before selecting the final method compare the best eligible alternative against direct and the existing English on qualification passages. A second reviewer model can challenge an apparent win. If there is still a credible unresolved route to better quality or efficiency, pursue another predeclared trial before final confirmation. The final sample and earlier edition cannot be used for tuning.

### P7o final development challenges before qualification

The extra interpretation step lost the meaning comparison to direct, and one of 20 passages had a malformed edit. The anchored editor preserved the two disputed names, tied the uncapped correction on both measures (seven stable wins each), and beat direct 13–2 in prose and 12–5 in fidelity. It is the provisional leader. In one whole chapter, an otherwise grounded correction cited the right Chinese characters but lost a comma. A strict evidence check invalidated the passage, including an unrelated correction. Keep the recorded failure. No relaxation of what counts as a literal quote.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7p | Keep a supported sibling when withholding an unsupported correction and expose all review concerns | study/{anchored.py,test_anchored.py,ANCHORED.md,revise.py,test_revise.py,USAGE.md} | P7o |
| P7q | Test additional computation and independent English finishing | study/{finish.py,test_finish.py,FINISH.md} | P7o |
| P7r | Verify paired-fidelity trial outcomes and independently check sample biases | study/{DEVELOPMENT.md,DESIGN.md,results} | P7p,P7q |

Use the unchanged anchored generation and re-evaluate its decisions with P7p. Invalid address, duplicate, blank or broken layouts still fail closed. An unsupported Chinese cue should leave the working paragraph untouched and preserve rejected text in the private audit. Do not silently repair a quote. Report both outcomes. Expose the term diagnostic and review queue in the chapter workflow. Test on stored development responses and on plain-text input.

For the first additional challenge, raise the reasoning effort of both passes of the provisional leader to xhigh on the same development cases. Keep the prompts, batch composition, model and order unchanged. Label the comparison as a compute change. Match it with direct xhigh if it advances. Separately try a fresh finishing pass with the original, aligned Chinese and anchored copy. Target stiff read-aloud rhythm, over-explication and imprecise diction. Keep a strict, source-checked paragraph map and hold protected expressions. No prior scores or review comments. Use the same high effort on both sides of this second test. The new method takes `--anchored` and the shared model and case options, and produces standard proposal rows. If the previous challenge improves the frontier, compare the next against that new leader before declaring diminishing returns. Prioritize repeatable effects above marginal single votes. Track the inference cost of dependencies.

After two misses, qualify the strongest balanced method against unchanged and direct on 12 passages from six fresh chapters, in both orders on both axes. Use two new absolute source checks, one for direct and one for the challenger. Check more than one reviewer setup if rankings are unstable. Predeclare any additional intervention prompted by a real weakness before rerunning development. Do not reuse qualification as an independent final test.

P7r also includes study/{accounting.py,test_accounting.py,ACCOUNTING.md} to recognize the finishing pass, the two calibration roles and the paired high-effort reference. These extra names are fixed in code. The `standard` reference reuses the unmodified high-effort outputs under a different display label so the paired scorer can distinguish two same-method configurations. The original costs remain in the initial run. Calibration proposals are controls and have no generation cost. Separately checked reviewers use a new directory with a copy of the same input cases, separate blind keys and no duplicate editor charges.

### P7r follow-up to a successful final edit

Finishing cleared the development rule. Reset the two-attempt counter. Use finish as the new baseline. A test of extra reasoning only on the preceding method cannot count against this leader. Test both increased computation on the final writing step and a different, source-led check of what the polished prose implies. Compare each on both axes with the strongest eligible incumbent. Run the same absolute checks. If the more expensive settings improve the frontier, match the direct control on effort and include upstream costs. Verify earlier xhigh drafts against the high-effort stages, including a finished counterpart if warranted. No mixing of generation costs across these runs.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7s | Correct consequential losses of meaning in the polished copy | study/{proof.py,test_proof.py,PROOF.md} | P7r |
| P7t | Make the three-stage finishing method available for whole chapters with review of all withheld suggestions | study/{revise.py,test_revise.py,USAGE.md} | P7r |
| P7u | Count structurally unusable review batches as explicit abstentions on request | study/{evaluate.py,test_evaluate.py,BLIND.md} | P7r |
| P7v | Account for added methods, record challenge outcomes and register the next evaluation | study/{accounting.py,test_accounting.py,ACCOUNTING.md,DESIGN.md,DEVELOPMENT.md,results} | P7s–P7u |

P7s starts from the finished text via --finish, with the original English and Chinese context. Use one fresh call per usual batch to check what a reader of the final prose would believe and where that differs consequentially from the Chinese, including agency, omitted relationships, ambiguity, invented motives, evidential strength, parallel references and titles. Allow only minimal necessary repairs that read as good prose. Require a local verbatim Chinese cue and preserve existing expression locks, paragraph structure and quotations. Reuse the finishing machinery with validation of the upstream method. Standard proposal rows with method proof, private withheld evidence, process(cases, args, runner=None), --batch 4. No judge feedback or labels. P7t offers --method finish via economy then anchored then finish. Retain the existing chapter behavior for earlier methods. Preserve each withheld correction with its origin visible.

P7u leaves strict behavior unchanged by default. Add --abstain-invalid-batch for evaluations only. If card coverage, duplicate IDs or blank rationales invalidate a structurally complete reply, discard all votes in that batch and abstain on each expected ID with an explanatory flag. Count affected batches and ballots separately in a private file. Do not guess IDs or score a partial subset. Retain original costs. Do not change transport, authentication, receipt or generation failures. Use the opt-in for future trials and for the invalid secondary comparison, with the same saved seed and calls. No new call to replace an unscorable preference.

For all three stages use synthetic offline tests with the study unittest suite. Check real workflows in private outside the repository. P7v will record outcomes before qualification.

For P7v include a validated count of withheld suggestions per method, separate counters for invalid review batches and discarded ballots, and allowlisted numeric summaries of terminology flags alongside continuity. These are diagnostic counts with no additional model cost. Register proof as an edit stage. The display control standard means the same lower-effort method as its opponent in each compute study, with generation charged to the development run. The private calls from the whole-chapter command are counted once in the matching whole-chapter directory.

### P7v source distinctions and human inspection

Check the two kinds of source losses seen in the completed reviews. The infrequent proofing changes suggest that another general instruction to be careful is unlikely to be useful. Keep high-effort finish as the provisional incumbent while the registered compute comparisons finish. Apply the existing net prose and harm rules, including a separate comparison to any newly eligible leader. Treat a one-vote shift within the interval as provisional and check its direction with the other reviewer. If the two reviewer directions conflict, prefer the simpler equally safe method until independent evidence supports the gain. Report clear fidelity improvements even when the prose test is inconclusive.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7w | Reconcile conflicting readings from two independent drafts | study/{reconcile.py,test_reconcile.py,RECONCILE.md} | P7v |
| P7x | Renew concrete Chinese images and voice after polishing | study/{texture.py,test_texture.py,TEXTURE.md} | P7v |
| P7y | Present private source objections, withheld suggestions and continuity problems to a reader | study/{concerns.py,test_concerns.py,CONCERNS.md} | P7v |
| P7z | Report the challenges, select qualification candidates and register chapter integration | study/{DESIGN.md,DEVELOPMENT.md,accounting.py,test_accounting.py,ACCOUNTING.md,results} | P7w–P7y |

P7w takes --cases, --finish and --direct proposal paths, P7x takes --cases and --finish. Both use the common --out, --batch 4, model and receipt options, process(cases, args, runner=None), the finishing renderer and lock rules, standard proposals and synthetic tests. Each uses one fresh pass. See only manuscript, source, eligible terms, neighbors and supplied variants. No previous reasons, ballots, method names, treatments or case labels in prompts. Use the normal high effort, account separately for all dependencies and score the same passages in both orders on both axes. Never supply reasons from a measurement to an editor.

P7w shows a second reading of the same story from the independent direct edit. Validate all inputs. Locate meaning disagreements, adjudicate each against Chinese in context, and write the strongest natural line only where a repair is needed. The second reader could be wrong. Investigate who acts on whom, with what force or certainty, suppressed links, and the actual object of a predicate. P7x is independent of this method and of direct. Give the translator another chance to keep the author's concrete images, syntax and register, including strange physical imagery and rhetorical shifts an efficient line edit may have normalized. Avoid adding details or inventing emphasis.

P7y is a private, standalone offline report. Accept --root pointing to the completed chapter command directory and --out pointing to a new HTML file. Include numbered source and English context for findings, a clear account of what is uncertain or unavailable, and navigation among meaning concerns, terminology, continuity and withheld changes. Prioritize possible damage including agency loss and changed quotation boundaries. Keep repairs separate from regressions. Respect immutable owner-only output, HTML escaping and offline policy. Expose a Python function build(root, out) for later integration. Tests use synthetic data only. This report never silently changes a manuscript.

### P7z composition after the higher-effort test

Raising just the finishing step to xhigh won on English with both reviewers and had no detected material regressions on development. Moving all three stages to xhigh lost 7–8 against this setting on prose. Treat mixed effort as the provisional leader subject to the direct xhigh comparison. Before reading any results from qualification, prepare the previously specified unchanged, high direct and high economy, anchoring and finish controls plus xhigh direct and mixed-effort finishing. These are fixed inputs and comparable controls regardless of which challenger wins.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7aa | Test image recovery immediately before the final line edit | study/{detail.py,test_detail.py,DETAIL.md} | P7z |
| P7ab | Expose finishing effort, reconciliation and the offline review report | study/{revise.py,test_revise.py,USAGE.md} | P7z |
| P7ac | Count joint changes in prose preference and source fidelity | study/{joint.py,test_joint.py,JOINT.md} | P7z |
| P7ad | Register qualification results and the pre-confirmation decision | study/{DESIGN.md,DEVELOPMENT.md,accounting.py,test_accounting.py,ACCOUNTING.md,results} | P7aa–P7ac |

P7z adds accounting for reconcile, texture and the new methods below. P7aa takes --cases and --anchored and the usual inference options. Reuse the texture prompt and renderer on the anchored version before any finishing. Output method detail. Expose process(cases, args, runner=None). The same module offers --detail instead of --anchored for a subsequent stage that passes the detail version through the existing finishing prompt and safeguards. Output method refinish, via refinish(cases, args, runner=None). Validate all actual upstream method and input contracts before adapting a local copy. Two separately resumable calls, default batch four and independent effort flags. Use high on detail, xhigh on refinish. Test against the mixed-effort incumbent. Check both source and prose for the same pairs and audit material risks.

The other development challenge uses independent high-effort direct reading and high-effort reconciliation after the mixed-effort finish. Compare it to the same incumbent. The prior high-effort reconciliation restored three references to an acting party in a recurring prophecy, including a loss missed by general proofing. Its passage results were neutral to weak. If the mixed-effort editor remains the leader, also test the highest supported CLI effort on just the last pass, keeping the first two high. Compare any new leader with the matched direct control and both challengers as necessary. Do not drop an incomplete batch to select a winner. The current source threshold applies. The existing two-miss and qualification rules continue to apply.

P7ab adds --finish-effort for finish and reconcile only. The flag overrides the effort of the finish stage alone. Store it in the manifest when specified. Keep old runs compatible. Reconcile requires finish and direct. Merge withheld decisions across prerequisites. After chapter outputs, build the offline report via concerns.build and the replay-safe publishing helper. Use distinct fresh destinations for the unaudited and audited reports. Make existing private outputs reusable. Test synthetic integration and mismatched flags. Keep method selection explicit.

P7ac is model-free. Use --prose and --fidelity pointing to a pair of comparison folders for the same left and right methods on the same cases. Validate rubric, method direction, counts and case coverage, account for all abstentions, identical pairs and reversals. Print a safe numeric cross-tabulation of stable wins, losses and the remaining outcomes from the right side's perspective, including right wins on both axes and how many English wins the source judge opposed. No text, path, labels supplied by a caller, raw votes or IDs in output. Do not assume that private keys in independent assessments share a seed. Test synthetic mismatches, abstentions and invalid counts.

Confirm the most promising effort mix against direct and unchanged on qualification. Compare high effort with the mixed effort as a sensitivity test. Use absolute source checks and diagnose failures independently. Predeclare the final choice and flag any weak or ambiguous evidence. No deployment or changes to dev.

### P7ad returning to the direct reading

Nine of the 15 English wins for the mixed-effort finish went the other way on meaning against xhigh direct. Its net fidelity was −20 points. The first qualification result for the standard finish also favored direct on meaning. Important modifiers, the object of a comparison and the force of uncertainty can disappear even when the English reads beautifully. Keep qualification separate, with all attempts named. Test a different family on development before any further qualification. Reserve final and transfer unchanged.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7ae | Edit a direct draft with explicit tests of what each line asserts | study/{line.py,test_line.py,LINE.md} | P7ad |
| P7af | Compare exact phrase substitutions in place of full paragraph rewriting | study/{splice.py,test_splice.py,SPLICE.md} | P7ad |
| P7ag | Inspect proposed changes separately and selectively retain only supported improvements | study/{selective.py,test_selective.py,SELECTIVE.md} | P7ad |
| P7ah | Compare these alternatives, register chapter integration and final selection criteria | study/{DESIGN.md,DEVELOPMENT.md,accounting.py,test_accounting.py,ACCOUNTING.md,results} | P7ae–P7ag |

Each new method consumes --cases and --direct. P7ag also takes --candidate with validated line, splice or finish proposals. Use the usual --out, --batch 4, --workers, --model and --effort. Export process(cases, args, runner=None) and emit standard proposal rows, named line, splice and selective respectively. Use only source, earlier English, current draft(s), optional local terms, and passage context. Keep working names and quotations. Check every upstream method, exact coverage, digest, counts, structure and status. Track withheld suggestions with global paragraph numbers. No measurement data, preference vote, reviewer prompt, audit, reason or answer key may enter generation. Use independent synthetic tests. P7ad adds fixed labels to accounting. No generic external dependencies.

P7ae works from the direct draft with a bilingual line editor. Use the validated rendering and safeguards available through detail and finish. Prioritize the writer's specific voice, cadence and vivid diction. A new line must carry the exact claims and implications of the source, including its images and degrees, with no added or missing entailments. P7af uses a different mechanism to curb unintended drift. Generate at most a few exact, local before/after spans for each paragraph of the direct reading, each with a verbatim Chinese cue. Reject ambiguous, empty, overlapping, cross-line or unsupported replacements. Apply by original offsets, protecting quotation structure, names and paragraph layout. Do not turn this into a full-paragraph replacement strategy.

P7ag is independent of how the two proposals were generated. A fresh bilingual editor considers disagreements in the context of the passage. For each changed paragraph it may select either version verbatim, with the direct reading as fallback on uncertainty, evidence failure or lack of benefit. Prefer a real stylistic gain with equivalent or stronger source support. Check source imagery, scope and contrastive details as well as agency, facts and voice. Validate a source cue for selected changes. No recomposition or new prose. Track decisions privately. Omit all-identical cases from requests, retain them in output. Use a single standard edit cost stage.

Evaluate high-effort direct as the common draft and score both new editors against direct and the eligible leading prose method. For P7ag test selection between that same direct and the best eligible direct-based revision, or the standard finish if neither proves eligible. Check stability against the stronger xhigh direct, and if necessary test using that stronger input, with high effort on subsequent edits. Count all extra calls. Prefer a simpler, faithful editor for small or unstable differences. Follow the two-attempt rule on any new leader. Qualification is a diagnostic for loss of source information. It is never a second independent holdout once reviewed.

### P7ah direct draft integration and remaining comparisons

On development, direct followed by a bilingual line edit won 14–2 for prose and 10–0 for meaning against the direct reading. Six passages won both and no stable prose win lost on meaning. Restricted phrase editing won 12–3 and 12–1 against direct. Both merit qualification. The tests of maximal effort, moving image recovery earlier, using a stronger direct reading and selecting individual lines remain development challenges. Record their results even if they fail. The earlier qualification comparison of direct versus a mixed-effort finish found the same source losses with the second reviewer. Preserve the final and earlier edition splits.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7ai | Expose direct-based methods, their effort settings and the right dependencies in the chapter command | study/{revise.py,test_revise.py,USAGE.md} | P7ah |
| P7aj | Test whether exact local refinements improve a literary line edit further | study/{refine.py,test_refine.py,REFINE.md} | P7ah |
| P7ak | Explain withheld alternatives and distinguish fragment suggestions in the private report | study/{concerns.py,test_concerns.py,CONCERNS.md} | P7ah |
| P7al | Select after qualification, integrate any remaining winner, prepare confirmation | study/{DESIGN.md,DEVELOPMENT.md,accounting.py,test_accounting.py,ACCOUNTING.md,revise.py,test_revise.py,USAGE.md,results} | P7ai–P7ak |

P7ai exposes explicit --method line or splice using direct as the first stage. For --method selective use line and its existing direct draft, without invoking direct twice. Add --direct-effort only for line, splice and selective to optionally raise the first-stage effort while keeping the later edit at high. Record explicit settings in run.json and keep older replay behavior. Report each withheld change by stage. Preserve strict errors and data privacy. Test all three command paths, replay, failure and effort scope using synthetic responses.

P7aj reuses the splice prompt and exact span checks, with --cases, --line, standard job options, process(cases, args, runner=None) and the output label refine. Validate a real line draft before adapting a local copy to the span editor. Respect inherited protections. Test at high on the same high-effort direct and line stages. Compare with line itself and direct. Consider it alongside the selective check and splice alone. Check against any new leader before ending the search.

P7ak needs only the report module and its tests and guide. Distinguish the private before/after fragment from an entire paragraph. Translate fixed known reasons to understandable guidance, including uncertainty, unsupported source, ambiguous span, overlap, extent, quotation boundaries and protected terms. Do not render arbitrary caller instructions. Keep previous reports byte-identical where the new cases do not apply. Verify synthetic records for the methods described above.

Compare the strongest development alternatives head-to-head, including selective versus line, splice versus line, and line on xhigh direct versus line on high direct. Also test one more pass of precise substitutions after line. A version that sacrifices source precision against direct remains ineligible. For previously unused qualification variants keep the same primary and secondary rules and report reader disagreement. When several candidates are comparable, choose the lowest-cost variant supported by both axes. Assess the chosen method against direct and original on the final sample and earlier edition, plus sensitivity checks from the second reviewer. Do not revisit generation after freezing.

### P7al candidate and confirmation protocol

Keep the high-effort direct draft followed by a high-effort line edit as the leading eligible method. The phrase-level alternative drew the head-to-head prose comparison in development then lost 0–9 on qualification. Adding a selector after line lost 0–5 on development prose and improved meaning on three passages. The two-attempt criterion has been reached for the current leader. Finish the additional cost and order checks. Change the choice only if the preregistered criteria support a more capable balanced method and it qualifies. Neither the final sample nor the earlier edition may enter that decision.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P8a | Lock the winner, workflow, inputs, thresholds, reporting and retry rules before confirmation | study/{DESIGN.md,DEVELOPMENT.md,PREREGISTRATION.md,freeze.json} | P7al |
| P8b | Verify confirmation and report aggregate results and practical instructions | study/{README.md,RESULTS.md,USAGE.md,results}, packages/writer-bench/README.md | P8a |

P7al includes refine in stage accounting. Before P8a verify full-chapter behavior and the remaining effort and selection comparisons. P8a commits digests of the generated private evaluation inputs or their existing chapter files and code paths, the exact effort, blind scoring procedure, exclusion rules and planned analysis. Use untouched chapters 1583–1594 and the earlier edition as separate tests. Run each primary comparison with a fresh random private key and both orders. Compare the selected version with unchanged and the matched direct version for prose and source fidelity. Collect the standalone source review of both edited versions. As a sensitivity check run the direct comparison for both rubrics with the other model. Publish any material losses and discordant findings even if the primary prose test is positive.

The product remains a proposal and review workflow. Distinguish relative preference from an error rate, and a verified model finding from a human judgment. Do not pool the earlier edition with the primary sample or include overlapping whole chapters as independent evidence. Report total measured consumption for distinct receipts, including unsuccessful attempts. The runtime of parallel calls sums to more than wall time. Private readings, evidence and request receipts remain outside Git. The owner requested fast-forward publication to main and translation-experiments. Both receive the same verified commits. The default dev branch is unchanged.

### P7am qualification exception for a successful third step

Before freezing, the extra phrase-level pass after the direct and line edits beat the line edit by 12–3 for prose and 7–2 for source meaning. This is a different result from phrase editing alone. Insert the following work before P8a. Reset the plateau count if the combination remains eligible. It must clear the existing harm and direct comparison rules. Use the same six qualification chapters for a head-to-head diagnostic and report its reuse. Check the three-pass output on the whole chapter with the earlier agency issue. Prefer line if added complexity does not improve its result on qualification.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7am | Register the exception and extra effort comparisons | study/{DESIGN.md,DEVELOPMENT.md} | P7al |
| P7an | Add the refinement method and optional last-stage effort to chapter processing | study/{revise.py,test_revise.py,USAGE.md} | P7am |
| P7ao | Test diminishing returns by repeating one exact span pass | study/{repeat.py,test_repeat.py,REPEAT.md} | P7am |
| P7ap | Verify reproducibility of standalone aggregate preference comparisons | study/{verify.py,test_verify.py,VERIFY.md} | P7am |
| P7aq | Register the plateau decision and incremental costs | study/{accounting.py,test_accounting.py,ACCOUNTING.md,DEVELOPMENT.md,DESIGN.md,results} | P7an–P7ap |

P7an adds --method refine via direct and line with --direct-effort support. An optional --refine-effort override applies only to the final refine edit and appears in run.json only when set. All stages use the existing defaults otherwise. Include withheld suggestions from all stages. Test independent effort scope, immutable replay and failure handling. Do not change prior reports.

P7ao accepts --cases and --refine plus shared inference options. Method repeat takes the output of refine and applies the same span editor to that version once more. Validate real input and reuse prior machinery with no added instructions. Test via process(cases, args, runner=None) and synthetic inputs. P7ap is offline only. Given --cases, --left, --right, --prose and --fidelity (files for input proposals and directories of review outputs), verify both sets of keys correspond exactly to reconstructions via evaluate.compare and blind.packet using their saved seeds. Compare both methods, statuses, and the original case digests. Validate the ballots via joint.report. Output only the numeric joint report, never any input data, paths, keys or votes. Expose verify(cases, left, right, prose, fidelity) accepting paths. Exercise swap, substitution, tampering and role mismatches. This closes a gap in cross-rubric verification where two different outputs could have the same method name.

Compare the high-effort combination with three variations on the same development drafts. First raise the initial direct reading to xhigh. Separately raise only the refinement to xhigh. Finally try one more high-effort span pass. Keep the direct control matched to the initial reading for these variants. Include dependent calls once. If an apparent gain is small or unstable, check its sign with another reviewer or qualification, retaining the simpler version when it does not repeat. The maximum-effort finish on the competing architecture is a sensitivity probe, subject to the earlier direct and source safeguards. No change to the locked confirmation inputs, the paragraph selection algorithm, or the existing order of confirmation and reporting. P8a now depends on P7aq.

### External validity check, separate from novel selection

The user asked which tests depend on established external benchmarks. Our literary test pairs private passages with their Chinese and uses our own evaluation protocol. A small DITING-derived sample checks a reviewer, not the editor. Extend the older [professional editing diagnostic](../translation-improvement/transfer/README.md) to the new editor so we can compare actual proposals with external professional decisions, independent of any model vote. Freeze this diagnostic before running it. Do not change the literary tests or choose a fiction method using this result.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| X1 | Register external comparison and keep it outside selection | study/DESIGN.md | P7am |
| X2 | Adapt the locked WMT subset to the bilingual editor and existing scorer | study/{external.py,test_external.py,EXTERNAL.md} | X1 |
| X3 | Check literary benchmark access, external validity and interpretation | study/BENCHMARKS.md | X1 |
| X4 | Publish numeric external comparison and limitations | study/{EXTERNAL.md,results/external.json} | X2 |

X2 consumes the prior transfer suite without modifying it or its software. CLI prepare --data DIR --out DIR reads only the pinned tasks and validates the task SHA-256 from the prior study. Each case uses an anonymous deterministic ID, one source paragraph, one English paragraph, no neighbors or glossary, a separate document number and the usual case contract. Never show the professional edit or annotations to the model. CLI score --data DIR --cases FILE --proposals FILE --out DIR validates the same inputs, writes private complete protocol records and reuses the original wmt.analyze for scoring. Accept method original, direct, line or refine only. Preserve actual fallbacks and failures. Emit only validated numeric aggregate summaries to stdout. Test on synthetic input. Run the complete 120 documents, retaining the original stratification. Report preservation, exact match, closer, farther, equal and aggregate token edit distance to the professional reference in each stratum. Preserve the earlier scorer definition of token including punctuation. Lock the same GPT-6.3 Astra high effort and the same prompts used in development. Editing batch four. Use no source reviewer in this diagnostic. Compare original, direct, line and refine.

X3 documents which public materials are used, how they differ from published leaderboards, and which stronger Chinese literary resources are accessible. Inspect the existing study and public documentation only. No registration, new manuscript or other data acquisition, private files or model calls required. Keep links reproducible and separate observations from suggestions. The released WMT collection includes reviews, news and manuals. A single available professional rendering is not an exhaustive list of good translations. An exact match can penalize idiomatic alternatives. The previous study used these examples, so label the result as a reused transfer diagnostic. Never claim representative performance or a shared-task score.

### P7aq diminishing returns from repeated small edits

The second span treatment improved over the first by 12–2 on prose and 9–2 on meaning. Against the line edit, the same treatment won 15–2 and 9–2. A single extra span pass had improved meaning but failed to improve prose consistently on qualification. Check how much of the apparent benefit survives both fresh content and comparison with the original line edit. Keep the more economical line version as primary unless the added treatment has stable evidence on both axes.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7ar | Test two more applications with the same span instructions | study/{repeat.py,test_repeat.py,REPEAT.md} | P7aq |
| P7as | Make the second span pass available to the chapter workflow | study/{revise.py,test_revise.py,USAGE.md} | P7aq |
| P7at | Measure paragraph reversions, edit counts and retained improvements privately | study/{trajectory.py,test_trajectory.py,TRAJECTORY.md} | P7aq |
| P7au | Finalize the development decision, register any final workflow integration and costs | study/{DESIGN.md,DEVELOPMENT.md,ACCOUNTING.md,accounting.py,test_accounting.py,revise.py,test_revise.py,USAGE.md,results} | P7ar–P7at |

P7aq adds repeat to accounting. P7ar keeps the invocation and outputs for --refine identical. Accept one of --refine, --repeat or --third as input, requiring the corresponding real method. Output methods repeat, third and fourth respectively. Keep the process(cases, args, runner=None) interface compatible, each invocation a single, independently resumable model stage. Validate protected expressions, method and article structure, and retain all span safeguards without adding new instructions. Test the third and fourth passes on development against the best eligible iteration. Additional changes on these same passages must generalize before they count. Assess each promotion against the original two-pass line result and investigate credible gains on qualification. Reject changes that lose the direct meaning safeguard or introduce additional material harm. Prefer a simpler workflow over an advantage that reverses on fresh content.

P7as adds --method repeat via direct, line, refine and repeat. Share one direct draft, keep all review decisions attributable to their stage and support --direct-effort. For repeat restrict --refine-effort to the refine stage alone, retaining the base effort for repeat. Test normal runs, retries, overrides and replay without duplicate calls. Existing runs and reports must continue to resume.

P7at adds a standalone offline program --cases and repeated --proposals in chronological order, with trajectory(cases, proposals) taking loaded inputs and returning a list of safe per-step numeric aggregates. Validate identities, layout, status, counts and exact case digests. No model calls. From the original, then against the preceding stage, count changed paragraphs, unchanged, first edits, re-edits, reversions to an earlier version and reversions to the original, plus the surviving net changes from the original. Count exact paragraph text, with overlapping reversions identified as such. No original text, method strings from data or case IDs in output. Report editing activity separately from literary quality.

P8a depends on P7au. The WMT check runs separately and has no influence on this decision. Keep the standard high-effort direct and line pair as the predeclared primary if further gains are equivocal. One additional treatment may appear as a named secondary comparison for the tradeoff between cadence and source nuance. No post hoc choice of the better confirmation result.

### P7au final source challenge and review safeguards

The first three span treatments all lost the prose comparison with line on reused qualification passages, while winning on fidelity. Retain line provisionally. Complete the fourth comparison and test one different response to the documented source errors. Hold fixed the first two stages and make a minimal factual repair only where a concrete discrepancy survives a reading in context. Evaluate this on development and the same qualification cases, recording the reuse. Watch for introducing new errors, losing the prose advantage and correcting only a known item. Use the existing two-miss and direct safeguards. The same fresh confirmation and separate transfer check remain locked until P8a.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7av | Restrict a final span pass to supported source discrepancies | study/{precision.py,test_precision.py,PRECISION.md,splice.py} | P7au |
| P7aw | Make offline comparison robust to blank optional alignment notes | study/{reader.py,test_reader.py} | P7au |
| P7ax | Count how many final changes carry local source evidence | study/{coverage_report.py,test_coverage_report.py,COVERAGE.md} | P7au |
| P7ay | Resolve final comparisons, costs and workflow choice | study/{DESIGN.md,DEVELOPMENT.md,ACCOUNTING.md,accounting.py,test_accounting.py,revise.py,test_revise.py,USAGE.md,results} | P7av–P7ax |

P7au registers third and fourth in cost accounting. P7av uses the same interface as refine.py, accepting --line and the usual --cases, --out, --batch and model options. Reuse the validated upstream card, span response schema and substitution checks. Give the editor no other draft than the original and line, and no scores. Emphasize entailment, agency, threshold, comparison, time and modality. Refuse punctuation-only supporting cues in this new stage. Thread a keyword-only lexical_cue flag through splice validation, defaulting to the existing behavior. This preserves the original cue for review without rewriting the response. Output method precision. Compare with line and direct, using both rubrics and the separate source audit.

P7aw skips missing or whitespace-only optional notes without weakening validation for malformed types, unsafe text or any required fields. Preserve output for ordinary notes. P7ax provides a standalone offline coverage(cases, direct, line) function and --cases, --direct, --line CLI. Validate matched methods, IDs, digests, counts and layout. Count paragraphs, final changes vs original, final changes inherited unchanged from direct, final changes newly edited by line, changed final paragraphs with a line evidence entry whose cue is a literal focus substring containing a letter or number, and changed paragraphs without that support. Count unique paragraphs using chapter-local positions. No private IDs or text in output. Use synthetic tests, no model calls. This is an indicator of the scope of the evidence, never a guarantee of correctness. Independent of the decision.

P7ay adds precision to accounting. Integrate any selected additional method with the chapter workflow before locking. P8a depends on P7ay. Report adverse outcomes and the limits of evidence and of the screens, even when stable preferences are positive.

### P7ay check whether the fourth phrase edit is a local peak

The fourth phrase treatment beat the line edit for both reviewers on the qualification point estimates, with a much clearer fidelity advantage than prose advantage. It passed the direct and harm checks. Test two more depths against the fourth **itself** using the same instructions. These are the remaining tests of the strongest challenger. An adjacent comparison alone cannot qualify a treatment. Require the existing prose and harm rule on both development and qualification vs fourth, no worsening of net fidelity against fourth, and the existing direct and line checks before promotion. Resolve a marginal sign with the second reviewer. Keep the simpler version if signs disagree. Avoid repeated sampling to rescue a miss. If these trials do not add a reproducible gain, stop this search. The final estimate uses new inputs.

| ID | Scope | Files | Depends on |
| --- | --- | --- | --- |
| P7az | Add fifth and sixth applications for the depth check | study/{repeat.py,test_repeat.py,REPEAT.md} | P7ay |
| P7ba | Support the fourth treatment and narrow factual option in the private chapter command | study/{revise.py,test_revise.py,USAGE.md} | P7ay |
| P7bb | Account for both tests and record the choice for confirmation | study/{DESIGN.md,DEVELOPMENT.md,ACCOUNTING.md,accounting.py,test_accounting.py,revise.py,test_revise.py,USAGE.md,results} | P7az,P7ba |

P7az adds --fourth and --fifth to the existing repeat.py mutually exclusive inputs. Check the actual method and output fifth and sixth respectively, leaving existing prompts and contracts unchanged. P7ba registers fourth, third and precision in revise.py. Use repeat.process for third and fourth with the immediate preceding draft, and precision.process on line. Do not require any new flags. Preserve --direct-effort on these methods and --refine-effort on third and fourth for the first phrase pass only. Require normal withholding, retry, replay, effort and validation behavior. Explain the stage count and citation limits. No change to the defaults. P7bb accounts for fifth and sixth and integrates a deeper workflow only if selected. P8a depends on P7bb. Lock exactly one primary and at most one secondary treatment. The original and direct comparisons and the second reviewer remain required for the primary.

### P7bb decision

Choose **fourth** as the primary candidate for confirmation and **line** as the secondary. These are the direct bilingual edit and line edit, followed in the primary only by four successive short phrase edits. The full method uses six editing stages. Both reviewers preferred the fourth treatment over line on both qualification axes. Later gains failed to repeat across development and qualification. The smaller comparator measures the value of four extra applications. The previous three-stage refinement is still available for manual review. Use the confirmation protocol once P8a is registered. Do not select a new winner on confirmation.
