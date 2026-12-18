# Five independent literary excerpts

[D9b](DESIGN.md#d9b-incomplete-original-grading) · [Registered test](PROTOCOL.md#external-controls) · [Numeric records](results/discourse.json)

**The extra passes did not improve the two fiction scores.** Both editors met exactly the same ten of 27 requirements. The independent initial translation met eleven. In the essays the additional editing recovered one requirement lost by the six-stage control.

This is an adaptation of [DiscoX by Zhao and colleagues](https://huggingface.co/datasets/ByteDance-Seed/DiscoX). The [release and paper](EVIDENCE.md#can-an-edit-meet-an-experts-requirements-for-a-literary-passage) supply expert-defined translation challenges. A model graded these versions against those criteria. These are neither new human ratings nor official benchmark scores.

## What the reader found

| Genre and public prompt ID | Criteria | Initial met | Six stages met | Proofread met | Six stages → proofread |
| --- | ---: | ---: | ---: | ---: | --- |
| Fiction 26 | 9 | 7 | 6 | 6 | Unchanged |
| Fiction 79 | 18 | 4 | 4 | 4 | Unchanged |
| Essay 1 | 5 | 3 | 2 | 3 | One repair |
| Essay 51 | 14 | 3 | 2 | 2 | Unchanged |
| Essay 86 | 7 | Unavailable | 2 | 2 | Unchanged |

All 53 editor-to-editor requirements received supported decisions. Six stages met six of 26 essay requirements and proofread met seven. The additional passes retained every previously met requirement across the five documents. All other requirements were missed. No editor-to-editor transition involved an uncertain decision.

- In fiction 26 the first edit sequence made an embroidered image more graphic. Both edited readings lost the point. A culturally specific material also became generic. More vivid English can go too far.
- Fiction 79 required particular titles and transliterations. A plausible alternative title can still miss a prescribed form. This is a reason to supply edition-specific terminology when available. The test gave neither editor a copy of the criteria.
- In essay 1 the six-stage editor chose a verb that implied climbing where the narrator used a wheelchair. The final version returned to wording that preserved the accessibility constraint. In essay 51 both edited versions departed from prescribed wording for an emotional state despite conveying the general sense.

The unedited essay comparison covers **19 criteria on two documents**. The initial translation met six, the six-stage editor met four and proofread met five. The losses were two and one respectively. For essay 86 the initial-draft reviewer returned seven entries but one unknown key and one missing expected key. The [checker](CRITERIA.md) rejected that grade. We left all seven unavailable, preserved the response and verified the four complete initial documents separately. We never inferred a key from position or reran a grade. The incomplete initial run cannot support a five-document baseline total.

## How it ran

GPT-6.2 Astra high generated one translation per complete source before the editors had access to the numbered requirements. The [window generator](DISCOURSE.md) produced 27 aligned windows covering 79 lines. After editing, GPT-6.3 Astra high read each complete document and one anonymous rendering at a time. It saw the published criteria only for grading. An offline replay checked the first drafts, both editing chains, every grading request, intact decisions and all paired counts.

There were 191 attempts including five first translations, 171 shared editing calls and 15 grading calls. Editing used 1,011,187 recorded tokens through six stages and 2,342,485 cumulatively through proofread. A greater editing cost did little for the published requirements. Many within-document checks depend on the same style and terminology decisions. These excerpts are a small but important limit on the case for generalizing from *Mirror Legacy*.
