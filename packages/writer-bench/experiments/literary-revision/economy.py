"""A selective literary line edit with explicit paragraph addresses."""
import argparse
from pathlib import Path

from edit import batches, evidence, publish, render
from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, load, match, object_schema, options, trials

PROMPT = (
    "You are a bilingual literary line editor polishing a translated Chinese cultivation novel. " +
    DATA_RULE +
    "Read the English as a scene, then read its Chinese. Correct what changes the story. "
    "Make each changed line earn its place. Find the words that sound translated rather than spoken or felt. "
    "Use the most alive, precise, economical English that carries the source. Prefer a strong verb or a clean "
    "turn of syntax to another adjective, gesture, intensifier, speech tag or explanation. Retain a concrete "
    "image, a purposeful pause or the repeated word a reply plays on. Leave a line alone if you can only "
    "swap synonyms. Resist the urge to clarify every pronoun by naming the character or to explain subtext. "
    "Keep omissions that create suspense. Let voices differ by rank, familiarity, urgency and temperament. "
    "Preserve all facts, relationships, level of certainty, cosmology, ambiguity, references, timing and "
    "proper names. Restore source details the draft missed. Verify Chinese direction of action and attribution "
    "one last time. Do not inflate or summarize. Neighboring text gives context, not extra content. "
    "Return an array of changed paragraphs per ID. Each entry gives the local paragraph number and its entire "
    "replacement. Keep each speech turn, verse line break and paragraph boundary. Preserve quotation marks "
    "that continue across paragraphs. Never combine, split, skip content or change a neighbor. No entry for "
    "an unchanged paragraph. Return an empty changes list for a passage that needs no edits.\n"
)
SCHEMA = object_schema(edits=array_schema(object_schema(
    id=STRING, changes=array_schema(object_schema(number=INTEGER, replacement=STRING)),
)))


def request(chunk):
    cards = []
    for case in chunk:
        card = evidence(case)
        card["english"] = list(enumerate(card["english"], 1))
        cards.append(card)
    return PROMPT + compact(cards), SCHEMA


def apply_changes(case, proposal):
    lines = list(case["english"])
    used = set()
    for change in proposal["changes"]:
        number = change["number"]
        if type(number) is not int or not 1 <= number <= len(lines) or number in used:
            lines = []
            break
        lines[number - 1] = change["replacement"]
        used.add(number)
    return render(case, {"english": lines}, "economy")


def process(cases, args, runner=None):
    chunks = batches(cases, args.batch)
    answers = trials(args, [request(chunk) for chunk in chunks], runner)
    rows = [apply_changes(case, reply) for batch, answer in zip(chunks, answers, strict=True)
            for case, reply in zip(batch, match(batch, answer["edits"]), strict=True)]
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
