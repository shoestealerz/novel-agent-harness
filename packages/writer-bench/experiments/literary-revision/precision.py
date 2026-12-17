"""Repair a specific source discrepancy without a new stylistic pass."""
import argparse
from pathlib import Path

import refine
import splice
from edit import batches, publish
from protocol import DATA_RULE, compact, load, match, options, trials


PROMPT = (
    "You are the final bilingual copy editor of a Chinese cultivation novel. " + DATA_RULE +
    "The numbered English has already been line edited. Leave its prose alone. Read the Chinese "
    "focus in context first. What exactly must be true here? What remains uncertain? Test the "
    "English against that reading. Pay attention to who acts or speaks, where something ends up, "
    "physical contact, what is compared, which side of a limit a quantity falls on, the scope of "
    "negation and whether something happened before, during or after another event. Distinguish "
    "wanting from being able, inference from knowledge, and a possibility from an accomplished fact. "
    "Keep the speaker's social position, technical distinctions, intentional understatement and ambiguity. "
    "Earlier English is fallible. Never import a fact from a neighbor or assume paragraph boundaries match. "
    "Only intervene if you can identify a specific consequential misunderstanding and a short phrase "
    "that will fix it. Prefer the fewest changed words that preserve natural English, cadence, voice and "
    "every other implication. No synonym polishing, literal glosses, explanatory additions or changes "
    "for fluency alone. Reread each substitution in place, including spelling and grammar. "
    "Return one edit per ID with spans=[] if the wording is defensible or the evidence inconclusive. "
    "For each repair give the local paragraph number, before copied exactly once from that working "
    "paragraph, after as its replacement and a short exact cue containing words or numbers from a single "
    "zh_focus paragraph proving the discrepancy. Preserve names and listed expressions. Use whole words, "
    "nonempty phrases up to 12 words and 96 characters each, no outer whitespace, line breaks or quotation "
    "marks. Use at most three nonoverlapping spans per paragraph against the unchanged working text, "
    "covering at most half its words. Never replace the entire paragraph. No explanations.\n"
)


def repair(case, draft, card, answer):
    row = splice.apply(case, draft, card, answer, lexical_cue=True)
    return {**row, "method": "precision"}


def process(cases, args, runner=None):
    if not cases:
        raise ValueError("Expected aligned cases")
    ordered = match(cases, load(args.line))
    drafts = {row["id"]: row for row in ordered}
    cards = {c["id"]: refine.prepare(c, d) for c, d in zip(cases, ordered, strict=True)}
    chunks = batches(cases, args.batch)
    packets = [[cards[c["id"]] for c in group] for group in chunks]
    replies = trials(args, [(PROMPT + compact(packet), splice.SCHEMA) for packet in packets], runner)
    rows = []
    for group, packet, reply in zip(chunks, packets, replies, strict=True):
        answers = match(packet, reply["edits"])
        for case, card, answer in zip(group, packet, answers, strict=True):
            rows.append(repair(case, drafts[case["id"]], card, answer))
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--line", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
