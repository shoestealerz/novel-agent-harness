"""Compare two complete chapter readings in both orders, in English and against Chinese."""
import argparse
import fcntl
import os
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory

import bootstrap
import audit_proof
import baseline
import blind
import evidence
import review_data
from accounting import require
from anchored import contains
from inference import _check
from protocol import DATA_RULE, STRING, STRINGS, compact, digest, object_schema, options, private_dir, save, trials
from supplement import _line
from witness import HAN


BRIEFS = {
    "prose": (
        "Read each English chapter straight through as fiction. Listen across paragraphs. Does the thought "
        "at the end of one line set up the next? Does a delayed reply land, or has the narrator used up "
        "its force? Follow each speaker across turns and each shift in intimacy, rank and register. Notice "
        "where the scene speeds up, lingers or changes direction. Distinguish a deliberate break in rhythm "
        "from a jarring change in voice. Allow a plain line or an odd image to do its work. Judge the "
        "sustained reading, not which isolated sentence sounds more polished. Do not guess at a source text."
    ),
    "fidelity": (
        "Read the entire Chinese chapter, then each English version through. Follow the speaker, addressee "
        "and point of view across turns. Check the sequence of actions, causes and consequences, names, "
        "titles and recurring terms, and whether references still make sense later in the scene. Track "
        "what a character or reader can know at each moment. Later context can settle a reference without "
        "making an earlier ambiguity explicit. Allow idiomatic wording, different paragraph divisions and "
        "genuine uncertainty in the Chinese. Judge continuity of meaning across the chapter, not elegance."
    ),
}
QUESTION = (
    " A and B are the two versions, each an ordered array of paragraphs. Read them independently first. "
    "Prefer A or B only for a consequential difference. Choose tie for equally successful or equally flawed "
    "readings and uncertain if you cannot tell. Return the exact id and a short English reason explaining "
    "how a particular moment affects the reading beyond that line. Supply up to three short verbatim "
    "English phrases per side in a_anchors and b_anchors. Include at least one from the side you prefer. "
    "Copy exact consecutive words from one paragraph at a time, preserving case and punctuation. Avoid "
    "redactions. For a missing detail cite the surrounding wording. Use [] where no anchor is needed. "
    "Do not propose edits or speculate about authorship.\n"
)
SCHEMA = object_schema(
    id=STRING, choice={**STRING, "enum": ["A", "B", "tie", "uncertain"]},
    reason=STRING, a_anchors=STRINGS, b_anchors=STRINGS,
)
MASK = "[…]"
ERRORS = ("foreign_id", "missing_reason", "too_many_anchors", "missing_support", "unmatched_anchor")
FILES = {"bindings.json", "private-keys.jsonl", "judgments.jsonl", "summary.json"}


def _inputs(args):
    cases, books, left, right = map(review_data._rows, (args.cases, args.chapters, args.left, args.right))
    require(1 <= len(books) <= 2)
    for i, book in enumerate(books):
        number = book["chapter"]
        require(type(number) is int and number > 0 and (not i or number == books[i - 1]["chapter"] + 1))
        for lang in ("english", "chinese"):
            lines = book[lang]
            require(isinstance(lines, list) and lines and all(map(_line, lines)))
        require(sum(map(len, book["chinese"])) <= 40_000)
    current = books[-1]
    review_data._windows(cases, current)
    require(all("before" in c and "after" in c for c in cases))
    # Validate the original case identities before flattening only the current chapter.
    prior, a = review_data._version(cases, left, current)
    candidate, b = review_data._version(cases, right, current)
    require(prior[0]["method"] != candidate[0]["method"])
    binding = dict(version=1, cases=digest(cases), chapters=digest(books), left=digest(left), right=digest(right),
                   model=args.model, effort=args.effort)
    return binding, dict(chapter=current["chapter"], chinese=current["chinese"], left=a, right=b)


def _cards(chapter, seed):
    sessions, jobs = [], []
    for axis, brief in BRIEFS.items():
        pair = dict(chapter, id=axis)
        if axis == "prose":
            pair.pop("chinese")
            for side in ("left", "right"):
                pair[side] = [HAN.sub(MASK, line) for line in chapter[side]]
        for reverse in (False, True):
            cards, key = blind.packet([pair], seed, reverse)
            card = None
            if cards:
                raw, = cards
                card = {"id": raw["id"]}
                if axis == "fidelity":
                    card["chinese"] = raw["chinese"]
                card.update(A=raw["a"], B=raw["b"])
                jobs.append((DATA_RULE + brief + QUESTION + compact(card), SCHEMA))
            sessions.append((axis, key, card))
    require(len({card["id"] for _, _, card in sessions if card}) == len(jobs))
    return sessions, jobs


