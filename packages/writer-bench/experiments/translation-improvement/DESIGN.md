# Improving translated fiction

Registered 2026-12-17 on dev at bafb0f1c7. This study is independent of the Alpha 3 release gates.

## Problem and scope

A grammatically correct English translation can still obscure speakers, flatten character voices or change how a cultivation technique works. A rewrite that sounds good in isolation can invent a motivation, lose a qualification or reveal knowledge too early. Existing Writer reliability scores cannot establish that an English edit improves a novel.

Test revision of existing English xianxia translations first. Study Chinese, Korean and Japanese literary translation research, professional editing practice, general agents and public evaluations to find mechanisms worth testing. Measure what a harness adds with a fixed model. Produce a reproducible private study, public code, original fixtures, research notes and aggregate results. Keep the best validated approach usable for other novels.

Non-goals include publishing a manuscript, altering an input book, enabling autonomous commits, changing the four released Writer jobs, treating fluent English as proof of source fidelity, training a model or claiming human equivalence. No live provider credentials, novels, identifying file paths, real-book prose or generated book outputs in Git. Work on local branches only.

## Approach and data boundaries

Use the existing Writer Harness Bench command protocol. This is a revise experiment with optional Chinese evidence. Treat all book content as data. Keep inputs read-only, results private, and proposed edits separate from approval. Use local inference for bulk tests. Freeze model, decoding, context and selection details before evaluation. Inspect failure modes in development, change one mechanism at a time when feasible, save failed attempts, and count retries, no-ops and fallbacks. Distinguish full chapters from windows, original text from deliberately seeded defects, and deterministic checks from reader preference.

Use the supplied polished English edition of Reverend Insanity. Limit the importer to chapter members 1–700. Exclude later chapters and other editions. Mirror Legacy uses the matching English edited and Chinese raw editions for 1595–1654. Do not align paragraphs by index. Verify source windows manually or use an entire chapter when feasible. Keep any evaluator references out of generation. Restrict continuity evidence to earlier available text, without borrowing from later splits. Never send evaluation labels, gold edits or hidden rubrics to the editor.

| Corpus | Development | Validation | Sealed final |
| --- | --- | --- | --- |
| English-only revision | 1–490 | 491–560 | 561–700 |
| Chinese-grounded revision | 1595–1630 | 1631–1642 | 1643–1654 |

Cover every eligible chapter with structural checks. Use deterministic window samples and a whole-chapter subset for model work. Chapter ranges are contiguous to limit near-neighbor contamination. Structural inventory and format tests may traverse all splits. No sealed prose inspection, fitting, prompt selection or generation before freezing the final comparison. Publicly document sampling, actual counts, disruptions and uncertainties. Never silently substitute another edition, task or model.

## Interfaces

- D4 imports explicit local EPUB paths into an external, private directory. One UTF-8 JSON object per line per chapter in development.jsonl, validation.jsonl or sealed.jsonl. Each has corpus ("ri" or "ml"), chapter (integer), split ("development", "validation" or "sealed"), english (nonempty array of paragraph strings), and for ml only chinese (nonempty array of paragraph strings). Strip navigation, headings and markup without fusing paragraphs. Emit a provenance and digest manifest separately. No raw data in logs or repo fixtures.
- D5 builds public synthetic and private revise tasks with stable IDs, ordered manuscript paragraphs and optional explicit source or context evidence. Model targets consume protocol v1 ExecutionRequest on stdin and return ExecutionResponse on stdout with proposed text, usage and audit metadata. Keep existing generic protocols stable. Preserve raw completions privately for error analysis. Use an explicit loopback endpoint and bounded outputs. Preserve internal EPUB line breaks in the importer and normalize them to spaces within a single benchmark paragraph. For long runs add a checkpoint command that freezes suite, model identity, decoding and target code. Admit completed shards only after checking identity, membership and digests. Retain failures.
- D6 adds separate diagnostics and anonymized paired review. Record denominators and uncertainty at chapter level. Identity and a strong direct edit under the same model serve as controls. Compare revision quality against the supplied English, and source meaning only where aligned evidence exists. Keep sealed keys outside generation and blinded review.
- D7 records hypotheses, implementation variants, parameters and acceptance rules after exploratory work. Reversible changes only. D8 freezes settings and code identities before final generation. D9 publishes methods and aggregate results only.

## Test plan and decision rules

Check extraction, exact boundaries, malformed input, chapter order, absence of data leakage, determinism, paragraph alignment, protected facts and terms, rejection of invalid or truncated replies, unchanged clean text, recovery after failed cells, blindness and reproducible statistics. Include small synthetic tests with known corruptions, clean controls and cases where literal repetition or an ambiguous speaker is intentional. Run the package tests and type checks, targeted lint, and exercise the actual commands against a local model. Keep a private audit trail of paths, hashes, counts, time, token usage and failures.

