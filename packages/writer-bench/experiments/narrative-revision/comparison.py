"""Reconstruct preference, length, and source tradeoffs for matched translations."""
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
import re

import bootstrap
import evidence
import joint
from accounting import require
from protocol import compact, match
from verify import _rows

OUTCOMES = ("right", "left", "tie", "identical", "disagreement", "abstain")
DIRECTION = ("longer", "shorter", "equal")
CONFIDENCE = ("clear", "partial")


def _counts(ids, votes):
    tally = Counter(votes[i] for i in ids)
    require(set(tally).issubset(OUTCOMES))
    return {k: tally[k] for k in OUTCOMES}


def _matrix(first, second):
    require(first.keys() == second.keys())
    table = {side: dict.fromkeys(OUTCOMES, 0) for side in OUTCOMES}
    for k, a in first.items():
        b = second[k]
        require((a == "identical") == (b == "identical"))
        table[a][b] += 1
    return dict(table=table, both_win=table["right"]["right"], both_lose=table["left"]["left"],
                opposed=table["left"]["right"] + table["right"]["left"])


def _detail(cases, left, right):
    counts = Counter()
    metadata = {}
    for case, a, b in zip(cases, left, right, strict=True):
        first, second = a["english"], b["english"]
        n, m = (sum(len(p.split()) for p in group) for group in (first, second))
        changed = sum(x != y for x, y in zip(first, second, strict=True))
        shared = sum(block.size for a, b in zip(first, second, strict=True)
                     for block in SequenceMatcher(None, a.split(), b.split(), autojunk=False).get_matching_blocks())
        counts.update(dict(removed_words=n - shared, inserted_words=m - shared, paragraphs=len(first),
                           changed_paragraphs=changed, changed_passages=int(changed > 0),
                           left_words=n, right_words=m, absolute_word_count_difference=abs(m - n)))
        coverage = case["alignment"]["confidence"]
        require(coverage in CONFIDENCE)
        metadata[case["id"]] = (case["chapter"], DIRECTION[0 if m > n else 1 if n > m else 2], coverage)
    return dict(counts), metadata


def _strata(votes, meta):
    require(meta.keys() == votes.keys())
    chapter = defaultdict(int)
    for i, outcome in votes.items():
        chapter[meta[i][0]] += {"left": -1, "right": 1}.get(outcome, 0)
    result = dict(positive=sum(n > 0 for n in chapter.values()), zero=sum(n == 0 for n in chapter.values()),
                  negative=sum(n < 0 for n in chapter.values()))
    return {
        "chapter_net_sign": result,
        "length": {k: _counts([i for i in meta if meta[i][1] == k], votes) for k in DIRECTION},
        "alignment": {k: _counts([i for i in meta if meta[i][2] == k], votes) for k in CONFIDENCE},
    }


def _review(root, suffix, paths, meta):
    folders = {r: root / (r + suffix) for r in ("prose", "fidelity")}
    report = evidence.pair(*paths, **folders)
    votes, settings = {}, set()
    for axis, folder in folders.items():
        votes[axis] = joint.assessment(folder, axis)[3]["outcomes"]
        report[axis].update(_strata(votes[axis], meta))
        if report[axis]["counts"]["identical"] != report["n"]:
            plan = evidence._record(folder / "plan.json")
            settings.add((plan["model"], plan["effort"]))
    require(len(settings) <= 1)
    report["cross_rubric"] = _matrix(votes["prose"], votes["fidelity"])
    return report, votes, next(iter(settings), None)


def compare(cases, left, right, primary, secondary=None):
    """Report fixed aggregates only. A positive net always favors the supplied right side."""
    try:
        paths = tuple(map(Path, (cases, left, right)))
        inputs, first, second = map(_rows, paths)
        names = [rows[0]["method"] for rows in (first, second)]
        require(all(re.fullmatch(r"[a-z]+", name) for name in names) and names[0] != names[1])
        suffix = "-" + "-".join(names)
        changes, meta = _detail(inputs, match(inputs, first), match(inputs, second))
        initial, votes, model = _review(Path(primary), suffix, paths, meta)
        result = {"changes": changes, "primary": initial}
        if secondary is not None:
            require(not Path(primary).samefile(secondary))
            other, new_votes, other_model = _review(Path(secondary), suffix, paths, meta)
            if changes["changed_passages"]:
                require(model and other_model and model[0] != other_model[0])
            result.update(secondary=other, agreement={
                axis: _matrix(votes[axis], new_votes[axis]) for axis in votes
            })
        return result
    except evidence.UNSAFE:
        raise ValueError("Inconsistent editions or reviewer evidence") from None


if __name__ == "__main__":
    cli = evidence.Parser(description=__doc__, prog="comparison.py")
    for flag in ("cases", "left", "right", "primary", "secondary"):
        cli.add_argument("--" + flag, type=Path, required=flag != "secondary")
    try:
        print(compact(compare(**vars(cli.parse_args()))))
    except ValueError:
        cli.error("")
