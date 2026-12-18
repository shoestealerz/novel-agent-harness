"""Settle the differences between two chapter readings in one literary draft."""
from pathlib import Path

import bootstrap
import edit
import workshop
from baseline import validated
from chapter_vote import chapters_for
from protocol import digest, load, private_dir, save
from restore import SCHEMA


PROMPT = (
    "Edit a passage of a Chinese novel in English. Read the chapter as a reader would, in order. "
    "Watch for what becomes clear later. Let it become clear then. "
    "Read the numbered working English straight through. Now return to the paragraphs with a second "
    "reading. At each difference ask what the Chinese reader knows, sees or hears that an English "
    "reader might miss. Both readings may be wrong. Test the particulars in the second reading "
    "against zh_focus. Recover every supported distinction the working line has lost, even in a small "
    "word. Check precisely what happened, its force and duration, relationships and degrees of belief. "
    "Keep the original's ambiguities, repetitions and physical images. "
    "Give the line back to its speaker. Say it as this person would to this listener, in this moment. "
    "Keep the best rhythm of the working text. If a choice comes down to a stiff accurate sentence "
    "or an easy one that leaves something out, write a third sentence. Move the weight where it belongs. "
    "Make the image or verb do the work, without a gloss or extra business. Leave a strong line alone. "
    "The numbered English covers only zh_focus. Keep adjacent action outside it, even with a partial "
    "boundary. Keep quotations, internal line breaks, paragraph divisions and each protected expression "
    "in place. Revise only paragraph numbers in second. Return one edit per ID with at most one "
    "correction per paragraph. Give its number, the full replacement paragraph and a verbatim "
    "cue from a single zh_focus paragraph that anchors the change. Use corrections=[] if none."
)


def process(cases, args, runner=None):
    if args.upstream != "folio" or args.batch != 1:
        raise ValueError("Expected a single passage with a complete working reading")
    drafts, cards = workshop.prepare(cases, args)
    alternatives = validated(cases, load(args.alternative), "temper")
    chapters = chapters_for(cases, load(args.chapters))
    bindings, active, views = [], [], []
    for case, card, draft, alt in zip(cases, cards, drafts, alternatives, strict=True):
        source = chapters[case["id"]]
        options = [[n, b] for n, (a, b) in enumerate(zip(draft["english"], alt["english"], strict=True), 1)
                   if a != b]
        bindings.append({"id": case["id"], "input": digest(case), "draft": digest(draft),
                         "alternative": digest(alt), "chapter": digest(source), "numbers": [n for n, _ in options]})
        if options:
            active.append(case)
            views.append({
                "id": card["id"], **source,
                **{k: card[k] for k in ("boundary", "en_before", "english", "en_after",
                                         "names_and_terms", "prior_terms", "preserve")},
                "second": options,
            })
    root = private_dir(args.out)
    save(root / "bindings.jsonl", bindings)
    answers = {c["id"]: {"id": c["id"], "corrections": []} for c in cards}
    if active:
        replies = workshop.ask(active, views, args, "settle", PROMPT, SCHEMA, "edits", runner)
        for view, reply in zip(views, replies, strict=True):
            if any(c["number"] not in dict(view["second"]) for c in reply["corrections"]):
                raise ValueError("Uncontested paragraph changed")
            answers[reply["id"]] = reply
    rows = workshop.apply(cases, drafts, cards, list(answers.values()), "duet")
    # Record where the final words came from without retaining any other prompt data here.
    choices = []
    for row, draft, alt in zip(rows, drafts, alternatives, strict=True):
        roles = ["same" if a == b else "working" if z == a else "second" if z == b else "new"
                 for a, b, z in zip(draft["english"], alt["english"], row["english"], strict=True)]
        choices.append(dict(id=row["id"], proposal=digest(row), roles=roles))
    save(root / "choices.jsonl", choices)
    return rows


def parser():
    cli = workshop.parser(__doc__)
    cli.set_defaults(batch=1, effort="xhigh")
    cli.add_argument("--alternative", type=Path, required=True)
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    edit.publish(args, process(load(args.cases), args))
