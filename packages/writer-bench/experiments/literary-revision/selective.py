"""Choose complete paragraphs from two readings, with the working draft as fallback."""
import argparse
from pathlib import Path

import detail
import finish
from edit import batches, publish
from inference import COUNTS
from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, digest, load, match, object_schema, options, save, trials


PROMPT = (
    "You are a bilingual literary editor choosing the final wording of a Chinese cultivation novel. "
    + DATA_RULE +
    "Read zh_focus closely in context before judging the English. The numbered english paragraphs are "
    "the working text. alternatives contains a second wording for each paragraph that differs. "
    "earlier_english is reference only. All English versions can err. The languages' paragraph boundaries "
    "can differ. Do not import neighboring content. Decide separately for every number in alternatives. "
    "Each paragraph must stand exactly as written in one version. Never blend or rewrite them. "
    "Ask what a reader would picture and believe in each. Keep track of who did what to whom, who "
    "spoke or thought it, what is known or suspected, and where a condition, negative, degree or comparison "
    "applies. Keep the object of comparison, the force of a modifier, physical images, parallel contrasts, "
    "causal and temporal links, titles, scale and technical distinctions. Preserve purposeful ambiguity. "
    "Hear how the narrator or speaker sounds, where the beat turns and which words earn their emphasis. "
    "Choose take only for a real gain in voice, rhythm, clarity or precision with equally strong or better "
    "support in Chinese and no loss elsewhere. A smoother sentence that drops a detail fails this test. "
    "Keep listed expressions in their working paragraphs and preserve quotation marks and verse breaks. "
    "Read your combined choices across the joins for pronouns, repetition, timing and consistent register. "
    "Choose keep when the working paragraph serves as well or better, uncertain when support is unclear. "
    "For take, copy a short exact cue from a single zh_focus paragraph at the point of the change, including "
    "internal punctuation. Otherwise return an empty cue. Return one edit per ID and one decision for each "
    "listed alternative number, using the local number shown. No explanations or replacement text.\n"
)
CHOICES = ("keep", "take", "uncertain")
SCHEMA = object_schema(edits=array_schema(object_schema(
    id=STRING, decisions=array_schema(object_schema(
        number=INTEGER, choice=dict(STRING, enum=list(CHOICES)), cue=STRING,
    )),
)))


def prepare(case, working, candidate, method):
    if method not in ("line", "splice", "finish"):
        raise ValueError("Expected a line, splice or finish proposal set")
    # Validate both real upstream methods, including identical pairs. Only the
    # alternative text enters the working card, never upstream decision metadata.
    card = detail._prepare(case, working, "direct")
    detail._prepare(case, candidate, method)
    card["id"] = digest(["selective", case["id"]])[:20]
    card["alternatives"] = [
        (n, text) for (n, old), text in zip(card["english"], candidate["english"], strict=True) if old != text
    ]
    return card


def select(case, working, card, decisions):
    alternatives = dict(card["alternatives"])
    choices = {}
    for decision in decisions:
        n = decision["number"]
        if (type(n) is not int or n not in alternatives or n in choices
                or decision["choice"] not in CHOICES or not isinstance(decision["cue"], str)):
            raise ValueError("Invalid or duplicate paragraph decision")
        choices[n] = decision
    if choices.keys() != alternatives.keys():
        raise ValueError("Incomplete paragraph decisions")

    # The model can name a paragraph but cannot supply text for it.
    corrections = [dict(number=n, cue=choices[n]["cue"], replacement=text)
                   for n, text in alternatives.items() if choices[n]["choice"] == "take"]
    result = finish.finish(case, working, card, {"corrections": corrections})
    if result["status"] == "invalid":
        raise ValueError("Invalid assembled layout")
    log = []
    for n, text in alternatives.items():
        number = case["start"] + n - 1
        choice = choices[n]["choice"]
        selected = "alternative" if result["english"][n - 1] == text else "working"
        log.append(dict(paragraph=number, choice=choice, selected=selected))
        if choice == "uncertain":
            result["withheld"].append(dict(paragraph=number, reason="uncertain", cue=choices[n]["cue"],
                                           suggestion=text))
    result["withheld"].sort(key=lambda item: item["paragraph"])
    return {**result, "method": "selective", "decisions": log}


def process(cases, args, runner=None):
    if not cases or args.batch < 1 or args.workers < 1 or getattr(args, "retry_failed", 0) < 0:
        raise ValueError("Expected nonempty cases and valid batch, worker and retry settings")
    working = match(cases, load(args.direct))
    candidates = match(cases, load(args.candidate))
    method = candidates[0]["method"]
    cards = {c["id"]: prepare(c, w, a, method) for c, w, a in zip(cases, working, candidates, strict=True)}
    pending = [c for c in cases if cards[c["id"]]["alternatives"]]
    replies = {}
    if pending:
        packets = [[cards[c["id"]] for c in group] for group in batches(pending, args.batch)]
        answers = trials(args, [(PROMPT + compact(packet), SCHEMA) for packet in packets], runner)
        for packet, answer in zip(packets, answers, strict=True):
            for item in match(packet, answer["edits"]):
                replies[item["id"]] = item["decisions"]
    else:
        # Shared trials require at least one call. Keep the same cost contract at zero.
        save(args.out / "plan.json", [dict(model=args.model, effort=args.effort, requests=[])])
        save(args.out / "usage.json", [dict.fromkeys((*COUNTS, "seconds", "calls"), 0)])

    rows = []
    for case, draft in zip(cases, working, strict=True):
        card = cards[case["id"]]
        decisions = replies[card["id"]] if card["alternatives"] else []
        rows.append(select(case, draft, card, decisions))
    return rows


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    for name in ("cases", "direct", "candidate"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