def _vote(card, answer, a_side, chapter):
    """Locate every quote on the displayed side and in the same unmasked paragraph."""
    _check(SCHEMA, answer)
    choice = answer["choice"]
    errors, matches = [], {}
    if answer["id"] != card["id"]:
        errors.append("foreign_id")
    if not any(c.isalnum() for c in answer["reason"]):
        errors.append("missing_reason")
    b_side = "right" if a_side == "left" else "left"
    for side, name in (("A", a_side), ("B", b_side)):
        anchors = answer[side.lower() + "_anchors"]
        if len(anchors) > 3:
            errors.append("too_many_anchors")
        if side == choice and not anchors:
            errors.append("missing_support")
        matches[side] = []
        for quote in anchors:
            places = []
            if quote == quote.strip() and MASK not in quote and re.search("[a-zA-Z]", quote):
                places = [n for n, (shown, original) in enumerate(zip(card[side], chapter[name], strict=True), 1)
                          if quote in shown and contains(shown, quote) and contains(original, quote)]
            if not places:
                errors.append("unmatched_anchor")
            matches[side].append(places)
    vote = dict(id=card["id"], choice="abstain" if errors or choice == "uncertain" else choice)
    return dict(answer=answer, matches=matches, errors=errors, vote=vote)


def _score(chapter, sessions, answers):
    records, summary = [], {}
    replies = iter(answers)
    for axis in BRIEFS:
        pair, judgments = [], []
        for label, key, card in sessions:
            if axis != label:
                continue
            votes = []
            if card:
                judgment = _vote(card, next(replies), key[axis]["a"], chapter)
                judgments.append(judgment)
                votes.append(judgment["vote"])
            pair.extend((key, votes))
        result = blind.score(*pair)
        records.append(dict(axis=axis, readings=judgments, outcome=result["outcomes"][axis]))
        summary[axis] = dict(n=1, **result["counts"], **result["failures"],
                             **{error: sum(error in j["errors"] for j in judgments) for error in ERRORS},
                             invalid_votes=sum(bool(j["errors"]) for j in judgments),
                             uncertain_votes=sum(j["answer"]["choice"] == "uncertain" for j in judgments))
    return records, summary


def _read(args, root, jobs, complete, runner):
    folder = root / "reading"
    if not jobs:
        require(not folder.exists())
        return []
    options = argparse.Namespace(**{**vars(args), "out": folder})
    if complete or (folder / "usage.json").exists():
        counts, _, _ = evidence._stage(folder, {})
        require(not counts["incomplete_stages"])
        # Reconstruct the exact invocation hashes and retry history without ever
        # giving the replay path access to a caller-supplied or live runner.
        def replay(prompt, schema, out, **kwargs):
            return audit_proof._offline(root, {"reading"}, prompt, schema, out, **kwargs)

        with TemporaryDirectory() as tmp:
            options.out = Path(tmp) / "reading"
            options.retry_failed = 4
            answers = trials(options, jobs, replay)
            for name in ("plan.json", "usage.json"):
                require((options.out / name).read_bytes() == (folder / name).read_bytes())
            return answers
    if (folder / "calls").exists() and any((folder / "calls").iterdir()):
        require((folder / "plan.json").is_file())
    return trials(options, jobs, runner or baseline.resume)


def _run(args, root, binding, chapter, runner):
    for path in root.rglob("*"):
        evidence._secure(path, directory=path.is_dir())
    files = {p.name for p in root.iterdir()}
    require(files <= FILES | {"reading"})
    if args.offline or "summary.json" in files:
        require(FILES <= files)
    if "reading" in files or "judgments.jsonl" in files:
        require("private-keys.jsonl" in files)
    if files:
        seed = evidence._record(root / "bindings.json")["seed"]
        require(isinstance(seed, str) and re.fullmatch("[0-9a-f]{64}", seed))
    else:
        seed = secrets.token_hex(32)
    save(root / "bindings.json", [dict(binding, seed=seed)])
    sessions, jobs = _cards(chapter, seed)
    save(root / "private-keys.jsonl", [key for _, key, _ in sessions])
    answers = _read(args, root, jobs, args.offline or "judgments.jsonl" in files, runner)
    require(len(answers) == len(jobs) and _inputs(args)[0] == binding)
    judgments, result = _score(chapter, sessions, answers)
    save(root / "judgments.jsonl", judgments)
    save(root / "summary.json", [result])
    return result


def run(args, runner=None):
    """Return a numeric chapter outcome per axis. Preserve both private readings."""
    try:
        require(type(args.workers) is int and args.workers > 0 and type(args.offline) is bool)
        require(type(args.retry_failed) is int and 0 <= args.retry_failed <= 4)
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.model))
        require(args.effort in ("medium", "high", "xhigh", "max"))
        binding, chapter = _inputs(args)
        require(not args.out.expanduser().is_symlink() and (not args.offline or args.out.is_dir()))
        root = private_dir(args.out)
        evidence._secure(root, directory=True)
        fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            return _run(args, root, binding, chapter, runner)
        finally:
            os.close(fd)
    except evidence.UNSAFE:
        raise ValueError("Check the complete chapter, both drafts and the private reading records.") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check the private chapter, drafts, output folder and reading options.")


def parser():
    cli = options(Parser(prog="chapter_scene.py", description=__doc__, allow_abbrev=False))
    for name in ("cases", "chapters", "left", "right"):
        cli.add_argument("--" + name, type=Path, required=True)
    cli.add_argument("--offline", action="store_true")
    return cli


if __name__ == "__main__":
    cli = parser()
    try:
        print(compact(run(cli.parse_args())))
    except ValueError:
        cli.error("")
