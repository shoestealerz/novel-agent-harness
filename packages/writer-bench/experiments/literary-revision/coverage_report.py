"""Count final changed paragraphs with a literal Chinese cue in the line edit."""
import argparse
from pathlib import Path

from accounting import INVALID, require
from edit import validate
from finish import _layout
from protocol import compact
from reader import versions
from verify import _rows


def coverage(cases, direct, line):
    """Count distinct chapter-local positions. A matching cue does not prove fidelity."""
    try:
        require(cases and direct and line)
        require(direct[0]["method"] == "direct" and line[0]["method"] == "line")
        aligned = versions(cases, [direct, line])
        readings = {}
        supported = set()
        for case in cases:
            chapter, start = case["chapter"], case["start"]
            first, last = case["zh_focus"]
            base = case["zh_start"]
            require(all(type(n) is int and n > 0 for n in (chapter, start, first, last, base)))
            validate(case)
            focus = case["chinese"][first - base:last - base + 1]
            draft = aligned["direct"][case["id"]]
            final = aligned["line"][case["id"]]
            require(all(row["status"] in ("edited", "unchanged") for row in (draft, final)))
            lines = zip(case["english"], draft["english"], final["english"], strict=True)
            for n, texts in enumerate(lines, start):
                require(all(_layout(texts[0], text) for text in texts))
                # Never pool conflicting readings from overlapping windows.
                require(readings.setdefault((chapter, n), texts) == texts)

            entries = final.get("evidence", [])
            require(isinstance(entries, list))
            for entry in entries:
                n, cue = entry["paragraph"], entry["cue"]
                require(type(n) is int and start <= n < start + len(case["english"]))
                require(isinstance(cue, str))
                if any(c.isalnum() for c in cue) and any(cue in text for text in focus):
                    supported.add((chapter, n))

        changed = {pos for pos, (original, _, final) in readings.items() if final != original}
        inherited = sum(readings[pos][1] == readings[pos][2] for pos in changed)
        return {
            "paragraphs": len(readings), "changed": len(changed),
            "inherited": inherited, "line_edited": len(changed) - inherited,
            "with_evidence": len(changed & supported), "without_evidence": len(changed - supported),
        }
    except INVALID:
        raise ValueError("Invalid aligned cases or editing stages") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Expected matching cases, direct and line proposals")


def main():
    parser = Parser(prog="coverage_report.py", description=__doc__)
    for name in ("cases", "direct", "line"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        print(compact(coverage(_rows(args.cases), _rows(args.direct), _rows(args.line))))
    except INVALID:
        parser.error("Invalid coverage inputs")


if __name__ == "__main__":
    main()
