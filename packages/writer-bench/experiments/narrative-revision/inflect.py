"""Protect the delivery of the working English while checking another reading of disputed details."""
from pathlib import Path

import bootstrap
import edit
import workshop
from baseline import validated
from chapter_vote import chapters_for
from protocol import INTEGER, STRING, array_schema, digest, load, object_schema, private_dir, save


PROMPT = (
    "Read the Chinese chapter, then listen to the numbered English as part of a novel. Keep the "
    "working text's pace and exact tone in your ear. Hear where this character hesitates or can afford "
    "to be curt, where a sound or a glance carries the scene, where the narrator leaves a thought hanging. "
    "A second translator read some lines differently. Only those paragraphs appear in other. "
    "Where the English versions differ, distinguish what the Chinese requires from the freedom of the translator. "
    "If a speaker's implication or a detail survives in idiomatic English, leave it be. The other reading "
    "can also be wrong. A detail explained later can settle a term without belonging in this line. "
    "Only intervene for something concrete the working text loses, adds, or gets wrong. That can be a very "
    "small thing. Preserve the image and how it is made, the identity and relationship of the people "
    "present, uncertainty, emphasis and register. State the difference briefly in fact. Return the detail "
    "to the sentence unobtrusively. Make it part of the gesture, a choice of verb, a word in a reply. "
    "Keep the weight on the word that earns it. Preserve the rest of the line, and read it back with its "
    "neighbors. Never insert a gloss. Return an edit for the ID with at most one correction per paragraph "
    "number in other. Each correction needs its number, fact, a short verbatim Chinese cue from a single "
    "zh_focus paragraph, and the full replacement paragraph. Protect quoted speech, paragraph boundaries, "
    "internal breaks, and listed expressions in their paragraphs. Keep neighboring action out of the focus. "
    "Return corrections=[] wherever the differences amount to a choice of words."
)
SCHEMA = object_schema(edits=array_schema(object_schema(
    id=STRING, corrections=array_schema(object_schema(number=INTEGER, fact=STRING, cue=STRING, replacement=STRING)),
)))


def process(cases, args, runner=None):
    if args.upstream != "witness" or args.batch != 1:
        raise ValueError("Expected a witness proposal and an isolated passage")
    drafts, cards = workshop.prepare(cases, args)
    alternatives = validated(cases, load(args.alternative), "reprise")
    sources = chapters_for(cases, load(args.chapters))
    records, active, views = [], [], []
    for case, card, draft, alt in zip(cases, cards, drafts, alternatives, strict=True):
        other = [[n, text] for n, text in enumerate(alt["english"], 1) if draft["english"][n - 1] != text]
        source = sources[case["id"]]
        records.append(dict(id=case["id"], input=digest(case), draft=digest(draft), alternative=digest(alt),
                            source=digest(source), disputed=[n for n, _ in other]))
        if other:
            active.append(case)
            views.append({"id": card["id"], **source, **{k: card[k] for k in (
                "boundary", "en_before", "english", "en_after", "names_and_terms", "preserve")}, "other": other})
    root = private_dir(args.out)
    save(root / "bindings.jsonl", records)
    replies = workshop.ask(active, views, args, "read", PROMPT, SCHEMA, "edits", runner) if active else []
    answers = {card["id"]: dict(id=card["id"], corrections=[]) for card in cards}
    findings = []
    for view, reply in zip(views, replies, strict=True):
        contested = dict(view["other"])
        for correction in reply["corrections"]:
            n = correction["number"]
            if n not in contested:
                raise ValueError("Proposed change to an agreed line")
            supported = any(c.isalnum() for c in correction["fact"])
            answers[view["id"]]["corrections"].append(dict(
                number=n, replacement=correction["replacement"], cue=correction["cue"] if supported else ""))
            findings.append({"id": view["id"], **correction, "supported_reason": supported})
    rows = workshop.apply(cases, drafts, cards, list(answers.values()), "inflect")
    save(root / "facts.json", [dict(findings=findings)])
    return rows


def parser():
    cli = workshop.parser(__doc__)
    cli.set_defaults(batch=1, effort="xhigh")
    cli.add_argument("--alternative", type=Path, required=True)
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    edit.publish(args, process(load(args.cases), args))
