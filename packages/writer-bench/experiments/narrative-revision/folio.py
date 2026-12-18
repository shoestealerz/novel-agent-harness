"""Edit a single passage in light of its complete Chinese chapter."""
import bootstrap
import edit
import workshop
from context_window import context
from protocol import load
from restore import SCHEMA

PROMPT = (
    "Read the Chinese chapter through. A later line may settle what a word means here. "
    "Let the reader find out in the author's own time. "
    "Edit only the numbered English. Keep the narrator's distance. Hear how this speaker would put "
    "it to this listener. Where a thought turns, let the English turn with it. Trust a pause or an "
    "echo to do its work. Change a line only where the writing gains in force or precision without "
    "changing what the Chinese lets us infer. Leave a strong line alone. "
    "Earlier English and prior terms are fallible hints. Even at a partial boundary, keep neighboring "
    "content out. Keep quotation marks, line breaks and each protected expression in its paragraph. "
    "Return one edit for the ID. For each changed paragraph give its local number, full replacement "
    "and a short cue copied exactly from one zh_focus paragraph at the change. Otherwise return corrections=[]."
)


def process(cases, args, runner=None):
    if not cases or type(args.batch) is not int or args.batch != 1:
        raise ValueError("Folio requires one passage per request")
    drafts, cards = workshop.prepare(cases, args)
    rows = load(args.chapters)
    chapters = {row["chapter"]: row for row in rows}
    if len(chapters) != len(rows):
        raise ValueError("Duplicate chapter")

    views = []
    for case, card in zip(cases, cards, strict=True):
        chapter = chapters[case["chapter"]]
        # Validate the full arrays read here against the case, without drawing
        # additional English context or terminology beyond the workshop budget.
        context(case, chapter, budget=0)
        zh = chapter["chinese"]
        if sum(map(len, zh)) > 40_000:
            raise ValueError("Complete Chinese chapter exceeds 40,000 characters")
        first, last = case["zh_focus"]
        views.append({
            "id": card["id"], "zh_before": zh[:first - 1], "zh_focus": card["zh_focus"], "zh_after": zh[last:],
            **{k: card[k] for k in ("boundary", "en_before", "english", "en_after", "earlier_english",
                                    "prior_terms", "names_and_terms", "preserve")},
        })
    answers = workshop.ask(cases, views, args, "chapter", PROMPT, SCHEMA, "edits", runner)
    return workshop.apply(cases, drafts, views, answers, "folio")


def parser():
    cli = workshop.parser(__doc__)
    cli.set_defaults(batch=1, effort="xhigh")
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    edit.publish(args, process(load(args.cases), args))
