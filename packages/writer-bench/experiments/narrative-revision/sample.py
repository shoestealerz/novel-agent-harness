"""Select complete pairs of source-verified windows before editing."""
import argparse
from collections import Counter
from itertools import islice
from pathlib import Path

import bootstrap
from cases import SCHEMA, align, job, pick
from inference import InferenceError, _check, run_model
from protocol import compact, digest, load, match, options, private_dir, save, trials

SPLITS = {
    "development": (41, 74, 12),
    "qualification": (76, 109, 12),
    "confirmation": (112, 195, 32),
}


class InsufficientSample(ValueError):
    """All eligible chapters have been tried and the target was not met."""


def run(chapters, args, runner=None):
    index = validate(chapters, args)
    root = private_dir(args.out)
    save(root / "sample.json", [{
        "split": args.split, "start": args.start, "end": args.end, "count": args.count,
        "model": args.model, "effort": args.effort,
        "chapters_sha256": digest([index[n] for n in sorted(index)]),
    }])
    if (root / "blocks").is_symlink():
        raise ValueError("Symlink in block path")
    blocks = private_dir(root / "blocks")
    selection, cases = [], []
    eligible = candidates(index, args, selection)
    block = 0
    while len(cases) < 2 * args.count:
        # Request only as many viable chapters as remain to be filled.
        needed = args.count - len(cases) // 2
        pending = list(islice(eligible, needed))
        if not pending:
            break

        path = blocks / f"{block:04d}"
        if path.is_symlink() or (path / "calls").is_symlink():
            raise ValueError("Symlink in block path")
        stage = argparse.Namespace(out=path, model=args.model, effort=args.effort,
                                   workers=args.workers, retry_failed=args.retry_failed)
        jobs = [job(row["chinese"], focuses) for row, focuses, _ in pending]
        answers = trials(stage, jobs, runner or resume)
        for request, ((row, focuses, item), answer) in enumerate(zip(pending, answers, strict=True)):
            item.update(block=block, request=request)
            cases.extend(verified(row["chinese"], focuses, answer, item))
        block += 1

    save(root / "selection.jsonl", selection)
    excluded = Counter(item["status"] for item in selection if item["status"] != "selected")
    print(compact({"examined": len(selection), "chapters": len(cases) // 2, "cases": len(cases),
                   "partial": sum(c["alignment"]["confidence"] == "partial" for c in cases),
                   "exclusions": dict(excluded)}))
    if len(cases) != 2 * args.count:
        raise InsufficientSample("Range exhausted before reaching the target. Inspect the private selection.")
    save(root / "cases.jsonl", cases)
    return cases


def validate(chapters, args):
    if any(type(n) is not int or n < 1 for n in (args.start, args.end, args.count, args.workers)):
        raise ValueError("Expected positive chapter numbers, count and workers")
    if args.start > args.end or not 0 <= args.retry_failed <= 4:
        raise ValueError("Invalid range or retry limit")
    if args.split != "custom":
        if args.split not in SPLITS:
            raise ValueError("Unknown split")
        first, last, target = SPLITS[args.split]
        if not first <= args.start <= args.end <= last or args.count > target:
            raise ValueError("Outside registered sample")
    index = {}
    for row in chapters:
        number = row.get("chapter") if isinstance(row, dict) else None
        if type(number) is not int or number < 1 or number in index:
            raise ValueError("Expected unique positive chapter numbers")
        for field in ("english", "chinese"):
            lines = row.get(field)
            if not isinstance(lines, list) or not lines or any(not isinstance(s, str) or not s.strip() for s in lines):
                raise ValueError("Invalid paragraph array")
        index[number] = row
    return index


def candidates(index, args, selection):
    excluded = set() if args.split == "custom" else {51}
    for number in range(args.start, args.end + 1):
        item = {"split": args.split, "chapter": number}
        selection.append(item)
        if number in excluded:
            item["status"] = "excluded"
        elif number not in index:
            item["status"] = "missing"
        elif number - 1 in excluded or number - 1 not in index:
            item["status"] = "missing_previous"
        else:
            row = index[number]
            try:
                focuses = pick(row)
            except ValueError:
                item["status"] = "no_windows"
                continue
            yield row, focuses, item


def verified(source, focuses, answer, item):
    # Schema or ID failures stop the run. Unsupported cues and uncertainty are
    # evidence about a chapter and exclude both windows, even if only one fails.
    _check(SCHEMA, answer)
    records = match(focuses, answer["matches"])
    cases = []
    for focus, record in zip(focuses, records, strict=True):
        try:
            cases.append(align(focus, source, record, []))
        except ValueError:
            continue
    item["partial"] = sum(r["confidence"] == "partial" for r in records)
    item["uncertain"] = sum(r["confidence"] == "uncertain" for r in records)
    item["unverified"] = len(records) - len(cases)
    if item["uncertain"] or item["unverified"]:
        item["status"] = "uncertain" if item["uncertain"] else "unverified"
        return []
    item["status"] = "selected"
    return cases


def resume(prompt, schema, out, **kwargs):
    block = out.parent.parent
    root = block.parent.parent
    if any(path.exists() for path in (block / "usage.json", root / "selection.jsonl", root / "cases.jsonl")):
        if not (out / "receipt.json").is_file():
            raise InferenceError("Missing receipt under a completed block")
    return run_model(prompt, schema, out, **kwargs)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--chapters", type=Path, required=True)
    for name in ("start", "end", "count"):
        parser.add_argument("--" + name, type=int, required=True)
    parser.add_argument("--split", choices=(*SPLITS, "custom"), required=True)
    args = parser.parse_args()
    try:
        chapters = load(args.chapters) if args.chapters.stat().st_size else []
        run(chapters, args)
    except InsufficientSample as error:
        parser.error(str(error))
    except (OSError, ValueError, RuntimeError):
        parser.error("Check the split, private input, plans and receipts before resuming")


if __name__ == "__main__":
    main()
