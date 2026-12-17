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
