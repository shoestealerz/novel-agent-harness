"""Prepare an anonymous offline reading panel or count one completed local ballot."""
import argparse
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import re
import secrets
import stat

import bootstrap
import blind
import evaluate
import evidence
import reader
from accounting import require
from baseline import validated
from context_window import context
from protocol import compact, digest, keyed, private_dir, save
from verify import _rows

ROOT = Path(__file__).resolve().parent
AXES = ("prose", "meaning")
CHOICES = ("A", "B", "tie", "skip")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check the private study inputs, output directory and optional completed ballot")


def parser():
    cli = Parser(prog="panel.py", description=__doc__)
    for name in ("cases", "chapters", "left", "right", "out"):
        cli.add_argument("--" + name, required=True, type=Path)
    cli.add_argument("--ballot", type=Path, help="Count one completed local ballot against the existing draw")
    return cli


def _private_file(path):
    evidence._outside(path)
    evidence._secure(path.parent, directory=True)
    evidence._secure(path)


def _inputs(args):
    paths = (args.cases, args.chapters, args.left, args.right)
    for path in paths:
        _private_file(path)
    cases, chapters, left, right = map(_rows, paths)
    keyed(cases)
    books = {book["chapter"]: book for book in chapters}
    require(len(books) == len(chapters))
    require(all(type(n) is int and n > 0 for n in books))
    occupied = set()
    for case in cases:
        book = books[case["chapter"]]
        context(case, book, budget=0)
        alignment = case["alignment"]
        require(alignment.get("id", case["id"]) == case["id"])
        require(alignment["confidence"] in ("clear", "partial"))
        first = case["start"] - 1
        end = first + len(case["english"])
        require(len(case["before"]) <= first)
        require(case["before"] == book["english"][first - len(case["before"]):first])
        require(case["after"] == book["english"][end:end + len(case["after"])])
        for index in range(first, end):
            key = (case["chapter"], index)
            require(key not in occupied)
            occupied.add(key)

    for rows in (left, right):
        require(re.fullmatch(r"[a-z][a-z0-9_-]*", rows[0]["method"]))
    left = validated(cases, left, left[0]["method"])
    right = validated(cases, right, right[0]["method"])
    pairs = evaluate.compare(cases, left, right, "fidelity")
    return pairs, digest([cases, chapters, left, right])


def _hash(text):
    return "sha256-" + b64encode(sha256(text.encode("utf-8")).digest()).decode("ascii")


def _asset(name):
    path = ROOT / name
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    return path.read_text(encoding="utf-8")


def _render(cards, binding):
    # Explicitly project the visible fields. Private keys, notes and input
    # metadata must stay out of the browser even if the shared packet evolves.
    visible = [{k: c[k] for k in ("id", "a", "b", "chinese")} for c in cards]
    data = compact(dict(version=1, binding=binding, cards=visible))
    for ch in "<>&\u2028\u2029":
        data = data.replace(ch, "\\u%04x" % ord(ch))
    html, css, script = map(_asset, ("panel.html", "panel.css", "panel.js"))
    policy = (f"default-src 'none'; script-src '{_hash(script)}'; style-src '{_hash(css)}'; "
              "base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'")
    for marker, value in (("@@policy@@", policy), ("@@css@@", css), ("@@js@@", script), ("@@data@@", data)):
        require(html.count(marker) == 1)
        html = html.replace(marker, value)
    return html


def _score(path, binding, cards, keys):
    _private_file(path)
    require(path.stat().st_size <= 1024 + len(cards) * 192)
    ballot = evidence._record(path)
    require(set(ballot) == {"version", "binding", "votes"})
    require(type(ballot["version"]) is int and ballot["version"] == 1)
    require(ballot["binding"] == binding and isinstance(ballot["votes"], list))
    by_id = {entry["card_id"]: entry["a"] for entry in keys.values() if entry["card_id"] is not None}
    require(len(by_id) == len(cards))
    counts = {axis: dict(left=0, right=0, tie=0, skip=0, identical=len(keys) - len(cards)) for axis in AXES}
    for card, vote in zip(cards, ballot["votes"], strict=True):
        require(isinstance(vote, dict) and set(vote) == {"id", *AXES} and vote["id"] == card["id"])
        side = by_id[card["id"]]
        other = "left" if side == "right" else "right"
        for axis in AXES:
            choice = vote[axis]
            require(choice in CHOICES)
            outcome = {"A": side, "B": other}.get(choice, choice)
            counts[axis][outcome] += 1
    return counts


def run(args, runner=None):
    """Publish or check the original draw. Human reading never invokes a runner."""
    try:
        pairs, inputs = _inputs(args)
        root = args.out.expanduser()
        require(not root.is_symlink())
        if args.ballot is None:
            root = private_dir(root)
        evidence._outside(root)
        evidence._secure(root, directory=True)
        page = root / "panel.html"
        private = root / "bindings.json"
        fresh = not any(root.iterdir())
        if fresh:
            require(args.ballot is None)
            seed = secrets.token_hex(32)
        else:
            evidence._secure(page)
            prior = evidence._record(private)
            seed = prior["seed"]
            require(re.fullmatch("[a-f0-9]{64}", seed) and prior["inputs"] == inputs)

        # The shared packet uses independent draws for side, order and public ID.
        cards, keys = blind.packet(pairs, seed)
        binding = digest(["panel-1", seed, inputs, cards])
        document = _render(cards, binding)
        record = dict(version=1, seed=seed, inputs=inputs, binding=binding, keys=keys, page=_hash(document))
        if fresh:
            save(private, [record])
            reader.publish(page, document)
        else:
            require(digest(prior) == digest(record) and page.read_bytes() == document.encode("utf-8"))

        summary = dict(n=len(pairs), pairs=len(cards), identical=len(pairs) - len(cards))
        if args.ballot is not None:
            summary.update(_score(args.ballot, binding, cards, keys))
        return summary
    except evidence.UNSAFE:
        raise ValueError("Invalid panel inputs, saved draw or ballot") from None


if __name__ == "__main__":
    cli = parser()
    try:
        print(compact(run(cli.parse_args())))
    except ValueError:
        cli.error("")
