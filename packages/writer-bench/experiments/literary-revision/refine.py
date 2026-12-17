"""Try exact phrase substitutions on an existing bilingual line edit."""
import argparse
from pathlib import Path

import detail
import splice
from edit import batches, publish
from protocol import compact, load, match, options, trials


def prepare(case, draft):
    # Validate the actual upstream contract before adapting a local copy.
    # Keep the span editor's identical anonymous IDs, wording and locks.
    detail._prepare(case, draft, "line")
    return splice.prepare(case, {**draft, "method": "direct"})


def process(cases, args, runner=None):
    if not cases:
        raise ValueError("Expected aligned cases")
    ordered = match(cases, load(args.line))
    drafts = {row["id"]: row for row in ordered}
    cards = {c["id"]: prepare(c, d) for c, d in zip(cases, ordered, strict=True)}
    chunks = batches(cases, args.batch)
    packets = [[cards[c["id"]] for c in group] for group in chunks]
    replies = trials(args, [(splice.PROMPT + compact(packet), splice.SCHEMA) for packet in packets], runner)
    rows = []
    for group, packet, reply in zip(chunks, packets, replies, strict=True):
        answers = match(packet, reply["edits"])
        for case, card, answer in zip(group, packet, answers, strict=True):
            result = splice.apply(case, drafts[case["id"]], card, answer)
            rows.append({**result, "method": "refine"})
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
