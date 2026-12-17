"""Rebuild the blinded comparisons offline before reporting joint preferences."""
from collections import Counter
from pathlib import Path

import blind
import evaluate
import joint
from accounting import INVALID, read, require
from edit import validate
from inference import _decode
from protocol import compact
from reader import versions


def _rows(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink())
    rows = [_decode(line) for line in path.read_bytes().splitlines()]
    require(rows and all(isinstance(row, dict) for row in rows))
    return rows


def _verify_rubric(folder, rubric, cases, left, right):
    root = Path(folder)
    require(root.is_dir() and not root.is_symlink())
    summary = read(root / "summary.json")
    require(summary["rubric"] == rubric)
    for side, proposals in (("left", left), ("right", right)):
        require(summary[side] == proposals[0]["method"])
        require(summary[side + "_status"] == dict(Counter(row["status"] for row in proposals)))

    # evaluate.read_seed creates a new file when absent. Verification must be read-only.
    saved = read(root / "seed.json")
    require(set(saved) == {"seed"})
    pairs = evaluate.compare(cases, left, right, rubric)
    keys = joint.presentations(root / "private-keys.jsonl")
    for reverse, key in zip((False, True), keys, strict=True):
        _, rebuilt = blind.packet(pairs, saved["seed"], reverse)
        require(key == rebuilt)


def verify(cases, left, right, prose, fidelity):
    """Validate both saved directions against the supplied inputs and return only joint counts."""
    try:
        inputs, first, second = map(_rows, (cases, left, right))
        for case in inputs:
            validate(case)
        # Check the per-case status, changed count, paragraph layout and original input digest.
        versions(inputs, [first, second])
        _verify_rubric(prose, "prose", inputs, first, second)
        _verify_rubric(fidelity, "fidelity", inputs, first, second)
        return joint.report(prose, fidelity, len(inputs))
    except INVALID:
        raise ValueError("Invalid inputs or mismatched paired reviews") from None


def main():
    parser = joint.Parser(prog="verify.py", description=__doc__)
    for name in ("cases", "left", "right", "prose", "fidelity"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        print(compact(verify(**vars(args))))
    except ValueError:
        parser.error("Invalid inputs or mismatched paired reviews")


if __name__ == "__main__":
    main()
