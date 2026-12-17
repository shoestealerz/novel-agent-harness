# Development protocol

Part of the [literary revision study](DESIGN.md). This log records hypotheses and choices in order. Only development evidence informs the initial comparison.

## Matched passages

Select two excerpts from each of ten development chapters. Use the strongest accessible editor, GPT-6.3 Astra, at high reasoning effort. Feed complete paragraphs and adjacent read-only context. Check matches before editing. Give the editor all supplied evidence, no information about competitors, output scores, prior reviewer comments or condition labels. Keep the current English as a control on the exact same paragraphs.

## Three editing briefs

- **Direct.** Ask for a polished, faithful literary line edit. Preserve intentional rhythm and make the strongest natural English rendering warranted by the source. This is the primary model control.
- **Voice.** Read a scene as a sequence of dramatic beats. Identify speaker, distance, mood and recurring images, then edit rhythm and diction to preserve that movement. Check the Chinese before returning the text.
- **Source.** Establish who does what, speaker intent, status, imagery, degree of certainty and time in Chinese first. Rebuild awkward passages from that interpretation and consult the English to preserve terms and voice. Check the finished passage against the Chinese.

The comparison concerns editorial instructions within a fixed model. All runs count malformed responses, withheld decisions, unchanged passages, elapsed inference and tokens. Avoid cross-contamination by separating input trials. An unchanged output can be the right decision.

## Review plan before generation

