"""Shared evidence, validated prompts and corrections for contextual editors."""
import argparse
from pathlib import Path
import re

import bootstrap
from baseline import resume, validated
from context_window import context
import detail
import edit
import finish
from protocol import DATA_RULE, compact, digest, keyed, load, match, options, private_dir, trials


def parser(description):
    cli = options(argparse.ArgumentParser(description=description))
    for name in ("cases", "chapters", "draft"):
        cli.add_argument("--" + name, type=Path, required=True)
    cli.add_argument("--upstream", required=True)
    cli.add_argument("--budget", type=int, default=3000)
    cli.add_argument("--batch", type=int, default=2)
    return cli


def prepare(cases, args):
    if not re.fullmatch("[a-z]+", args.upstream):
        raise ValueError("Expected a single editing stage")
    chapters = {}
    for row in load(args.chapters):
        number = row["chapter"]
        if type(number) is not int or number <= 0 or number in chapters:
            raise ValueError("Duplicate or invalid chapter")
        chapters[number] = row
    drafts = validated(cases, load(args.draft), args.upstream)
    cards = []
    for case, draft in zip(cases, drafts, strict=True):
        chapter = case["chapter"]
        confidence = case.get("alignment", {}).get("confidence")
        if confidence not in ("clear", "partial") or chapter not in chapters:
            raise ValueError("Missing or uncertain correspondence")
        extra = context(case, chapters[chapter], chapters.get(chapter - 1), budget=args.budget)
        base = detail._prepare(case, draft, args.upstream)
        # Rebuild from an allowlist. No notes, previous suggestions, chapter IDs or scores.
        cards.append({
            "id": digest(["narrative-1", case["id"]])[:20],
            "zh_focus": base["zh_focus"], "boundary": confidence, **extra,
            **{k: base[k] for k in ("english", "earlier_english", "names_and_terms", "preserve")},
        })
    keyed(cards)
    return drafts, cards


def ask(cases, cards, args, stage, instruction, schema, field, runner=None):
    if not re.fullmatch("[a-z][a-z0-9_]*", stage) or len(cards) != len(cases):
        raise ValueError("Invalid stage or card coverage")
    keyed(cards)
    root = private_dir(args.out)
    out = root / stage
    if out.is_symlink():
        raise ValueError("Refuse a linked stage")
    by_case = {case["id"]: card for case, card in zip(cases, cards, strict=True)}
    blocks = [[by_case[row["id"]] for row in group] for group in edit.batches(cases, args.batch)]
    jobs = [(instruction.rstrip() + " " + DATA_RULE + "\n" + compact(block), schema) for block in blocks]
    opts = argparse.Namespace(**{**vars(args), "out": out})
    results = trials(opts, jobs, runner or resume)
    ordered = [item for block, result in zip(blocks, results, strict=True)
               for item in match(block, result[field])]
    return match(cards, ordered)


def apply(cases, drafts, cards, answers, method):
    """Hold unverifiable changes and reject structurally unusable answers."""
    result = []
    for case, draft, card, answer in zip(cases, drafts, cards, match(cards, answers), strict=True):
        if (draft["id"] != case["id"] or draft["input"] != digest(case)
                or card["id"] != digest(["narrative-1", case["id"]])[:20]
                or card["zh_focus"] != edit.evidence(case)["zh_focus"]
                or [tuple(pair) for pair in card["english"]] != list(enumerate(draft["english"], 1))):
            raise ValueError("Changed evidence or mismatched input")
        # Keep all addresses in the same validation pass, even those lacking evidence.
        nonlexical = {item["number"]: item["cue"] for item in answer["corrections"]
                      if not any(c.isalnum() for c in item["cue"])}
        changes = [dict(item, cue="") if item["number"] in nonlexical else item
                   for item in answer["corrections"]]
        proposal = finish.finish(case, draft, card, {"corrections": changes})
        if proposal["status"] == "invalid":
            raise ValueError("Unusable correction coverage or structure")
        for item in proposal["withheld"]:
            n = item["paragraph"] - case["start"] + 1
            if n in nonlexical:
                item["cue"] = nonlexical[n]
        result.append({**proposal, "method": method})
    return validated(cases, result, method)


def main(process, description):
    args = parser(description).parse_args()
    cases = load(args.cases)
    rows = process(cases, args)
    edit.publish(args, rows)
