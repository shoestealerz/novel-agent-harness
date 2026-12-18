"""Prepare a bilingual reading copy. Online runs send text to paid remote inference."""
import argparse
from contextlib import nullcontext
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory

import bootstrap
import audit_proof
import baseline
import change_audit
import chapter
import coverage_map
import desk
import evidence
import fidelity
import intake
import pipeline
from protocol import compact, digest, private_dir, save
import review_data
import supplement
import verify


MODEL = "gpt-6.3-astra"
ASSETS = {
    "desk.html": "ed0abb8f95392df4716ba918e51cf284b44f189bd509d7e673ffe60898391b5e",
    "desk.js": "4fceb08ead17e7c574d434a3f3907f4a59d6fa2f69ee819904dccd9ae2794419",
    "desk.css": "05624f79e38e90208f7b3ed947c15efb57a0e6458528cce13a136ea1d960312a",
}
OUTPUTS = ("proposed.txt", "review.html")


class WorkflowError(RuntimeError):
    """Safe guidance for this command."""


def _require(ok):
    if not ok:
        raise WorkflowError("Check private files, matching inputs and complete records. Keep the original run.")


def _hash(path):
    return sha256(path.read_bytes()).hexdigest()


def _assets():
    for name, expected in ASSETS.items():
        path = desk.ROOT / name
        info = path.lstat()
        if not (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and _hash(path) == expected):
            raise WorkflowError("Restore the original reading desk assets before continuing.")


def _path(path):
    path = path.expanduser().absolute()
    for item in (path, *path.parents):
        # macOS exposes its system temporary directories through these aliases.
        if item.is_symlink():
            _require(sys.platform == "darwin" and str(item) in ("/tmp", "/var")
                     and item.resolve() == Path("/private") / item.name and item != path)
    return path.resolve()


def _tree(root):
    intake.check_tree(root)
    for path in root.rglob("*"):
        evidence._secure(path, directory=path.is_dir())


def _options(args, out, **extra):
    return argparse.Namespace(out=out, workers=args.workers, retry_failed=args.retry_failed,
                              model=MODEL, effort="high", **extra)


def _checks(method, audit, coverage):
    names = []
    if audit:
        names.append("audit")
        if method != "fourth":
            names.append("change")
    if coverage:
        names.extend(("coverage", "supplement"))
    return names


def _label(method, audit, coverage):
    return method + ("-audit" if audit else "") + ("-coverage" if coverage else "")


def _binding(root, method, names):
    return {
        "version": 1, "method": method, "intake": _hash(root / "intake.json"),
        "alignment": digest(pipeline._files(root / "alignment")),
        "pipeline": _hash(root / "pipeline" / (method + ".json")),
        "checks": {name: digest(pipeline._files(root / "checks" / method / name)) for name in names},
    }


def _exports(root):
    folder = root / "exports"
    if not folder.exists():
        return
    choices = {_label(m, a, c): (m, _checks(m, a, c))
               for m in pipeline.METHODS for a in (False, True) for c in (False, True)}
    for path in folder.iterdir():
        _require(path.name in choices and path.is_dir())
        files = {f.name for f in path.iterdir()}
        if not files:
            continue
        _require(files <= {*OUTPUTS, "manifest.json"})
        # The manifest precedes publication so an interruption between the two
        # immutable links can be resumed without trusting a foreign export.
        record = evidence._record(path / "manifest.json")
        _require(record["binding"] == _binding(root, *choices[path.name]))
        for name in files.intersection(OUTPUTS):
            _require(record[name] == _hash(path / name))


def _offline_ready(args):
    root = args.out
    checks = root / "checks" / args.method
    needs = [("alignment", root / "cases.jsonl")]
    needs.extend((name, root / name / "proposals.jsonl") for name in pipeline.plan(args.method))
    needs.extend((name, checks / name / "summary.json")
                 for name in _checks(args.method, args.audit, args.coverage))
    for stage, path in needs:
        if not path.is_file():
            raise WorkflowError(f"Offline replay needs a completed {stage} stage. "
                                "Restore its original records or choose a completed recipe and checks.")


def _alignment(args, chapters, hashes):
    root = args.out
    folder = root / "alignment"
    if not (root / "cases.jsonl").exists():
        _require(not args.offline and not any((root / name).exists()
                                              for name in ("original", "pipeline", "checks", "exports")))
        _, cases = intake.prepare(args)
    else:
        # Reconstruct the complete alignment in isolation, even on an online
        # resume. intake.prepare can otherwise start an unfinished alignment.
        _require(evidence._record(root / "intake.json") == dict(version=1, **hashes, model=MODEL, effort="high"))
        _require(verify._rows(root / "chapters.jsonl") == chapters)
        cost, _, _ = evidence._stage(folder, {})
        _require(not cost["incomplete_stages"])
        with TemporaryDirectory() as tmp:
            scratch = Path(tmp).resolve()
            options = _options(args, scratch)
            options.retry_failed = 4

            def replay(prompt, schema, out, **kwargs):
                return audit_proof._offline(root, {"alignment"}, prompt, schema, out, **kwargs)

            cases = intake.align(chapters[-1], scratch, options, replay)
            for name in ("plan.json", "usage.json", "response.json", "coverage.json", "review.html"):
                _require(_hash(folder / name) == _hash(scratch / "alignment" / name))
            _require(digest(cases) == digest(verify._rows(root / "cases.jsonl")))
    _require(intake.inputs(args)[1] == hashes)
    return cases


