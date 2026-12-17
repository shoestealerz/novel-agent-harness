"""Prepare private controls for reversed reading and source-error detection."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from edit import render
from protocol import digest, keyed, load, private_dir, save


def ratings(folder):
    path = folder / "pairs.jsonl"
    metadata = json.loads((folder / "key.json").read_bytes())
    if metadata["packet"] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError("Mismatched DITING inputs")
    raw = keyed(load(path))
    for entry in metadata["pairs"]:
        x, y = raw[entry["a"]], raw[entry["b"]]
        if (x["a"], x["b"]) != (y["b"], y["a"]) or x["a"] == x["b"]:
            raise ValueError("Expected a reversed pair")
        if not re.fullmatch("g[1-6]", entry["group"]):
            raise ValueError("Unknown source group")
        yield int(entry["group"][1:]), [x["a"]], [x["b"]], []


def contrasts(path):
    rows = load(path)
    keyed(rows)
    for r in rows:
        if not 1595 <= r["chapter"] <= 1630:
            raise ValueError("Use only the earlier development set")
        if (r["clean"] == r["changed"] or not r["cue"]
                or not any(r["cue"] in text for text in r["source"])):
            raise ValueError("Missing source contrast")
        yield r["chapter"], r["clean"], r["changed"], r["source"]


def assemble(pairs):
    cases, first, second = [], [], []
    for chapter, high, low, source in pairs:
        case = {"id": digest([chapter, high, low, source])[:16], "chapter": chapter, "start": 1,
                "before": [], "after": [], "chinese": source, "zh_start": 1, "zh_focus": [1, len(source)],
                "english": high, "terms": []}
        if not high or high == low:
            raise ValueError("Expected two distinct readings")
        a = render(case, {"english": high}, "reference")
        b = render(case, {"english": low}, "contrast")
        if b["status"] != "edited" or a["status"] != "unchanged":
            raise ValueError("Control does not preserve paragraph layout")
        cases.append(case)
        first.append(a)
        second.append(b)
    keyed(cases)
    if not cases:
        raise ValueError("Empty controls")
    return cases, first, second


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--diting", type=Path)
    which.add_argument("--grounding-key", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    inputs = ratings(args.diting) if args.diting else contrasts(args.grounding_key)
    cases, high, low = assemble(inputs)
    if len(cases) != (48 if args.diting else 36):
        raise ValueError("Unexpected control coverage")
    root = private_dir(args.out)
    save(root / "cases.jsonl", cases)
    for method, rows in [("reference", high), ("contrast", low)]:
        save(root / method / "proposals.jsonl", rows)
    print(len(cases), "controlled comparisons prepared")


if __name__ == "__main__":
    main()
