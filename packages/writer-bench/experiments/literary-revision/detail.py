"""Try recovering imagery before the final line edit, with separately resumable stages."""
import argparse
from pathlib import Path

import finish
import texture
from edit import batches, publish, render, validate
from protocol import compact, digest, load, match, options, trials
from restore import SCHEMA


def _prepare(case, draft, upstream):
    indices = (case["chapter"], case["start"], case["zh_start"], *case["zh_focus"])
    if any(type(n) is not int or n < 1 for n in indices):
        raise ValueError("Invalid passage coordinates")
    validate(case)
    for field in ("before", "after"):
        if not isinstance(case[field], list) or any(not isinstance(s, str) or not s.strip() for s in case[field]):
            raise ValueError("Invalid neighboring text")
    if not isinstance(case["terms"], list) or any(
        not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(t, str) and t.strip() for t in pair)
        for pair in case["terms"]
    ):
        raise ValueError("Invalid bilingual term pairs")

    lines = draft.get("english")
    if (not isinstance(lines, list) or len(lines) != len(case["english"])
            or any(not finish._layout(a, b) for a, b in zip(case["english"], lines))):
        raise ValueError("Invalid upstream paragraph map")
    expected = render(case, draft, upstream)
    if (type(draft.get("changed")) is not int or expected["status"] == "invalid"
            or any(draft.get(k) != expected[k] for k in expected)):
        raise ValueError("Invalid or mismatched upstream proposal")

    # Only the local copy for the shared card builder needs its expected input label.
    # Keep the original texture and finishing card IDs for matched comparisons.
    card = finish.prepare(case, {**draft, "method": "anchored"})
    if upstream == "anchored":
        card["id"] = digest(["texture", case["id"]])[:20]
    return card


def _run(cases, args, runner, upstream, method, prompt, effort):
    if not cases:
        raise ValueError("Expected aligned cases")
    ordered = match(cases, load(getattr(args, upstream)))
    drafts = {d["id"]: d for d in ordered}
    cards = {c["id"]: _prepare(c, d, upstream) for c, d in zip(cases, ordered, strict=True)}
    chunks = batches(cases, args.batch)
    packets = [[cards[c["id"]] for c in chunk] for chunk in chunks]
    stage = argparse.Namespace(**vars(args))
    stage.effort = getattr(args, "effort", None) or effort
    replies = trials(stage, [(prompt + compact(packet), SCHEMA) for packet in packets], runner)
    rows = []
    for chunk, packet, reply in zip(chunks, packets, replies, strict=True):
        answers = match(packet, reply["edits"])
        for case, card, answer in zip(chunk, packet, answers, strict=True):
            result = finish.finish(case, drafts[case["id"]], card, answer)
            rows.append({**result, "method": method})
    return match(cases, rows)


def process(cases, args, runner=None):
    return _run(cases, args, runner, "anchored", "detail", texture.PROMPT, "high")


def refinish(cases, args, runner=None):
    return _run(cases, args, runner, "detail", "refinish", finish.PROMPT, "xhigh")


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.set_defaults(effort=None)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--anchored", type=Path)
    stage.add_argument("--detail", type=Path)
    args = parser.parse_args()
    run = process if args.anchored else refinish
    publish(args, run(load(args.cases), args))


if __name__ == "__main__":
    main()
