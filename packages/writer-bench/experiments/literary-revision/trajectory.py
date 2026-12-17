"""Count exact paragraph changes across an ordered series of saved proposals."""
import argparse
from pathlib import Path

from accounting import INVALID, require
from edit import validate
from finish import _layout
from protocol import compact
from reader import versions
from verify import _rows


def trajectory(cases, proposals):
    """Return one numeric record per step, including returns to the original in reversions."""
    try:
        require(cases and proposals)
        for case in cases:
            validate(case)
        original = [line for case in cases for line in case["english"]]
        require(all(_layout(line, line) for line in original))
        prior = original
        seen = [{line} for line in original]
        results = []
        for step, rows in enumerate(proposals, 1):
            # Check each stage separately. Successive invocations can share a method name.
            ordered, = versions(cases, [rows]).values()
            require(all(row["status"] in ("edited", "unchanged") for row in ordered.values()))
            current = [line for case in cases for line in ordered[case["id"]]["english"]]
            changed = first = reversions = restored = retained = net = 0
            for base, old, new, history in zip(original, prior, current, seen, strict=True):
                require(_layout(base, new))
                net += new != base
                if new == old:
                    retained += new != base
                    continue
                changed += 1
                first += len(history) == 1
                reversions += new in history
                restored += new == base
                history.add(new)
            results.append({
                "step": step, "passages": len(cases), "paragraphs": len(original),
                "changed": changed, "unchanged": len(original) - changed,
                "first_edits": first, "re_edits": changed - first,
                "reversions": reversions, "reversions_to_original": restored,
                "retained": retained, "net_changed": net,
            })
            prior = current
        return results
    except INVALID:
        raise ValueError("Invalid cases or proposal sequence") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse can otherwise include private arguments and paths.
        super().error("Expected matching cases and chronological proposal files")


def main():
    parser = Parser(prog="trajectory.py", description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--proposals", type=Path, action="append", required=True)
    args = parser.parse_args()
    try:
        print(compact(trajectory(_rows(args.cases), [_rows(path) for path in args.proposals])))
    except INVALID:
        parser.error("Invalid trajectory")


if __name__ == "__main__":
    main()
