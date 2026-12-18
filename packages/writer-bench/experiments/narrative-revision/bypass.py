"""Reconstruct the English-only ablation from a verified private proofread run, entirely offline."""
import argparse
from contextlib import redirect_stdout
import fcntl
from io import StringIO
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

import bootstrap
from accounting import require
from anchored import contains
import baseline
import edit
import evidence
import finish
import pipeline
import proofread
from protocol import compact, digest, private_dir, save
import verify
import workshop


COUNTS = ("proposed", "discarded", "blocked", "mechanical", "applied", "bypass_only", "veto", "missing_evidence")


def _copy(args, root):
    """Keep even newly created pipeline receipts in the private scratch directory."""
    for path in (args.cases, args.chapters, args.run):
        evidence._outside(path)
        evidence._secure(path, directory=path == args.run)
    for name in ("cases.jsonl", "chapters.jsonl"):
        source = args.run / name
        if name == "cases.jsonl" or source.exists() or source.is_symlink():
            evidence._secure(source)
            shutil.copy2(source, root / name)
    for name in (*pipeline.plan("proofread"), "pipeline"):
        source = args.run / name
        if name == "pipeline" and not source.exists() and not source.is_symlink():
            continue
        evidence._secure(source, directory=True)
        for path in source.rglob("*"):
            evidence._secure(path, directory=path.is_dir())
        shutil.copytree(source, root / name, symlinks=True)


def _compose(case, draft, card, record, decisions, proof):
    """Repeat the exact English checks. Source decisions classify the result only."""
    require(case["id"] == record["id"] == decisions["id"] == draft["id"] == proof["id"])
    require(decisions["spans"] == digest(record) and decisions["proposal"] == digest(proof))
    proposed = record["proposed"]
    spans = [{k: item[k] for k in ("number", "before", "after")} for item in proposed]
    screened, rejected = proofread.screen(card, spans)
    require(not rejected and screened == proposed)
    protected = {p["number"]: p["expressions"] for p in card["preserve"]}
    lines = draft["english"].copy()
    expected = lines.copy()
    counts = dict.fromkeys(COUNTS, 0)
    counts.update(proposed=len(proposed), discarded=len(record["discarded"]))
    for span, decision in zip(proposed, decisions["decisions"], strict=True):
        n = span["number"]
        require(span["id"] == decision["id"] and n == decision["number"])
        old, new = lines[n - 1], span["text"]
        # Mirror finish.finish's non-source checks on the complete composed paragraph.
        if (not finish._layout(old, new) or any(not contains(new, term) for term in protected.get(n, []))
                or re.findall('[“”"]', old) != re.findall('[“”"]', new)):
            require(not decision["applied"])
            counts["blocked"] += 1
            continue
        lines[n - 1] = new
        counts["mechanical"] += 1
        if decision["applied"]:
            expected[n - 1] = new
            counts["applied"] += 1
        else:
            counts["bypass_only"] += 1
            counts["missing_evidence" if decision["accept"] else "veto"] += 1
    require(expected == proof["english"])
    return edit.render(case, {"english": lines}, "bypass"), counts


def _reconstruct(args, tmp):
    root = private_dir(tmp / "run")
    _copy(args, root)
    options = pipeline.parser().parse_args([
        "--cases", str(tmp / "cases"), "--chapters", str(tmp / "chapters"),
        "--method", "proofread", "--out", str(root), "--offline",
    ])
    shutil.copy2(args.cases, options.cases)
    shutil.copy2(args.chapters, options.chapters)
    with redirect_stdout(StringIO()):
        proofs = pipeline.run(options)
    manifest = evidence._record(root / "pipeline/proofread.json")
    cases = verify._rows(options.cases)
    options.draft = root / "reprise/proposals.jsonl"
    options.upstream, options.budget = "reprise", pipeline._settings("proofread")["budget"]
    drafts, cards = workshop.prepare(cases, options)
    inputs = verify._rows(root / "proofread/inputs.jsonl")
    records = verify._rows(root / "proofread/spans.jsonl")
    decisions = verify._rows(root / "proofread/decisions.jsonl")
    rows, bindings = [], []
    pairs = zip(cases, drafts, cards, inputs, records, decisions, proofs, strict=True)
    for case, draft, card, key, record, decision, proof in pairs:
        require(key["id"] == case["id"] and key["input"] == digest(case)
                and key["draft"] == digest(draft) and key["card"] == digest(card))
        row, counts = _compose(case, draft, card, record, decision, proof)
        rows.append(row)
        bindings.append(dict(id=case["id"], input=key["input"], source=key["source"],
                             pipeline=digest(manifest), reprise=key["draft"], spans=digest(record),
                             decisions=digest(decision), proofread=digest(proof), proposal=digest(row), **counts))
    return baseline.validated(cases, rows, "bypass"), bindings


def _publish(out, rows, bindings):
    folder = private_dir(out)
    fd = os.open(folder, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        evidence._secure(folder, directory=True)
        contents = {"bindings.jsonl": bindings, "proposals.jsonl": rows}
        # Verify both existing records before publishing either missing file.
        for name, data in contents.items():
            path = folder / name
            if path.exists() or path.is_symlink():
                evidence._secure(path)
                require(path.read_bytes() == "".join(compact(r) + "\n" for r in data).encode())
        for name, data in contents.items():
            save(folder / name, data)
    finally:
        os.close(fd)


def run(args):
    """Publish diagnostic proposals and return only aggregate counts."""
    try:
        require(not args.out.expanduser().is_symlink())
        out = args.out.expanduser().resolve()
        require(not out.is_relative_to(args.run.resolve()))
        for path in (args.cases, args.chapters, args.run):
            require(not path.resolve().is_relative_to(out))
        with TemporaryDirectory() as tmp:
            rows, bindings = _reconstruct(args, Path(tmp).resolve())
        _publish(out, rows, bindings)
        totals = {key: sum(b[key] for b in bindings) for key in COUNTS}
        passages = {key + "_passages": sum(b[key] > 0 for b in bindings)
                    for key in ("mechanical", "applied", "bypass_only")}
        return dict(n=len(rows), **totals, **passages)
    except evidence.UNSAFE:
        raise ValueError("Check private inputs, completed proofread records and a separate output directory.") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Expected private cases, chapters, an existing run and a separate output directory.")


def parser():
    cli = Parser(prog="bypass.py", description=__doc__, allow_abbrev=False)
    for name in ("cases", "chapters", "run", "out"):
        cli.add_argument("--" + name, type=Path, required=True)
    return cli


if __name__ == "__main__":
    cli = parser()
    try:
        print(compact(run(cli.parse_args())))
    except ValueError:
        cli.error("")
