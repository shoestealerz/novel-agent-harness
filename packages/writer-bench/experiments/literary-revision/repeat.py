"""Measure one additional exact-span pass on the refined English."""
import argparse
from pathlib import Path

import detail
import splice
from edit import batches, publish
from protocol import compact, load, match, options, trials


NEXT = {"refine": "repeat", "repeat": "third", "third": "fourth", "fourth": "fifth", "fifth": "sixth"}


def prepare(case, draft, upstream="refine"):
    # Check the true method and all inherited locks before adapting a local copy.
    if upstream not in NEXT:
        raise ValueError("Unknown input stage")
    detail._prepare(case, draft, upstream)
    return splice.prepare(case, {**draft, "method": "direct"})


def process(cases, args, runner=None):
    if not cases:
        raise ValueError("Expected aligned cases")
    inputs = [name for name in NEXT if getattr(args, name, None) is not None]
    if len(inputs) != 1:
        raise ValueError("Expected exactly one input stage")
    upstream, = inputs
    ordered = match(cases, load(getattr(args, upstream)))
    drafts = {row["id"]: row for row in ordered}
    cards = {c["id"]: prepare(c, d, upstream) for c, d in zip(cases, ordered, strict=True)}
    chunks = batches(cases, args.batch)
    packets = [[cards[c["id"]] for c in group] for group in chunks]
    replies = trials(args, [(splice.PROMPT + compact(packet), splice.SCHEMA) for packet in packets], runner)
    rows = []
    for group, packet, reply in zip(chunks, packets, replies, strict=True):
        answers = match(packet, reply["edits"])
        for case, card, answer in zip(group, packet, answers, strict=True):
            result = splice.apply(case, drafts[case["id"]], card, answer)
            rows.append({**result, "method": NEXT[upstream]})
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    for name in NEXT:
        group.add_argument("--" + name, type=Path)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
