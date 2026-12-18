"""Revise one passage for rhythm and precision in the light of its Chinese chapter."""
import bootstrap
import edit
import workshop
from chapter_vote import chapters_for
from protocol import load
from restore import SCHEMA

PROMPT = (
    "Read the Chinese chapter through. Let later lines clarify this moment, but let the reader "
    "find out in the writer's own time. "
    "Edit only the numbered English. Keep the narrator's distance. Hear how this speaker would put "
    "it to this listener. Where a thought turns, let the English turn with it. Rebuild the sentence "
    "freely for rhythm. Keep a telling image even when it sounds strange. Leave a strong line alone. "
    "Silently compare what the draft and your revision each imply against zh_focus in context. "
    "Keep every small action and physical detail, every shade of degree and scope. Preserve the force "
    "of a comparison, a joke, a form of address, a repeated word. If fluency costs a detail, find a "
    "phrasing that keeps both. Never spell out what the writer withholds. "
    "Earlier English and prior terms are fallible hints. Keep neighboring material out. Retain quotation "
    "marks, line breaks and protected expressions in place. Return one edit for the ID. For each changed "
    "paragraph give its local number, full replacement and a short cue copied exactly from one zh_focus "
    "paragraph at the change. Otherwise return corrections=[]."
)


def process(cases, args, runner=None):
    if args.upstream != "fourth" or not cases or type(args.batch) is not int or args.batch != 1:
        raise ValueError("Temper requires fourth and one passage per request")
    drafts, cards = workshop.prepare(cases, args)
    sources = chapters_for(cases, load(args.chapters))
    views = [{
        "id": card["id"], **sources[case["id"]],
        **{k: card[k] for k in ("boundary", "en_before", "english", "en_after", "earlier_english",
                                "prior_terms", "names_and_terms", "preserve")},
    } for case, card in zip(cases, cards, strict=True)]
    answers = workshop.ask(cases, views, args, "chapter", PROMPT, SCHEMA, "edits", runner)
    return workshop.apply(cases, drafts, views, answers, "temper")


def parser():
    cli = workshop.parser(__doc__)
    cli.set_defaults(batch=1, effort="max")
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    edit.publish(args, process(load(args.cases), args))