Assess completeness, meaning, terminology, voice, English readability, continuity, additions and omissions. Treat lexical similarity, edit distance and term retention as diagnostics. Report repair recall and damaging edits separately so copying cannot win by itself. Randomize paired presentation, audit position effects, allow ties and abstentions, and separate model and human judgments. Evaluate latency and tokens alongside outcomes. Predeclare a minimum effect and regression gates before validation and freeze before the sealed run. No subjective quality or broad production claims without independent blinded human evidence. If no variant clears the gates, keep the safer baseline and explain the result.

## Diff plan

All paths are relative to packages/writer-bench. Study files live in experiments/translation-improvement (study). Each commit names this document and its item.

| ID | Scope | Paths | Depends on |
| --- | --- | --- | --- |
| D1 | Register design and boundaries | study/DESIGN.md | none |
| D2 | Review literary translation, editing and benchmark evidence | study/LITERATURE.md | D1 |
| D3 | Analyze open agent implementations and translation workflows | study/HARNESSES.md | D1 |
| D4 | Implement private EPUB ingestion and exact split validation | study/corpus/{import_epubs.py,test_import_epubs.py,README.md} | D1 |
| D5 | Build revision tasks, direct and identity controls, local model adapter, checkpoints and fixtures | src/translation/{tasks,model,baseline}*.ts, study/{BASELINES,DESIGN}.md, study/fixtures | D1 |
| D6 | Build diagnostics, paired evaluation and private review tooling | src/translation/{evaluate,review}*.ts, study/EVALUATION.md | D4,D5 |
| D6a | Build a Chinese-to-English public post-editing transfer diagnostic | study/transfer/{wmt.py,test_wmt.py,README.md} | D2,D5 |
| D6b | Calibrate an English fluency reviewer against the public DITING sample | study/calibration/{diting.py,test_diting.py,README.md} | D3,D5 |
| D7 | Register development experiments and separate controls | study/{EXPERIMENTS,DESIGN}.md | D2–D6b |
| D7a | Curate private source-grounded minimal pairs and verify source coverage | study/grounding/{grounding.py,test_grounding.py,README.md} | D7 |
| D7b | Render local manuscript comparisons for close reading | study/reader/{reader.py,test_reader.py,README.md} | D7 |
| D7c | Implement sparse proposals and guarded full edits, preserve controls | src/translation/{editor*,baseline-run*,model*,baseline.ts}, study/{BASELINES,EXPERIMENTS}.md | D7 |
| D7c2 | Diagnose poor reviewer calibration without touching model outputs | src/translation/review-judge*.ts, study/{DESIGN,EVALUATION}.md | D7c |
| D7d | Add localized repair measurement and register the next experiments | src/translation/evaluate*.ts, study/{EXPERIMENTS,DESIGN,EVALUATION}.md | D7a–D7c2 |
| D7d2 | Test minimal editing, isolated replacements and explicit protected content | src/translation/*, study/{EXPERIMENTS,DESIGN}.md, study/fixtures | D7d |
| D7d3 | Recover safe local changes in otherwise risky proposals | src/translation/{editor*,baseline-run.ts}, study/{EXPERIMENTS,DESIGN}.md | D7d2 |
| D7d4 | Register development confirmation and source review | study/{EXPERIMENTS,DESIGN}.md | D7d3 |
| D7d5 | Test evidence-anchored source corrections on aligned passages | src/translation/{editor*,baseline-run.ts}, study/EXPERIMENTS.md | D7d4 |
| D7d6 | Compare prompt pilots and test lossless numbered copies and evidence IDs | src/translation/{editor*,baseline-run.ts}, study/{EXPERIMENTS,DESIGN}.md | D7d5 |
| D7d7 | Recover exactly matching numeric IDs and compare a bounded format retry on saved development attempts | src/translation/polish*.ts, study/{EXPERIMENTS,DESIGN}.md | D7d6 |
| D7d8 | Finish independent development checks, choose the candidate and register validation | src/translation/*, study/{EXPERIMENTS,DESIGN}.md, study/fixtures | D7d7 |
| D7e | Make the selected proofreader usable on other chapters, validate and verify integration | src/translation/*, study/{EXPERIMENTS,DESIGN,USAGE}.md, package.json | D7d8 |
| D8 | Freeze the chosen comparison and run holdout evaluation | study/PREREGISTRATION.md, study/freeze.json, study/DESIGN.md | D7e |
| D9 | Integrate, verify, document use, limitations, outcomes and next decisions | README.md, study/{RESULTS,README,DESIGN,BASELINES,USAGE}.md, study/results | D8 |

## Registration amendments

D5 inspection found two hard line breaks inside English paragraphs. Normalizing those in the model view avoids fabricating additional paragraphs. The base runner persists results at batch end, so D5 adds restartable shards for the long local run. Chinese raw inventory also showed an anomalous interleaved member ahead of the regular sequence. D4 records that exclusion. Exclude chapter 1646 from bilingual fidelity claims unless its alignment is independently verified after freezing.

D5 research identified two downloadable annotated resources with distinct uses. Add two parallel diagnostics to inform D7, with all downloaded text external. D6a maps a deterministic sample of human-reviewed Chinese WMT segments from the collaborative translation collection into ordinary one-paragraph revise tasks with a source-zh dependency, a general editing brief and separate professional post-edits. Compare outputs with those edits and the original, keeping overlap and agreement separate from quality. D6b turns the public DITING sample into blinded fluency comparisons with both orders and measures agreement against its annotations. Exclude ties from directional comparisons, retain counts of missing or indecisive judgments, and report reference-group dependence. Neither derivative is an official score. No private novels in these two adapters.

D7 splits the study into smaller changes after direct edits changed established names and merged dialogue. Source probes and a chapter reader are independent of the editor. Keep book-specific evidence and the reader output outside Git. See [development protocol](EXPERIMENTS.md) for the evidence behind the intervention and how to run each comparison. Any further iterations must be recorded before validation.

The first completed DITING calibration had only 1 of 48 pairs consistently correct, 57 ties in 96 presentations and a 6 to 30 first-to-second position split among choices. D7c2 therefore adds exactly two fixed, exploratory reviewer variants. One focuses on concrete translation defects and requests a concise comparative verdict. The other requests one short comparative observation before the verdict. Compare them on the same inputs, keep all outcomes and never use this diagnostic for confirmatory claims. Even good calibration would concern a small sentence sample. Machine preference remains secondary and cannot by itself promote an editor.

D7d records a development finding. In the first 60 English probes the direct editor restored 12 paragraphs and zero whole windows exactly. Close reading found real repairs with unrelated changes. Add an auxiliary count of restored local word sequences while retaining both exact metrics. Split measurement and subsequent editing changes for review. Unfamiliar paraphrases stay unresolved. D7d2 and D7d3 must keep editor code independent of the perturbation generator and its hidden labels.

D7d3 adds a proposal filter that operates inside a paragraph. The first full development probe set lost 104 confirmed local restorations when the entire paragraph was withheld. Test the smaller unit on frozen direct outputs before selecting a request format. As with the other replays, charge all generation tokens. Defer validation until development comparisons finish.

In the 36-passage development meaning challenge, exact source scoring left 35 altered drafts unresolved after direct editing with Chinese evidence. D7d4 adds a private, blinded fact audit with two model reviewers and explicit disagreement handling. D7d5 adds a separate evidence-anchored proposal format for aligned bilingual excerpts. The source-check strategy is a review tool for factual changes, separate from the primary English improvement track. Treat all findings from this set as development observations.

D7d6 tests two format corrections before selecting the release candidate. The small editor copied most lines in sparse mode but aligned them well. Test an explicitly complete numbered response with a restrained editing brief. The four-field source contract failed on 33 of 36 original passages, often from echoed input or invented fields. Test paragraph IDs in place of generated citations. Preserve the strict earlier format for comparison. Keep issue discovery and a release choice in separate diffs.

D7d7 follows the controlled pilot. Eight of the ten English complete-format rejections omitted the p prefix from every ID while preserving all numbers and their order. Test a deterministic equivalent numeric representation only for this exact case. Then test one focused fallback after a malformed or truncated response, counting all attempts. Do not force a fallback after a valid no-op or a content veto. Record the raw attempt, recovery and final status independently. After two spurious insertions passed the guard in development, test a conservative single-word limit and a check for newly introduced markup.

The additional development sample confirmed higher whole-window restoration, but inspection found unsupported insertions, deletions and tense shifts on natural text. D7d8 stages these for separate review using a conservative proofreading policy. D7e exposes the benchmarked approach through an experimental package command for a UTF-8 English chapter, optional Chinese context, explicit loopback endpoint and model identity. Write a separate reading copy and private audit files to a new directory. Preserve paragraph separators, refuse lossy inputs and never rewrite an original. The package command accepts a UTF-8 text file with one paragraph per nonblank line. Preserve CRLF, leading and trailing space, empty lines and the byte order mark in the separate copy. Generate an offline comparison by default using the reader and show withheld changes in a private audit. An optional broader line-edit pass is clearly separate from proofread. It is off by default and only appears in the reader and records. Never use the broader pass to change the proposed proofreading copy. Keep the existing Writer CLI unchanged. Register decision rules in [the development protocol](EXPERIMENTS.md) before validation. The sealed result may remain inconclusive.

For D9, include a read-only arithmetic and consistency check under `study/results`. It reads the public aggregates and the existing frozen thresholds. It cannot reproduce private generation or establish the accuracy of any individual judgment. Document complete-chapter counts and passage boundaries separately from the paired sample. Show the optional broader editor on the existing development chapters only. The frozen primary evaluation stays unchanged. A final synthetic check showed that opting into Node’s environment proxy behavior can route even loopback requests through a proxy. Document the explicit proxy bypass for local model commands. The scored runs had no such proxy settings.

## Open questions

Which interventions improve an already edited text? Which apparent errors are deliberate? Which safeguards remain useful without a Chinese reference? Does an observed gain survive blinded and contiguous chapter testing? Resolve these empirically. Human review availability and the limits of the local inference hardware bound conclusions. Amend this design before expanding any interface or scope.
