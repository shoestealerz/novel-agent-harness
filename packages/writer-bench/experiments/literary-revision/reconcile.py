"""Resolve disagreements between two English readings against the Chinese."""
import argparse
from pathlib import Path

import finish
import proof
from edit import batches, publish, render
from protocol import DATA_RULE, compact, digest, load, match, options, trials
from restore import SCHEMA


PROMPT = (
    "You are a bilingual literary editor working on a Chinese cultivation novel. " + DATA_RULE +
    "Read the Chinese scene first. Listen for what the narrator states and what a character only infers. "
    "Compare the numbered working English (english) with another translation (other_reading). "
    "Ask where their readers would picture different events or relationships. Follow each disagreement "
    "back to the words in zh_focus, resolving omitted subjects and links from context. Who acts on whom? "
    "What exactly does each verb govern, and what does a negative, condition or comparison apply to? "
    "Test the force of commands, scope of claims, degree of certainty and order of cause and effect. "
    "Trace shifts of speaker, kinship, rank and technical distinctions. Keep deliberate ambiguity. "
    "Either translation may be mistaken. The earlier English is also fallible. Agreement is no proof. "
    "If the working reading is sound, the difference is stylistic or the evidence is inconclusive, leave "
    "the line alone. Repair only a real loss or distortion in the working reading. Find the most natural "
    "line that restores the meaning in this voice, with its rhythm, imagery and restraint. Avoid glosses "
    "or invented motives. Reread the repaired sentence against Chinese and keep unrelated prose intact. "
    "Neighbors are context only. Chinese and English paragraph boundaries can differ and a source edge "
    "may cover neighboring material. Keep every listed expression verbatim in its numbered paragraph. "
    "Preserve paragraph order, speakers, quotation marks and verse breaks. Return one edit per ID with "
    "corrections=[] if no repair is needed. For each correction give its local paragraph number, the "
    "complete replacement paragraph and a short exact cue supporting the repair from ONE zh_focus paragraph. "
    "Copy the cue including punctuation without adding quotes. At most one correction per paragraph. "
    "No commentary.\n"
)


def prepare(case, draft, other):
    indices = (case["chapter"], case["start"], case["zh_start"], *case["zh_focus"])
    if any(type(n) is not int or n < 1 for n in indices):
        raise ValueError("Invalid passage coordinates")
    for key in ("before", "after"):
        if not isinstance(case[key], list) or any(not isinstance(s, str) or not s.strip() for s in case[key]):
            raise ValueError("Invalid neighboring text")
    if not isinstance(case["terms"], list) or any(
        not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(t, str) and t.strip() for t in pair)
        for pair in case["terms"]
    ):
        raise ValueError("Expected bilingual term pairs")

    # Use exactly the same working-copy checks and inherited locks as the proof pass.
    card = proof.prepare(case, draft)
    lines = other.get("english")
    if (not isinstance(lines, list) or len(lines) != len(case["english"])
            or any(not finish._layout(a, b) for a, b in zip(case["english"], lines))):
        raise ValueError("Invalid alternative paragraph map")
    expected = render(case, other, "direct")
    if type(other.get("changed")) is not int or any(other.get(k) != expected[k] for k in expected):
        raise ValueError("Invalid or mismatched alternative proposal")
    card["id"] = digest(["reconcile", case["id"]])[:20]
    card["other_reading"] = lines
    return card


def process(cases, args, runner=None):
    if not cases:
        raise ValueError("Expected aligned cases")
    working = match(cases, load(args.finish))
    alternatives = match(cases, load(args.direct))
    drafts = {row["id"]: row for row in working}
    cards = {case["id"]: prepare(case, draft, other)
             for case, draft, other in zip(cases, working, alternatives, strict=True)}
    chunks = batches(cases, args.batch)
    packets = [[cards[case["id"]] for case in group] for group in chunks]
    replies = trials(args, [(PROMPT + compact(packet), SCHEMA) for packet in packets], runner)
    rows = []
    for group, packet, reply in zip(chunks, packets, replies, strict=True):
        for case, card, answer in zip(group, packet, match(packet, reply["edits"]), strict=True):
            result = finish.finish(case, drafts[case["id"]], card, answer)
            rows.append({**result, "method": "reconcile"})
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    for name in ("cases", "finish", "direct"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