def _check(args, name, folder, cases, proposals, control, candidate):
    """Regenerate completed checks in isolation. Only new work can invoke the runner."""
    replay = (folder / "summary.json").exists()
    if args.offline and not replay:
        raise WorkflowError("A requested check is incomplete. Restore its receipts or omit the check.")
    with TemporaryDirectory() if replay else nullcontext(folder) as target:
        options = _options(args, Path(target).resolve())
        if replay:
            options.retry_failed = 4
        options.chapters = args.out / "chapters.jsonl"
        options.cases = args.out / "cases.jsonl"
        options.proposals = candidate

        def call(prompt, schema, out, **kwargs):
            phase = out.parent.parent
            if (replay or (phase / "usage.json").exists() or (out / "receipt.json").exists()
                    or any((folder / f).exists() for f in ("audit.jsonl", "coverage.jsonl", "suggestions.jsonl"))):
                return audit_proof._offline(folder, {phase.name}, prompt, schema, out, **kwargs)
            return baseline.resume(prompt, schema, out, **kwargs)

        if name == "audit":
            options.batch = 5
            rows, summary = fidelity.process(cases, proposals, options, call)
            save(options.out / "audit.jsonl", rows)
            save(options.out / "summary.json", [summary])
        elif name == "change":
            options.batch, options.left, options.right = 1, control, candidate
            _, summary = change_audit.run(options, call)
        elif name == "coverage":
            _, summary = coverage_map.run(options, call)
        else:
            options.coverage = folder.parent / "coverage"
            summary = supplement.run(options, call)
        if replay:
            _require(pipeline._files(folder, receipts=False) == pipeline._files(options.out, receipts=False))
        return summary


def _publish(args, cases, proposals, data, hashes, names):
    root = args.out
    label = _label(args.method, args.audit, args.coverage)
    folder = private_dir(root / "exports") / label
    # The plain-text writer addresses one chapter as chapter 1. review_data
    # already verified the actual chapter number and every original binding.
    local = [dict(case, chapter=1) for case in cases]
    bound = [dict(row, input=digest(case)) for case, row in zip(local, proposals, strict=True)]
    _assets()
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        chapter.write_copy(args.input, local, bound, stage / OUTPUTS[0])
        desk.publish(stage / OUTPUTS[1], data)
        _assets()
        _require(intake.inputs(args)[1] == hashes)
        record = dict(binding=_binding(root, args.method, names))
        record.update({name: _hash(stage / name) for name in OUTPUTS})
        private_dir(folder)
        save(folder / "manifest.json", [record])
        for name in OUTPUTS:
            try:
                os.link(stage / name, folder / name)
            except FileExistsError:
                evidence._secure(folder / name)
                _require(_hash(folder / name) == record[name])
    return [str((folder / name).relative_to(root)) for name in OUTPUTS]


