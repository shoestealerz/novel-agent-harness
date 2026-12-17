"""Count joint stable preferences for the same passages, from the right side."""
import argparse
from collections import Counter
from pathlib import Path

from accounting import INVALID, counts, read, require
from blind import score
from inference import _decode
from protocol import compact


AXIS = ("win", "loss", "other")


def presentations(path):
    require(path.is_file() and not path.is_symlink())
    lines = path.read_bytes().splitlines()
    require(len(lines) == 2)
    return [_decode(line) for line in lines]


def assessment(folder, rubric):
    root = Path(folder)
    require(root.is_dir() and not root.is_symlink())
    summary = read(root / "summary.json")
    methods = (summary["left"], summary["right"])
    require(summary["rubric"] == rubric and methods[0] != methods[1])
    require(all(isinstance(name, str) and name.strip() for name in methods))

    keys = presentations(root / "private-keys.jsonl")
    ballots = presentations(root / "ballots.jsonl")
    # Reconstruct each assessment independently. Public card IDs and keyed
    # digests depend on its private seed and on the evidence in its rubric.
    result = score(keys[0], ballots[0], keys[1], ballots[1])
    require(result["outcomes"] == read(root / "decisions.json"))
    for key in ("counts", "failures"):
        require(set(summary[key]) == set(result[key]))
        require(counts(summary[key], result[key]) == result[key])
    for key in ("n", "chapters", "agreements", "agreement_n"):
        require(type(summary[key]) is int and summary[key] == result[key])
    require(summary["net"] == result["net"] and type(summary["net"]) in (float, int))
    positions = Counter(vote["choice"] for batch in ballots for vote in batch)
    require(counts(summary["positions"], summary["positions"]) == dict(positions))
    statuses = []
    for key in ("left_status", "right_status"):
        status = counts(summary[key], summary[key])
        require(sum(status.values()) == result["n"])
        statuses.append(status)
    chapters = {case: info["chapter"] for case, info in keys[0].items()}
    return methods, statuses, chapters, result


def report(prose, fidelity, denominator=None):
    """Return only fixed keys and numeric counts. Never drop an unmatched case."""
    try:
        methods, statuses, chapters, english = assessment(prose, "prose")
        other_methods, other_statuses, other_chapters, source = assessment(fidelity, "fidelity")
        require(methods == other_methods and statuses == other_statuses and chapters == other_chapters)
        require(denominator is None or (type(denominator) is int and denominator == len(chapters)))

        table = {row: dict.fromkeys(AXIS, 0) for row in AXIS}
        sides = {"right": "win", "left": "loss"}
        for case, x in english["outcomes"].items():
            y = source["outcomes"][case]
            require((x == "identical") == (y == "identical"))
            table[sides.get(x, "other")][sides.get(y, "other")] += 1
        return {
            "n": len(chapters), "chapters": english["chapters"], "table": table,
            "both_wins": table["win"]["win"], "prose_wins_fidelity_losses": table["win"]["loss"],
            "prose": {"counts": english["counts"], "failures": english["failures"]},
            "fidelity": {"counts": source["counts"], "failures": source["failures"]},
        }
    except INVALID:
        raise ValueError("Invalid paired assessment") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # The default argparse diagnostic can include private input paths.
        super().error("Expected matching prose and fidelity comparisons")


def main():
    parser = Parser(prog="joint.py", description=__doc__)
    parser.add_argument("--prose", type=Path, required=True)
    parser.add_argument("--fidelity", type=Path, required=True)
    parser.add_argument("--denominator", type=int, help="require exactly this many matched passages")
    args = parser.parse_args()
    try:
        print(compact(report(args.prose, args.fidelity, args.denominator)))
    except ValueError:
        parser.error("Invalid paired assessment")


if __name__ == "__main__":
    main()
