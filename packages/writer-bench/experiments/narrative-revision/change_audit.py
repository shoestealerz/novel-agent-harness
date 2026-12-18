"""Audit the change from one completed English proposal to another against Chinese."""
import argparse
from pathlib import Path

import bootstrap
import edit
import fidelity
from context_window import context
from finish import _layout
from inference import InferenceError, _check, run_model
from protocol import compact, digest, load, match, options, private_dir, save
from reader import versions


def rebase(cases, left, right, chapters=None):
    """Return complete cases, proposals and original bindings in the supplied case order."""
    if not cases:
        raise ValueError("Expected cases")
    ordered = []
    for rows in (left, right):
        versions(cases, [rows])
        ordered.append(match(cases, rows))
    index = {}
    if chapters is not None:
        for chapter in chapters:
            n = chapter["chapter"]
            if type(n) is not int or n <= 0 or n in index:
                raise ValueError("Expected unique positive chapter numbers")
            index[n] = chapter

    originals, proposals, bindings = [], [], []
    for case, before, after in zip(cases, *ordered, strict=True):
        edit.validate(case)
        if any(type(n) is not int or n < 1 for n in
               (case["chapter"], case["start"], case["zh_start"], *case["zh_focus"])):
            raise ValueError("Invalid passage coordinates")
        for row in (before, after):
            if row["status"] not in ("edited", "unchanged") or any(
                not _layout(a, b) for a, b in zip(case["english"], row["english"], strict=True)
            ):
                raise ValueError("Expected complete proposals with intact paragraph layout")

        original = dict(case, english=before["english"])
        chapter_hash = None
        if chapters is not None:
            chapter = index.get(case["chapter"])
            if chapter is None:
                raise ValueError("Missing full chapter")
            # Validate the supplied case against its unedited source before substituting the incumbent.
            context(case, chapter, budget=0)
            start = case["start"] - 1
            end = start + len(case["english"])
            en = chapter["english"]
            if (len(case["before"]) > start or case["before"] != en[start - len(case["before"]):start]
                    or case["after"] != en[end:end + len(case["after"])]):
                raise ValueError("Mismatched English context")
            original.update(chinese=chapter["chinese"], zh_start=1)
            chapter_hash = digest(chapter)
        proposal = edit.render(original, after, after["method"])
        if proposal["status"] == "invalid":
            raise ValueError("Invalid revision layout")
        originals.append(original)
        proposals.append(proposal)
        bindings.append({
            "id": case["id"], "case": digest(case), "left": digest(before), "right": digest(after),
            "chapter": chapter_hash, "input": digest(original), "proposal": digest(proposal),
            "identical": before["english"] == after["english"],
        })
    return originals, proposals, bindings


def run(args, runner=None):
    chapters = load(args.chapters) if args.chapters is not None else None
    batch = args.batch if args.batch is not None else (1 if chapters is not None else 5)
    if not 1 <= batch <= 5 or args.workers < 1 or not 0 <= args.retry_failed <= 4:
        raise ValueError("Invalid audit settings")
    cases, proposals, bindings = rebase(load(args.cases), load(args.left), load(args.right), chapters)
    root = private_dir(args.out)
    for name in ("screen", "verify"):
        if (root / name).is_symlink() or (root / name / "calls").is_symlink():
            raise ValueError("Linked audit stage")
    save(root / "bindings.jsonl", bindings)
    save(root / "cases.jsonl", cases)
    save(root / "proposals.jsonl", proposals)
    rows, changed, revisions = [], [], []
    for case, proposal, binding in zip(cases, proposals, bindings, strict=True):
        if binding["identical"]:
            rows.append({"id": case["id"], "input": binding["input"], "proposal": binding["proposal"],
                         "status": "identical", "issues": []})
        else:
            changed.append(case)
            revisions.append(proposal)

    def call(prompt, schema, out, **kwargs):
        if runner is None:
            complete = (out.parent.parent / "usage.json", root / "audit.jsonl", root / "summary.json")
            if any(p.exists() for p in complete) and not (out / "receipt.json").is_file():
                raise InferenceError("Missing receipt under a completed audit")
        result = (runner or run_model)(prompt, schema, out, **kwargs)
        _check(schema, result["answer"])
        return result

    if changed:
        stage = argparse.Namespace(**{**vars(args), "out": root, "batch": batch})
        audited, _ = fidelity.process(changed, revisions, stage, call)
        rows.extend(audited)
    rows = match(cases, rows)
    summary = {
        **fidelity.summarize(rows), "identical": len(cases) - len(changed), "changed": len(changed),
        "changed_paragraphs": sum(row["changed"] for row in revisions),
    }
    save(root / "audit.jsonl", rows)
    save(root / "summary.json", [summary])
    return rows, summary


def main():
    cli = options(argparse.ArgumentParser(description=__doc__))
    for name in ("cases", "left", "right"):
        cli.add_argument("--" + name, type=Path, required=True)
    cli.add_argument("--chapters", type=Path)
    cli.add_argument("--batch", type=int)
    args = cli.parse_args()
    try:
        _, summary = run(args)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError, IndexError, AttributeError):
        cli.error("Check the private cases, chapter evidence, proposal versions and audit receipts")
    print(compact(summary))


if __name__ == "__main__":
    main()