def _finish(args, cases, proposals, hashes, previous):
    root = args.out
    _tree(root)
    _exports(root)
    _require(intake.inputs(args)[1] == hashes)
    control = root / "fourth/proposals.jsonl"
    candidate = root / args.method / "proposals.jsonl"
    names = _checks(args.method, args.audit, args.coverage)
    paths, totals = {}, {}
    if names:
        base = root / "checks" / args.method
        if not args.offline:
            private_dir(root / "checks")
            private_dir(base)
        for name in names:
            paths[name] = base / name
            try:
                totals[name] = _check(args, name, paths[name], cases, proposals, control, candidate)
            except evidence.UNSAFE:
                raise WorkflowError(f"The {name} check stopped. Restore any missing records and keep failed "
                                    "calls before using --retry-failed.") from None
    data = review_data.build(args.input, root / "chapters.jsonl", root / "cases.jsonl", control, candidate, **paths)
    _require(data["method"] == args.method and digest(proposals) == digest(verify._rows(candidate)))
    usage = evidence.inventory(root)
    counts = evidence._record(root / "alignment/coverage.json")["counts"]
    _require(set(counts) == {"windows", "english_paragraphs", "chinese_paragraphs", "partial_alignments",
                             "duplicated", "uncovered", "rejected"} and all(type(n) is int for n in counts.values()))
    proof, review = _publish(args, cases, proposals, data, hashes, names)
    audit = totals.get("audit", {})
    change = totals.get("change", {})
    coverage = totals.get("coverage", {})
    missing = totals.get("supplement", {})
    return dict(
        proof=proof, review=review, **counts,
        **{key: usage[key] for key in ("calls", "retries", "failed_attempts", "unknown_usage", "input_tokens",
                                      "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "seconds")},
        prior_calls=previous, new_calls=usage["calls"] - previous,
        changed=sum(row["changed"] for row in proposals), flags=len(data["flags"]),
        withheld=sum(len(row.get("withheld", [])) for row in proposals),
        audit=int(args.audit), change=int("change" in names), coverage=int(args.coverage),
        unresolved=audit.get("unresolved", 0) + change.get("unresolved", 0),
        introduced=audit.get("confirmed_material_introduced", 0),
        change_introduced=change.get("confirmed_material_introduced", 0),
        omitted=coverage.get("omitted", 0), uncertain=coverage.get("uncertain", 0),
        partial=coverage.get("partial", 0), proposed=missing.get("proposed", 0),
        withheld_supplements=missing.get("withheld", 0),
    )


def process(args):
    """Return aggregate counts and two relative names. Leave supplied files untouched."""
    try:
        _require(args.method in pipeline.METHODS and type(args.workers) is int and args.workers > 0
                 and type(args.retry_failed) is int and 0 <= args.retry_failed <= 4
                 and all(type(v) is bool for v in (args.offline, args.audit, args.coverage)))
        _assets()
        root = _path(args.out)
        if args.offline and not root.is_dir():
            raise WorkflowError("Offline replay requires an existing private run.")
        files = {}
        for name in ("input", "source", "previous_input", "previous_source"):
            value = getattr(args, name, None)
            files[name] = None if value is None else _path(value)
            if value is not None:
                path = files[name]
                info = path.lstat()
                _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and root not in path.parents)
                evidence._outside(path)
        args = _options(args, root, **files, method=args.method, offline=args.offline,
                        audit=args.audit, coverage=args.coverage)
        chapters, hashes = intake.inputs(args)
        private_dir(root)
        _tree(root)
        if args.offline:
            _offline_ready(args)
        _exports(root)
        previous = sum(1 for _ in root.rglob("receipt.json"))
        cases = _alignment(args, chapters, hashes)
        options = _options(args, root, cases=root / "cases.jsonl", chapters=root / "chapters.jsonl",
                           method=args.method, offline=args.offline)
        try:
            proposals = pipeline.run(options)
        except pipeline.PipelineError:
            raise WorkflowError("Editing stopped. Check the recipe's earlier proposals and call receipts. "
                                "Keep failed attempts and use --retry-failed for recorded failures.") from None
        # Intake and pipeline own their locks. Serialize only checks and publication here.
        fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            return _finish(args, cases, proposals, hashes, previous)
        finally:
            os.close(fd)
    except WorkflowError:
        raise
    except intake.IntakeError as exc:
        raise WorkflowError(str(exc)) from None
    except evidence.UNSAFE:
        raise WorkflowError("Check inputs, permissions and saved receipts. Preserve failed attempts before retrying.") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check the chapter flags, method and private output directory.")


def parser():
    cli = Parser(prog="narrative", allow_abbrev=False, description=__doc__)
    cli.add_argument("--input", required=True, type=Path, help="English chapter in UTF-8")
    cli.add_argument("--source", required=True, type=Path, help="Chinese chapter in UTF-8")
    cli.add_argument("--previous-input", type=Path, help="Preceding English chapter")
    cli.add_argument("--previous-source", type=Path, help="Preceding Chinese chapter")
    cli.add_argument("--method", required=True, choices=pipeline.METHODS, help="Editorial recipe")
    cli.add_argument("--out", required=True, type=Path, help="Private directory outside Git")
    cli.add_argument("--workers", type=int, default=3, help="Concurrent requests per stage (default 3)")
    cli.add_argument("--retry-failed", type=int, default=0, help="Allow 0–4 retries of recorded failures")
    cli.add_argument("--offline", action="store_true", help="Use existing receipts only, with no remote calls")
    cli.add_argument("--audit", action="store_true", help="Check meaning against the original and fourth")
    cli.add_argument("--coverage", action="store_true", help="Check the whole Chinese chapter and suggest omissions")
    return cli


def main():
    cli = parser()
    args = cli.parse_args()
    if not args.offline:
        print("Online mode sends manuscript text to GPT-6.3 Astra and may incur charges.", file=sys.stderr, flush=True)
    try:
        print(compact(process(args)))
    except WorkflowError as error:
        cli.exit(2, f"narrative: {error}\n")


if __name__ == "__main__":
    main()
