"""Restore details that went missing in a fluent chapter-aware revision."""
from pathlib import Path

import bootstrap
import edit
import workshop
from baseline import validated
from chapter_vote import chapters_for
from protocol import digest, keyed, load, private_dir, save
from restore import SCHEMA


PROMPT = (
    "You are the bilingual editor signing off a literary translation. Read the Chinese chapter in order. "
    "The numbered English is the working text of zh_focus. For paragraphs that were rewritten, "
    "previous gives the wording before the rewrite. Both can be wrong. Test each difference against "
    "the Chinese, with special care for what a reader could reconstruct from the English alone. "
    "A later explanation can settle a meaning but must not be revealed early. If the new line is "
    "more faithful than the earlier one, protect that gain. "
    "Keep the movement of the working English. Put back every shade of meaning lost in revision. "
    "Look for an action that has become merely implied, a physical detail, an image inside a figure "
    "of speech, what is repeated and how often, an explicit relation, a limit, a degree of feeling. "
    "Cut any inference that the revision now states as fact. A detail may have moved within the sentence. "
    "Check before restoring it. An English idiom can carry the whole force of the Chinese. "
    "If something really was lost, find the lightest natural turn of phrase that brings it back. "
    "Hear the line with the repair in place. Preserve the speaker's idiom and the punch of the ending. "
    "Borrow the earlier words where they serve. Avoid a gloss, a dutiful list or a redundant speech tag. "
    "Keep every other word intact. Only edit numbers in previous. No neighboring action, even at a "
    "partial boundary. Respect paragraph divisions, quoted speech, internal breaks and each protected "
    "expression in its paragraph. Return one edit for the ID. For each repaired paragraph give its "
    "number, complete replacement, and a short exact cue copied from one zh_focus paragraph. Return "
    "corrections=[] when nothing was lost or added."
)


def process(cases, args, runner=None):
    if args.upstream != "folio" or args.batch != 1:
        raise ValueError("Reprise needs folio and a single passage per request")
    drafts, cards = workshop.prepare(cases, args)
    controls = validated(cases, load(args.control), "fourth")
    chapters = chapters_for(cases, load(args.chapters))
    active, views, bindings = [], [], []
    for case, card, draft, control in zip(cases, cards, drafts, controls, strict=True):
        previous = [[n, text] for n, text in enumerate(control["english"], 1)
                    if text != draft["english"][n - 1]]
        source = chapters[case["id"]]
        bindings.append({"id": case["id"], "input": draft["input"], "draft": digest(draft),
                         "control": digest(control), "source": digest(source),
                         "changed": [n for n, _ in previous]})
        if previous:
            active.append(case)
            views.append({
                "id": card["id"], **source,
                **{k: card[k] for k in ("boundary", "en_before", "english", "en_after",
                                         "names_and_terms", "preserve")},
                "previous": previous,
            })
    save(private_dir(args.out) / "bindings.jsonl", bindings)
    replies = {}
    if active:
        replies = keyed(workshop.ask(active, views, args, "restore", PROMPT, SCHEMA, "edits", runner))

    answers = []
    for card, binding in zip(cards, bindings, strict=True):
        answer = replies.get(card["id"], {"id": card["id"], "corrections": []})
        if any(c["number"] not in binding["changed"] for c in answer["corrections"]):
            raise ValueError("Correction outside the changed paragraphs")
        answers.append(answer)
    return workshop.apply(cases, drafts, cards, answers, "reprise")


def parser():
    cli = workshop.parser(__doc__)
    cli.set_defaults(batch=1, effort="xhigh")
    cli.add_argument("--control", type=Path, required=True)
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    edit.publish(args, process(load(args.cases), args))
