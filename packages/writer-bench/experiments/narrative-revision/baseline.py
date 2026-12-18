"""Run or resume the six-stage bilingual editor used as the control."""
import argparse
from pathlib import Path

import bootstrap
import edit
import line
import reader
import refine
import repeat
from finish import _layout
from inference import InferenceError, run_model
from protocol import compact, load, options, private_dir, save

STAGES = (
    ("original", edit.process, None),
    ("direct", edit.process, None),
    ("line", line.process, "direct"),
    ("refine", refine.process, "line"),
    ("repeat", repeat.process, "refine"),
    ("third", repeat.process, "repeat"),
    ("fourth", repeat.process, "third"),
)


def resume(prompt, schema, out, **kwargs):
    stage = out.parent.parent
    if any((stage / name).exists() for name in ("usage.json", "proposals.jsonl")):
        if not (out / "receipt.json").is_file():
            raise InferenceError("Missing receipt under a completed stage")
    return run_model(prompt, schema, out, **kwargs)


def validated(cases, rows, method):
    mapped = reader.versions(cases, [rows])
    if set(mapped) != {method}:
        raise ValueError("Wrong editing stage")
    for case in cases:
        row = mapped[method][case["id"]]
        if row["status"] not in ("edited", "unchanged"):
            raise ValueError("Incomplete proposal")
        if any(not _layout(a, b) for a, b in zip(case["english"], row["english"], strict=True)):
            raise ValueError("Broken paragraph layout")
    return [mapped[method][case["id"]] for case in cases]


def run(cases, args, runner=None):
    if not cases or min(args.workers, args.batch) < 1 or args.retry_failed < 0:
        raise ValueError("Expected cases, positive batch and worker counts, and nonnegative retry limit")
    for case in cases:
        edit.validate(case)
    root = private_dir(args.out)
    save(root / "cases.jsonl", cases)
    for method, process, parent in STAGES:
        print(compact({"stage": method}), flush=True)
        stage = argparse.Namespace(out=root / method, method=method, model=args.model, effort=args.effort,
                                   workers=args.workers, batch=args.batch, retry_failed=args.retry_failed)
        if parent:
            setattr(stage, parent, root / parent / "proposals.jsonl")
        if stage.out.is_symlink():
            raise ValueError("Symlink in a stage path")
        rows = validated(cases, process(cases, stage, runner or resume), method)
        edit.publish(stage, rows)
    return rows


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    run(load(args.cases), args)


if __name__ == "__main__":
    main()
