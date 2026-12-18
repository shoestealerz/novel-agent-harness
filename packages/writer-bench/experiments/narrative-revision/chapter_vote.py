"""Repeat anonymous fidelity comparisons with the entire current Chinese chapter available."""
from collections import Counter
import json
from pathlib import Path

import bootstrap
import blind
import evaluate
import evidence
import joint
import verify
from accounting import require
from baseline import resume, validated
from context_window import context
from inference import _check
from protocol import DATA_RULE, compact, digest, keyed, load, match, options, private_dir, save, trials


BRIEF = (
    DATA_RULE + evaluate.RUBRICS["fidelity"] +
    " Read the chapter in order: zh_before, zh_focus, zh_after. Only zh_focus is being translated. "
    "Use surrounding events and later explanations to test ambiguous words, relations and who is speaking. "
    "Account for any relevant evidence outside the focus in your reason. Do not ask for surrounding "
    "material to be translated here. Penalize a premature explanation or a detail that belongs later. "
    "If the chapter supports multiple readings, allow them." + evaluate.QUESTION
)


def chapters_for(cases, chapters):
    keyed(cases)
    by_chapter = {c["chapter"]: c for c in chapters}
    require(len(by_chapter) == len(chapters))
    result = {}
    for case in cases:
        chapter = by_chapter[case["chapter"]]
        context(case, chapter, budget=0)
        require(case["alignment"]["confidence"] in ("clear", "partial"))
        source = chapter["chinese"]
        require(sum(map(len, source)) <= 40_000)
        first, last = case["zh_focus"]
        result[case["id"]] = dict(zh_before=source[:first - 1], zh_focus=source[first - 1:last],
                                    zh_after=source[last:])
    return result


def sessions(cases, left, right, sources, seed):
    pairs = evaluate.compare(cases, left, right, "fidelity")
    # Bind the randomization to every paragraph AND to where the focus begins and ends.
    for pair in pairs:
        view = sources[pair["id"]]
        require(view["zh_focus"] == pair["chinese"])
        pair["chinese"] = [compact(view)]
    for reverse in (False, True):
        cards, keys = blind.packet(pairs, seed, reverse)
        for card in cards:
            card.update(json.loads(card.pop("chinese")[0]))
        yield cards, keys


def transitions(before, after):
    """Positive and negative order-stable directions, always relative to the right version."""
    choices = ("left", "right", "tie", "disagreement", "identical", "abstain")
    require(before and before.keys() == after.keys())
    matrix = {i: dict.fromkeys(choices, 0) for i in choices}
    for case, old in before.items():
        new = after[case]
        require(old in choices and new in choices and (old == "identical") == (new == "identical"))
        matrix[old][new] += 1
    return dict(
        n=len(before), matrix=matrix,
        flips=matrix["left"]["right"] + matrix["right"]["left"],
        newly_decided=sum(matrix[a][b] for a in choices[2:] for b in choices[:2]),
        newly_inconclusive=sum(matrix[a][b] for a in choices[:2] for b in choices[2:]),
    )


def replay(prompt, schema, out, **kwargs):
    require((out / "receipt.json").is_file() and not (out / "receipt.json").is_symlink())
    return resume(prompt, schema, out, **kwargs)


def run(args, runner=None):
    require(args.workers > 0 and 0 <= args.retry_failed <= 4)
    cases, chapters, left, right = map(load, (args.cases, args.chapters, args.left, args.right))
    left, right = (validated(cases, p, p[0]["method"]) for p in (left, right))
    require(left[0]["method"] != right[0]["method"])
    sources = chapters_for(cases, chapters)
    root = args.out
    if args.offline:
        for name in ("seed.json", "bindings.json", "summary.json", "private-keys.jsonl",
                     "decisions.json", "ballots.jsonl", "invalid-batches.json"):
            evidence._secure(root / name)
        runner = replay
    require(not root.is_symlink() and not (root / "calls").is_symlink())
    private_dir(root)
    save(root / "bindings.json", [dict(cases=digest(cases), left=digest(left), right=digest(right),
                                        chapters=digest(sources), model=args.model, effort=args.effort)])
    both = list(sessions(cases, left, right, sources, evaluate.read_seed(root)))
    save(root / "private-keys.jsonl", [key for _, key in both])
    packets = [(i, c) for i, (cards, _) in enumerate(both) for c in cards]
    jobs = [(BRIEF + compact([card]), evaluate.SCHEMA) for _, card in packets]
    if args.offline and jobs:
        evidence._secure(root / "usage.json")
        evidence._stage(root, {})
    replies = trials(args, jobs, runner or resume) if jobs else []
    votes = [[], []]
    invalid = []
    for j, ((orientation, card), reply) in enumerate(zip(packets, replies, strict=True)):
        _check(evaluate.SCHEMA, reply)
        try:
            vote, = match([card], reply["votes"])
            require(bool(vote["reason"].strip()))
        except ValueError:
            invalid.append(j)
            vote = dict(id=card["id"], choice="abstain", reason="Unusable card coverage or reason.")
        votes[orientation].append(vote)
    result = blind.score(both[0][1], votes[0], both[1][1], votes[1])
    decisions = result.pop("outcomes")
    result.update({
        "left": left[0]["method"], "right": right[0]["method"], "rubric": "chapter",
        "positions": dict(Counter(v["choice"] for group in votes for v in group)),
        "left_status": dict(Counter(r["status"] for r in left)),
        "right_status": dict(Counter(r["status"] for r in right)),
    })
    save(root / "invalid-batches.json", [{"jobs": invalid}])
    save(root / "ballots.jsonl", votes)
    save(root / "decisions.json", [decisions])
    save(root / "summary.json", [result])
    # The earlier review is consulted only after sealing all new ballots.
    if args.focus:
        verify._verify_rubric(args.focus, "fidelity", cases, left, right)
        pairs = evaluate.compare(cases, left, right, "fidelity")
        seed = evidence._record(args.focus / "seed.json")["seed"]
        evidence._ballots(args.focus, "fidelity", [blind.packet(pairs, seed, r) for r in (False, True)])
        original = joint.assessment(args.focus, "fidelity")[3]["outcomes"]
        changes = transitions(original, decisions)
        save(root / "transitions.json", [changes])
        result["transitions"] = changes
    return result


if __name__ == "__main__":
    parser = options(evidence.Parser(prog="chapter_vote.py", description=__doc__))
    for name in ("cases", "chapters", "left", "right"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--focus", type=Path)
    parser.add_argument("--offline", action="store_true")
    try:
        result = run(parser.parse_args())
        print(compact({k: result[k] for k in ("n", "counts", "net", "ci95")}))
    except evidence.UNSAFE:
        parser.error("")
