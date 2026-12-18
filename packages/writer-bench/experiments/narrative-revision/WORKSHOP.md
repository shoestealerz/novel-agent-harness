# Contextual edit stages

[D6a](DESIGN.md) shares the validated chapter and case inputs, prompts and proposal checks used by the new editors. Each experimental script accepts the usual signed-in Codex settings and the following arguments. Use authorized inputs and keep all data and results in owner-only folders outside Git.

| Argument | Expected value |
| --- | --- |
| `--cases` | Sampled or full-chapter cases with verified clear or partial alignment |
| `--chapters` | Original chapter arrays from [paired extraction](PAIRED.md), optionally including the immediately preceding chapter |
| `--draft`, `--upstream` | A complete proposal file and its required method name |
| `--budget` | Character cap for [neighbor and term context](CONTEXT.md), default 3,000 |
| `--batch` | Maximum passages per request, default two |
| `--out` | Private, resumable directory for this method alone |

The reader validates the identity, layout, status and change counts of the prior version. The context builder checks that the supplied original passage and Chinese evidence actually occur at the stored positions. Standard editing cards contain the two versions, focus and selected context, plus a local identifier, term evidence and expression locks. Review comments, scores, absolute positions and earlier withheld replacements stay outside those cards.

Each named stage keeps a separate immutable plan and set of receipts. Match all anonymized IDs to their own batch. Correction numbers refer to the numbered working paragraphs, starting at one for each passage. A cue from a neighboring paragraph, an empty cue or punctuation alone cannot license a replacement. The [finishing checks](../literary-revision/FINISH.md) also hold changes to protected names and quotation boundaries. Structural errors stop publication. A supported cue locates evidence. Its meaning still needs judgment.

Test without model calls using `python3.11 -B -m unittest test_workshop`.
