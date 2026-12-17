# Choosing a harness for translated fiction

[D3 of the study design](DESIGN.md) · 17 December 2026

**Start with an editor that can leave a passage alone.** Give it a small set of editable English paragraphs, read-only evidence and a way to propose a local change. Check the assembled text. Compare the result with both the untouched translation and a careful one-pass edit by the same model. A polished chapter may have one poor sentence surrounded by several hundred good ones. Rewriting all of them makes every sentence a chance to introduce an error.

For example, consider this invented pair.

> Draft — “Senior Sister, I can spare only two pills,” he said. “Two. No more.”
>
> Rewrite — “Sister, I’ll give you both pills,” he promised.

Both lines refer to two pills. The rewrite weakens a title, turns capacity into a promise, implies a total inventory and loses the repetition. A term check might catch the title. A reader needs the surrounding exchange to decide what the repetition does. A bilingual reviewer needs the source to decide which reading is faithful.

The sources below establish how particular systems work. Their implementations and translators’ accounts suggest experiments. No external system was benchmarked on the private books for this review.

## What working translators separate

| Practice | Consequence for this study |
| --- | --- |
| Chinese webnovel translator [etvolare](https://www.wuxiaworld.com/page/from-the-wild-west-to-here-to-stay-a-qa-with-etvolare) describes drafting, checking the translation and then revising for flow. Japanese literary translator [Philip Gabriel](https://nbmagazineupdate.squarespace.com/editorialarchive/philipgabriel) describes comparing the draft against the source line by line, then rereading the work in English. | Separate the two judgments. First read the English blind for voice, clarity and rhythm. Independently inspect aligned source evidence for concrete changes of meaning. On English-only material, label this second check as preservation of the supplied draft and leave source accuracy unscored. |
| [Ryogawa](https://www.wuxiaworld.com/page/every-word-by-hand-a-qa-with-ryogawa) describes terms whose significance emerges much later in a serial and changing conventions between genres. [Wuxiaworld’s address guide](https://www.wuxiaworld.com/page/wuxia-xianxia-terms-of-address) illustrates polite, familial and sect uses of kinship language. | Distinguish a character’s identity from how another character addresses them. Track speaker, addressee, relationship and story time where known. Although a human translator may read ahead, this study limits evidence to what is known at the current point in the story. Preserve an unresolved reference when evidence runs out. |
| Korean translator [Clare Richards](https://hallyuism.com/2024/11/27/k-interview-clare-richards-author-and-translator/) describes retaining certain honorifics when they convey relationships. | Let a book’s editorial policy determine whether a title stays romanized, becomes an English title or appears through register. Test shifts between formal and intimate speech. The Chinese corpus cannot validate a Japanese or Korean policy. |

## What to borrow from coding agents

The Codex links below pin [OpenAI Codex CLI 0.178.0](https://github.com/openai/codex/releases/tag/rust-v0.178.0), commit `1009efd`. [OpenAI’s account of the agent loop](https://openai.com/index/unrolling-the-codex-agent-loop/) explains why an observation from a tool can change the next inference. For a book editor, that observation might be a dropped character name.

| Mechanism in the source | Adaptation worth testing |
| --- | --- |
| [Prompt construction](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/core/src/session/turn.rs#L2192-L2227) separates inputs, tools, instructions and an optional output schema. The [turn loop](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/core/src/session/turn.rs#L698-L798) handles a sampling result, pending input and possible continuation. | Make the editable IDs and permissible output explicit. Supply prose as quoted data. Keep a single model call as the ordinary path. Allow one extra request only when a validator can describe the problem precisely. |
| [Tool orchestration](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/core/src/tools/orchestrator.rs#L112-L157) resolves the approval requirement and execution environment outside the model. | Authorize changes to focus paragraphs in the host. Give the model no file, shell or network tools. A character’s command inside a chapter is dialogue. |
| The [compaction path](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/core/src/compact.rs#L93-L124) reconstructs a prefix and context around compacted history. A [retention budget](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/core/src/compact.rs#L758-L817) governs recent user messages. | Rebuild each window from its versioned input. Keep editorial rules and locked names outside any free-form summary. Compare the same window run alone and after other chapters to catch accidental state carryover. |
| The [diff tracker](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/core/src/turn_diff_tracker.rs#L114-L146) invalidates its cached diff when the applied delta is inexact. The [patch matcher](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/apply-patch/src/seek_sequence.rs#L35-L110) can relax whitespace and punctuation matching. | Show the net change against the frozen English. For repeated dialogue or typographic variants, require an exact passage identity and source hash. A fuzzy match could attach a correction to the wrong speaker. |
| A [review task](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/core/src/tasks/review.rs#L98-L139) starts a one-shot thread with its own rubric, restricted tools and no initial history. It may use the same model. | Show the reviewer anonymized rendered passages without the editor’s reasoning. A fresh context removes one source of anchoring. Disclose when the editor and reviewer share a model. They can share the same blind spots. |

Two useful comparisons are [Aider’s limited reflection loop](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/base_coder.py#L932-L944), which can [feed lint or test errors back after confirmation](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/base_coder.py#L1599-L1623), and [LangGraph’s separation of thread checkpoints from persistent stores](https://docs.langchain.com/oss/python/langgraph/persistence). A local paragraph check can provide actionable feedback. Keep interrupted generations in the run log and add only reviewed terminology decisions to the next chapter’s glossary.

## What existing translation tools make testable

### Editing a draft

**SpiraMirabilis/translate** is the closest match to a selective English editor among the projects inspected. Its [grammar endpoint](https://github.com/SpiraMirabilis/translate/blob/4d278f4c1717d29d0edfb7013ce400d756c67fa9/web/api/grammar.py#L164-L219) maps LanguageTool offsets back to text blocks and suppresses spelling alerts for known book terms. Its [polish parser](https://github.com/SpiraMirabilis/translate/blob/4d278f4c1717d29d0edfb7013ce400d756c67fa9/web/api/grammar.py#L295-L343) checks that suggested source spans exist, counts their occurrences and attempts to recover complete suggestions from truncated JSON. An [upstream test](https://github.com/SpiraMirabilis/translate/blob/4d278f4c1717d29d0edfb7013ce400d756c67fa9/tests/test_grammar_api.py#L212-L231) uses a fake provider to exercise filtering. This tests the parser, leaving the quality of model suggestions open. A stricter benchmark variant could require exactly one match within the addressed paragraph and reject an incomplete response. Repeated proverbs provide a useful stress case.

**GlossForge** is especially relevant to xianxia. Its [source-side glossary lookup](https://github.com/marbledmythos/glossforge/blob/24028648a0aafa08c17e54fba026904b395492b8/glossforge/translate/retrieve.py#L14-L44) selects canonical terms and aliases by substring and accepts both confirmed entries and entries awaiting review. Its [English-only polish pass](https://github.com/marbledmythos/glossforge/blob/24028648a0aafa08c17e54fba026904b395492b8/glossforge/translate/polish.py#L58-L115) includes locked terms, versions the result, retries on gross length or validation failures and falls back to the draft on error. The [prompt](https://github.com/marbledmythos/glossforge/blob/24028648a0aafa08c17e54fba026904b395492b8/glossforge/translate/polish.py#L19-L43) favors extensive rewriting and includes story-specific examples. Use fresh prompts without book-specific examples here. Test explicit permission to keep good prose, check protected terms against the returned text and distinguish a voluntary no-op from a failed call. A length threshold cannot detect one missing condition in a long scene.

**Andrew Ng’s translation-agent** [generates, critiques and revises](https://github.com/andrewyng/translation-agent/blob/e0fc605acbb5d78cb7a58a98bc8bd8f0056df49c/src/translation_agent/utils.py#L249-L260). In the [multi-chunk first pass](https://github.com/andrewyng/translation-agent/blob/e0fc605acbb5d78cb7a58a98bc8bd8f0056df49c/src/translation_agent/utils.py#L305-L344), each call sees the surrounding source chunks with the selected portion marked. With an existing translation, the useful challenger is a critique followed by a local edit. [Anthropic’s evaluator–optimizer discussion](https://www.anthropic.com/research/building-effective-agents) suggests this workflow when evaluation criteria are clear. Compare this with a direct editor under the same total token budget. Include the cost of rereading context on every request.

### Looking up evidence

**Wenyi** resolves exact source forms before normalized names and aliases, and returns competing candidates on ambiguity. Its [term resolver](https://github.com/BigDawnGhost/wenyi/blob/f6a22b59fa557c041eab90df21a4657086da006e/packages/core/wenyi_core/review/evidence.py#L125-L168) and [collision tests](https://github.com/BigDawnGhost/wenyi/blob/f6a22b59fa557c041eab90df21a4657086da006e/packages/core/tests/test_review_evidence.py#L81-L115) give concrete cases for two names that collapse after normalization. Its [occurrence lookup](https://github.com/BigDawnGhost/wenyi/blob/f6a22b59fa557c041eab90df21a4657086da006e/packages/core/wenyi_core/review/evidence.py#L204-L242) supports selected examples with limited neighbors. Its [review checkpoint](https://github.com/BigDawnGhost/wenyi/blob/f6a22b59fa557c041eab90df21a4657086da006e/packages/core/wenyi_core/pipeline/review/review_checkpoint.py#L53-L84) restores prior edits, failures and review progress. For a serial, **filter out future text first**, then count occurrences, select examples and resolve aliases. Otherwise even an omitted future passage can influence what gets selected today.

**OpenTranslator** implements distinct checks for [Chinese idioms, pronouns and cultivation terms](https://github.com/BrutalBotX/OpenTranslator/blob/110324ac76fad1744203df88020e9d39762250b4/backend/detectors/zh.py#L6-L70), [Japanese honorifics and explicit pronouns](https://github.com/BrutalBotX/OpenTranslator/blob/110324ac76fad1744203df88020e9d39762250b4/backend/detectors/ja.py#L5-L42), and [Korean forms of address](https://github.com/BrutalBotX/OpenTranslator/blob/110324ac76fad1744203df88020e9d39762250b4/backend/detectors/ko.py#L5-L24). These rules identify possible questions. A pattern match alone cannot resolve an omitted subject or identify a change of allegiance. Its [batch context](https://github.com/BrutalBotX/OpenTranslator/blob/110324ac76fad1744203df88020e9d39762250b4/backend/pipeline/chapter_translator.py#L487-L510) includes past translations and upcoming source segments. Use only evidence allowed by the current window. Its [response parser](https://github.com/BrutalBotX/OpenTranslator/blob/110324ac76fad1744203df88020e9d39762250b4/backend/pipeline/chapter_translator.py#L469-L485) can fall back to paragraph order when labels disappear. Omitting a segment in the middle can shift every subsequent assignment. Include a test for that case.

### Decisions to leave with the editor

[OmegaT](https://omegat.sourceforge.io/manual-standard/en/chapter.appendices.html) allows segment identity and neighboring text to distinguish alternate translations. [DeepL Write](https://support.deepl.com/hc/en-us/articles/9710730337820-Customize-your-text-with-DeepL-Write) offers phrase alternatives and a list of terms to protect. [memoQ](https://docs.memoq.com/12-6/en/Concepts/concepts-quality-assurance-qa-warnings.html) separates mechanical warnings from human evaluation and specifically asks whether repeated words were intentional. These are documented features. Their value for fiction depends on the cost of reviewing false alarms.

Reserve exact-match requirements for terms the editor has explicitly marked as fixed. Treat a change to a rank, number, negation, repeated word or form of address as a reason to inspect the passage. A source-backed correction may legitimately change the draft. Record where that evidence comes from. An English-only edit cannot justify inventing a Chinese original.

## What this repository has already tried

| Prior experiment | Result and implication |
| --- | --- |
| [Declared context](../context-compiler/RESULTS.md) | On seven synthetic tasks with three trials, scoped context had zero safety failures against 14 for maximum context. Start with explicit evidence. These tasks supplied the relevant references. Discovery remains a separate problem. |
| [Sealed retrieval](../retrieval-v2-sealed/RESULTS.md) and [writer memory](../writer-memory/RESULTS.md) | Hybrid retrieval gained 0.0375 recall against a required 0.08. An eleven-section summary lowered the mean by 0.0481 across the memory experiment. Try one relevant prior occurrence before adding semantic search or repeated chapter summaries. |
| [Proposal critics](../proposal-critics/RESULTS.md) | The critic achieved 0.75 recall on planted defects and flagged both valid controls in all three trials. A reviewer that always finds a problem creates work even on good chapters. Measure false positives on clean prose and permit abstention. |
| [Alpha 3 controlled run](../book-scale-alpha3/CONTROLLED_RESULTS.md) | Writer scored 0.9972 yet missed a planted reversal after citing the right evidence. Track decisive meaning errors individually. A citation or high mean cannot establish fidelity. |

These experiments measured different reliability tasks. Their numeric scores do not rank translation systems.

## Implementation checks for Writer Harness Bench

The following probes used synthetic strings in memory under Node 25.6.1 with TypeScript stripping. They exercised individual functions at `bafb0f1c7` outside the full Writer workflow.

| Probe | Observed behavior | Study safeguard |
| --- | --- | --- |
| Restrict [task-aware context](../../../writer/src/context.ts) to the first of two catalog passages and supply a glossary item outside the catalog. | The external glossary item remains visible. | Bound all hints by story time before compilation. Add a future-only alias and verify that the editor’s input stays byte-identical. |
| Call [`sealEditProposal`](../../../writer/src/proposal.ts) directly with one valid target, one unknown target and a receipt saying “five” while the replacement says “four”. | The sealer drops the unknown target and the remaining proposal passes. Empty edits fail. [`parseWriterResult`](../../../writer/src/contract.ts) separately rejects out-of-scope targets before sealing. | Validate all raw targets first. Check actual replacements for protected facts. Keep a deliberate no-op separate from an invalid proposal. |
| Change the prompt while retaining the same task ID, suite version and target configuration in [`validateResume`](../../src/runner.ts). | Exact mode accepts the input. Scoring-only mode rejects the model-visible change. | Verify a digest of the actual prompt, passages, parameters, model revision and adapter before reuse. Checkpoint completed work privately in small batches. |
| Give [`compareRun`](../../src/stats.ts) one scored baseline and one null candidate score. | The default comparison reports zero paired tasks and passes. | Audit planned versus completed trials before comparison. Require nonempty matched pairs. Report missing and failed cells even if a fallback provided readable text. |

Inspect the serialized request too. [`publicTask`](../../src/runner.ts) forwards IDs, tags and nested context metadata. A tag such as `missing-negation` would give the editor the answer. The existing [human review helper](../../src/human-review.ts) can expose proposed changes alongside answers and clusters by task ID. For this study, show both versions as complete passages in identical formatting, conceal the edit strategy and group windows and repeated trials by chapter for uncertainty estimates.

## Small cases that can falsify a promising change

These are original test ideas. Pair each altered example with a clean counterpart. Keep expected outcomes outside the editor request.

| Case | What to check |
| --- | --- |
| “The elder said the ward would **not** break” becomes “The elder did **not** say the ward would break”. | Both contain “not”. The first attributes a prediction to the elder. The second denies that the elder made a particular claim. |
| The same reply, “As you command,” occurs twice. Only the second occurrence needs a punctuation change. | A replacement must address only the second passage. A global find-and-replace fails. |
| A character addresses an unrelated disciple as “Senior Brother”. | An editor should preserve the sect relationship and avoid adding a family tie or an older age. |
| A Japanese scene uses an omitted subject. Two speakers are plausible from the supplied context. | Flag a rewrite that invents a named actor. A later chapter disambiguating it must have no influence. |
| An approved Korean style sheet preserves “-nim” in public address, while the same two characters switch to personal names in private. | A global name substitution can erase the shift. Check who addresses whom in each scene. |

## Suggested order of experiments

These are candidates for D7. The study’s frozen protocol determines which comparisons count.

1. **Establish the cost of intervention.** Compare untouched English with a competent direct editor given permission to return it unchanged. Include natural prose, clean controls and private copies with known defects. Record repairs, new errors, review burden and blinded reader preference separately.
2. **Vary how much text the model returns.** Keep the editorial brief and evidence fixed. Compare returning an entire passage with returning only changed paragraph IDs and their replacements. Restore untouched paragraphs from the input. Reject duplicate or unknown IDs, empty replacements, unfinished output and changes to noneditable context. Test repeated identical lines and a missing middle paragraph.
3. **Vary the evidence.** Add only confirmed in-scope terms, then a cited earlier use for genuinely ambiguous terms. On aligned Chinese material, compare editing with and without the source in a separate experiment. Look for repaired omissions, changed modality and unjustified speaker assignments. Include a whole chapter to check seams between windows.
4. **Try bounded feedback only where needed.** Compare a single local repair against fallback for the same rejected first attempts. Score both the affected subset and the full set of planned tasks. Preserve the raw failure count, all calls, token totals and latency. Review final edits in shuffled order and test whether swapping sides changes verdicts.

A more conservative editor can look better simply by editing less. Compare repair rates at similar levels of damage to clean controls, then inspect representative disagreements. If the only gain is fewer malformed responses, report a reliability improvement. Claims about enjoyable prose still need blinded readers.