Compare direct against unchanged, then voice and source separately against direct. Use paired blind reversals of English-only preference with stable ties and unresolved votes in the denominator. Audit each method separately against the source and unaltered English. For an alleged material error identify the Chinese support and a passage-specific failure, then check whether a second independent review confirms it. Distinguish existing draft errors, issues introduced by editing and valid ambiguity. Investigate whether an aggregate hides damage on a specific passage. Use [the search rule](DESIGN.md#evaluation-and-stopping-rule) for further iterations. Model review is a proxy. A model can prefer a rewrite in its own style.

### Reproduction

From this directory, set the [CLI path](INFERENCE.md) when necessary and prepare the [private corpus](CORPUS.md). Point `books` at the imported directory and `study` at a fresh owner-only directory outside Git. The optional glossary reads only exact Chinese and English term pairs with earlier English references. Supply it with `--glossary PATH` during case preparation when reproducing the study. Check the charged calls with the signed-in account before scaling.

```sh
umask 077
python3.11 -B cases.py --chapters "$books/development.jsonl" \
  --glossary "$glossary" --out "$study/development"
for method in original direct voice source
do
  python3.11 -B edit.py --cases "$study/development/cases.jsonl" \
    --out "$study/development/$method" --method "$method"
done
```

The comparison uses four cases per request where possible, with each chapter in its own batch position. Interleave chapter halves in separate requests. Use `--workers` for independent requests. The output folders store private response receipts, timing, token counts and matched arrays including fallback decisions. Two paragraphs on each side are read-only evidence. `--chapter N --full` on the case command includes every paragraph of a specified chapter. Check the Chinese before accepting any edit.

## Paired reading

Keep the order and variant mapping out of the reviewer session. Each call receives up to five anonymous pairs. A separate session grades the reverse order. The [scorer](BLIND.md) awards a win only when both orders prefer the same version. The default English rubric includes diction, cadence, clarity, subtext, narrative distance and dialogue, without access to Chinese. The optional fidelity rubric asks which text preserves source meaning, independent of style.

```sh
d="$study/development"
python3.11 -B evaluate.py --cases "$d/cases.jsonl" \
  --left "$d/original/proposals.jsonl" --right "$d/direct/proposals.jsonl" \
  --rubric prose --out "$d/prose-original-direct"
```

Repeat with direct on the left and each new candidate on the right. Keep the output folders separate. The same corpus fingerprint must accompany both versions. A positive net favors the right version, with every case in the denominator. `summary.json` contains counts. `ballots.jsonl` and `decisions.json` contain private judgments and outcomes. Do not use scores, keys or rationales in the editorial prompt. Count status, instability and material source errors separately from preference.

## Next comparisons before seeing preference outcomes

The initial voice and source variants changed over 89% of development paragraphs and increased word count by roughly 16%. In one scene both restored the scale of a group's past actions where the draft had described only an attitude. We also saw repeated adverbs, a lost quotation mark and sometimes useful name-for-pronoun substitutions.

1. Test an economical edit. Preserve precise details and the writer's handling of silence, use the source to recover meaning, and remove explanatory padding. Do not set an arbitrary word budget.
2. Test independent synthesis using the voice and source outputs. The synthesizer gets the original and both drafts with no preferred ordering or grading information. Keep the original material available to avoid compounding drift. Compare the entire pipeline's token use with each single-pass method.
3. Record dialogue and continuity alerts on real text. Check whether each alert actually exposes damage. Keep these diagnostics separate from blinded prose and semantic judgment.

For each alternative compare prose against the direct control and assess material introduced errors independently. Carry the strongest options to direct head-to-head comparisons where needed. Count this as a single exploration round. Use consecutive follow-up tests to distinguish an exhausted idea from an overall plateau.

### Checking the judges

In the first English-only comparison, direct editing won both presentations in 13/20 passages, the supplied prose won two, and five decisions flipped. Voice against direct was 7–6 with seven unstable decisions. Source-first editing against direct was 5–11 with four unstable decisions. These preliminary results motivated two checks against reference information collected before this study.

Use the earlier [DITING preparation](../translation-improvement/calibration/README.md) and the [aligned source controls](../translation-improvement/grounding/README.md). Run `calibrate.py --diting DIR --out "$study/diting"` and `calibrate.py --grounding-key KEY.jsonl --out "$study/facts"`. In both private output directories run `evaluate.py` with contrast on the left and reference on the right. Use rubric prose for the rating pairs and fidelity for the Chinese facts. Run `fidelity.py` separately on the facts with the contrast as the proposal. Count how often at least one confirmed issue concerns the actual planted change. The generic count of new issues alone cannot establish detection.

Use the English preference result as a diagnostic of agreement on short, rating-separated sentences. Candidates and source groups repeat. Each controlled bilingual pair differs only in the nominated fact. Those pairs are easier than discovering subtle changes during a substantial rewrite. The calibration results do not replace natural bilingual inspection.

## First development comparison

Stable blind English wins and losses against direct were 7–6 for voice, 5–11 for source, 10–5 for synthesis and 13–3 for economy. Economy changed 87/105 paragraphs and produced 3,294 words. Synthesis changed 95/105 and produced 3,537 words. The supplied English contained 3,076. Both beat the original on the bilingual preference test in all 20 development cases. Synthesis beat economy for source fidelity by 15–3 despite losing the English comparison 2–12. Examples motivating further work included a lost causal link, a title replacing a pronoun, a gesture rendered as speech instead of thought, and a more specific injury than the source warranted. Reviewers may favor explicit detail. Preserve both assessments.

The initial review screens confirmed zero material regressions across the five methods. These tests can miss lost detail that already went missing in an earlier translation. The controlled comparison chose the correct fact in both orders for 36/36 artificial contrasts. Inspection of the audit cue against each annotated contrast found all 36 had been flagged, six as minor and one downgraded on recheck. Of 48 human-rating-separated fluency pairs, the new English reviewer consistently selected the higher-rated translation on 32, the lower on eight, and changed choice on eight. This sample has six reference groups.

### Further comparison plan

Use synthesis as the current balanced candidate. First restore meaning in a selective line edit. Separately test whether independent interpretation before drafting preserves the contrasts better than a second pass after editing. Compare each against the incumbent and direct editing. Preserve the original as an additional baseline. Apply the source safeguard registered in [the design](DESIGN.md). Novel information from reviewers is for diagnosis only. Do not include any exact examples, grader comments or evaluator output in production generation. Five anomalous CLI responses during the first round were rejected and retried with the same inputs. The recorded failures remain in cost totals.

## Restoring meaning without renaming a technique

The cited restoration stage changed 33 paragraphs in 16 of 20 economical edits. It won all 16 non-identical source comparisons against its input and lost the English ballot 5–7 with four identicals and four reversals. Against synthesis, the same stage won the prose ballot 10–3 with seven reversals. The source ballot was 7–8 with one tie and four reversals. Against direct it won 10–4 for prose and 10–6 for source. A focused screen confirmed 12 material repairs and no introduced material errors. Close reading still found a significant terminology risk. In the same chapter five mentions of a technical expression form a pattern the isolated editor missed. This is why the next intervention protects agreements between the current translation and an English working draft.

Five initially rejected CLI streams were recovered in separate retry directories. All five reported token counts, included in the usage totals. The reason codes describe a tool or unexpected event, without enough information to infer the exact cause. No rejected reply was scored.

### Second pass outcomes

Against direct editing the pre-interpretation method won 11–5 on English but lost the source comparison 3–14. It also returned one invalid passage. The method that protected named expressions during restoration won 13–2 on English and 12–5 on source meaning against direct. The unprotected restoration and protected version tied each other in both comparisons, each 7–7 with an identical pair and five reversals. The protected version kept the established cultivation reading and technique name. On the same translated inputs the independent terminology diagnostic raised four possible substitutions for restoration versus one for the protected variant. These include false positives. No specific name or case ID is embedded in the editor.

The provisional choice is the economical draft followed by anchored source restoration. Next test extra reasoning effort and a third English finishing pass. Register the subsequent qualification and any exception to the plateau rule before final generation. The two whole development chapters overlap the sample. They illustrate output coverage and have no weight in the passage scores.

### Finishing changed the frontier

The finishing pass won 17 of the stable comparisons with the protected edit, lost one, reversed once, and left one passage identical. Source comparison was 6–6 with three ties, four reversals and one identical. Against direct it was 15–2 on prose and 9–7 on fidelity. The absolute audit confirmed twelve material repairs across nine passages and no new material errors in the sample. It changed 88/105 paragraphs relative to the original, including edits carried over from previous stages.

Specific risks remain. A line edit supplied a motive the Chinese left open. Another made an implicit agent explicit. In a whole-chapter trial of the *preceding* protected edit, the possessive link in a recurring prophecy disappeared. An absolute screen identified that issue twice at different severity levels, with material confirmation once. No passage-level test can stand in for whole-chapter review. The secondary reviewer on protected vs direct saw a 12–2 prose advantage and a 9–6 source advantage. Its protected vs original source run returned mismatched ballot IDs and was excluded pending a conservative treatment of malformed ballots.

### Preserving images and relationships

The earlier edition of the English in these passages lost 15–1 to the finishing pass on prose and 20–0 on source fidelity. Four English ballots changed direction. GPT-6.2 Astra, a second reviewer in the same family, also preferred the finishing pass to anchoring on prose (14–2) and split on meaning (7–7). Against direct, its results were 16–2 and 7–5. On the earlier unusable source comparison of anchoring versus unchanged, all five cards in one batch were treated as abstentions on replay. The other 15 went to anchoring. No extra votes were requested.

The conservative final proofreader changed exactly one passage. Both ballots preferred the existing version on that passage. Nineteen identical pairs contribute zero to net preference. Separately, raising both initial stages from high to xhigh spent 110,996 output tokens instead of 38,996. The prose comparison was 7–7 and fidelity 9–5 in favor of xhigh. Both chapter bootstrap intervals span zero. Test whether the source difference survives finishing, with a matched xhigh direct control available. Final-pass-only and all-stage xhigh challenges are underway.

In seven source wins for direct over finish, issues included a distinctive bodily image lost to generalization, an event confused with its location and a causal connection left implicit. A repeated prophecy in a complete chapter still lacked the indication of an agent after finishing. A separate chapter has a missing closing quote retained from the first draft. A line-by-line glossary cannot detect these. This motivates the final contrastive and image-focused challenges below.

### Effort and order

The extra-effort finish on the existing protected drafts won the prose comparison 9–4 with seven reversals. Source preference was 7–4 with seven ties and two reversals. The secondary reviewer also leaned toward increased effort (10–6 prose and 7–6 on meaning). Absolute review confirmed 13 material repairs and no material introductions. The finishing stage itself spent 69,969 output tokens compared with 20,819. In contrast, raising the earlier stages too lost 7–8 in English to spending the extra effort on finishing alone. The higher-effort restoration made a geographic boast into a claim that every inhabitant was killed.

On the high-effort baseline, reconciling against another draft changed three of 20 passages, lost one literary vote and reversed twice. The meaning comparison was 1–1 with one reversal. In a full chapter this stage recovered the link to the agent in all three instances of a prophecy. The other challenger, restoring imagery and rhetoric after the final line edit, gained 17–1 on fidelity but lost 0–15 on prose. A narrower test moves that treatment before finishing. Keep all of these comparisons separate from fresh evaluation.

### Joint preferences and the qualification warning

The mixed-effort finisher won 15–0 against the direct xhigh edit on English. Only five of these 15 were also wins for meaning. Nine were losses and one was undecided. Overall source comparison was 7–11 with two reversals. This fails the source safeguard. Against direct at standard effort on six fresh chapters, the standard finish won prose 9–1 but lost on meaning 1–6. Against unchanged it won both comparisons 12–0. The high preference over the original therefore says little about how much meaning gets left on the table.

The separate direct reading helped restore an omitted actor throughout a whole chapter. Reconciliation after the higher-effort finish changed four of 20 development passages and split those source comparisons 2–2. It won none of the English comparisons and lost two. Start the next trials from the direct version itself. The held-back final evaluation remains unopened.

### Starting from the strongest source reading

A second literary edit changed 58 of 105 paragraphs relative to direct, winning 14–2 on English and 10–0 on meaning. In six passages both improved and in eight more the English improved without a stable source preference. A phrase-level editor changed 44 paragraphs, winning 12–3 on English and 12–1 on meaning against direct. Both methods use only the high-effort GPT-6.3 Astra direct draft, original translation, Chinese and context. Their common control is a live source-informed edit. Selective revision starts with line as the additional candidate.

The independent GPT-6.2 Astra review of qualification also preferred direct over the standard finish for meaning (5–2) and xhigh direct over the mixed-effort finish (10–1). The first reviewer found the latter comparison 8–2 for direct on meaning and 9–1 for finish on English. The two effects can move in opposite directions on the same passage. This evidence supports keeping the source safeguard in place.

### Qualification of the direct-based edits

Relative to direct, the line editor changed 58 of 105 development paragraphs and 33 of 51 qualification paragraphs. The span editor changed 44 and 23 respectively. Against each other on development, the prose vote was 6–6 with eight reversals and meaning favored line 5–2 with seven ties and six reversals. The separate selector accepted 50 of 58 changed paragraphs. Its English lost 0–5 to line, with 12 identical pairs and three reversals. Fidelity favored selection 3–0, with three ties, 12 identical pairs and two reversals. The two methods address different risks.

On qualification line won 6–1 against direct in English and 5–1 on meaning. Four source ballots were ties and two changed direction. Three passages won both measures. One English win lost on source meaning. The issue involved the precision of an action and a small connective word. Against the original line won 12–0 on both measures. The source screen found eight confirmed material repairs for line, nine for direct and no confirmed material introductions in either. The secondary reviewer also favored line on prose (6–2). Confidence in the effect size remains low with only six chapters.

The phrase editor won against direct 7–1 for fidelity but lost 5–7 for English. Comparing line to phrase editing on qualification, English favored line 9–0. The source vote split 1–1 with three ties and seven reversals. Restoring imagery before polishing lost English 3–11 against the standard finish and won 15–3 for meaning. It also added an unsupported claim about the extent of a massacre. These results reinforce the value of direct comparison with the Chinese and an absolute audit.

### Testing the extra span pass

The same targeted edit that failed to improve prose over direct on qualification has a different effect when applied after the bilingual line edit. In development it won 12–3 on English and 7–2 on meaning against line, with nine source ties and two source reversals. This triggered another comparison before confirmation. The inexpensive line-only version remains available. The direct and line combination won all 12 qualification passages against unchanged on both measures. Its independent source review versus direct by GPT-6.2 Astra gave five wins, one loss, one tie and five unstable judgments.

### Marginal gains and tradeoffs

The first span treatment after line won 12–4 on English and 12–0 on fidelity against direct on development. On qualification it still won 5–2 and 8–0. Against the line edit itself, however, the primary English review preferred the simpler version 4–2 with five reversals and one tie. The secondary model favored the span treatment 5–4 with three reversals. Meaning favored the extra pass 7–0 and 7–1 respectively. More literal diction can remove an echo or weaken a speaker's voice even when it restores the stronger degree expressed in the source. The whole development chapter used for review contained three occurrences of the disputed reference to the acting party. The line edit and the first span treatment both preserved that link.

Applying the same span editor once more changed 33 of 105 paragraphs on development, none a complete return to the corresponding line draft. It won 12–2 for prose and 9–2 for fidelity against its immediate input. The same prompts and controls remain in force. Check for weakening effects, lost meaning and reversions before declaring a plateau.

### Which changes survive a different chapter?

| Span passes after line | Development prose vs line | Development meaning vs line | Qualification prose vs line | Qualification meaning vs line |
| --- | ---: | ---: | ---: | ---: |
| One (refine) | 12–3 | 7–2 | 2–4 | 7–0 |
| Two (repeat) | 15–2 | 9–2 | 3–4 | 7–1 |
| Three (third) | 14–3 | 9–3 | 2–3 | 7–2 |

Counts are stable wins and losses for the extra editing, out of 20 and 12 respectively. All other cases remain in the denominator. Development contained 105 paragraphs. The four successive span passes changed 36, 33, 22 and 22 paragraphs relative to their immediate inputs. All were re-edits. The last two passes reverted one and two paragraphs to earlier readings. The direct and line stages had already touched 94 paragraphs between them. On development, increasing effort only on the first span pass gave an 8–7 prose split and a 9–3 meaning advantage. Starting refine from a stronger initial draft yielded 7–3 for prose with ten unstable judgments and a 6–9 loss on meaning.

A local comparison can be misleading. On the same qualification passages repeat beat refine 7–2 for prose, but lost to line 3–4 with five order disagreements. The chapter interval for the latter net result spans −58 to +42 points. The third treatment also fell behind line with seven unstable judgments. These passages have now informed multiple decisions. Only confirmation can test a locked primary.

A bilingual re-reading of all 12 qualification passages found a consequential distinction that even the separate source screen had missed. The initial editors had rendered a small shortfall as just enough. The first phrase edit restored the correct reading. Of its seven stable source wins over line, four also lost on prose. A later edit weakened the description of physical contact and introduced a spelling error in a different passage. The third edit fixed the spelling. These are qualitative observations from a Codex review, outside the formal audit counts. They motivate a narrower test of source corrections.

### Factual corrections and the fourth phrase edit

The narrow factual check left 20 of 20 development passages unchanged. It changed only one of the twelve reused qualification passages, repairing the very shortfall that motivated the test. The English vote was unstable on that passage. Meaning favored the correction. This is a useful example of a repair, with no evidence of a general gain. Running another blind review on identical copies of the line output against direct shifted the development English result from 14–2 to 15–3. Treat small changes in scores with caution.

The fourth phrase pass gave a different result. It won 14–3 on prose and 10–2 on meaning against line in development. Its qualification results against line were 5–1 on prose and 8–0 on meaning. A second reviewer favored it 4–2 and 8–1. Both reviewers had six unstable prose judgments in twelve passages. Against direct it won 6–1 and 8–0 on qualification. Its audit found seven confirmed material repairs, no confirmed material introductions and one unresolved case. The screen for line found eight repairs and none unresolved.

A separate re-reading confirmed the shortfall correction and several gains in intent, timing and ownership. Some physical detail was weaker, as were a few rhythms and references. There were 37 different paragraphs from line out of 51. The fourth treatment changed 17 relative to its immediate input. It had no complete paragraph reversions on this sample. The earlier spelling error no longer appeared. Keep this as the strongest challenger to line. The intervals for both reviewers' English advantage still include zero. The favorable fourth result follows several attempts on the same chapters.

### Stop after two inconsistent gains

Each entry below gives the later treatment's stable wins and losses **against the same fourth pass**. The two columns of each split use separate ballots. Both comparisons used GPT-6.3 Astra high and the existing direct and line drafts. The later treatments inherit all the same preceding edits.

| Treatment | Development prose | Development meaning | Qualification prose | Qualification meaning |
| --- | ---: | ---: | ---: | ---: |
| Fifth | 10–4 | 5–0 | 3–5 | 3–1 |
| Sixth | 6–7 | 5–1 | 7–1 | 2–1 |

The fifth lost on qualification prose. The sixth lost on development prose and lost 0–3 for meaning against the fifth on qualification, despite a 7–1 English win against the fourth there. In qualification the fifth changed 14 paragraphs and the sixth changed ten. Three and four respectively returned to earlier readings. In development those counts were 21 and 16 with two reversions in each. A separate bilingual review of the sixth found some small gains in imagery and timing, but also a less clear observer and a clipped denial. The strongest known threshold correction remained intact.

GPT-6.2 Astra also favored sixth over fourth on qualification (6–2 English and 4–1 meaning). The positive result on six reused chapters does not override the development requirement. The fifth and sixth both missed the prespecified cross-split criterion. The same-family reviewers, repeated comparisons and small chapter count make a precise optimal pass count unknowable here.
