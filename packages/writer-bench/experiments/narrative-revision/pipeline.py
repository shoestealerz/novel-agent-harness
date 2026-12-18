"""Run or verify a fixed editorial recipe on private, aligned bilingual passages."""
import argparse
from contextlib import nullcontext
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import bootstrap
import audit_proof
import baseline
from chapter_vote import chapters_for
from context_window import _validate_pair
import council
import edit
import evidence
import folio
import inflect
from inference import _check
import intake
import proofread
from protocol import digest, private_dir, save
import reprise
import sift
import temper
import verify
import witness


# Only these edges carry proposals into an editor. Judgment folders are never inputs.
CONTROL = tuple(name for name, _, _ in baseline.STAGES)
RECIPES = {
    "folio": (folio.process, 1, "xhigh", dict(draft="fourth")),
    "temper": (temper.process, 1, "max", dict(draft="fourth")),
    "reprise": (reprise.process, 1, "xhigh", dict(draft="folio", control="fourth")),
    "witness": (witness.process, 2, "high", dict(draft="folio", control="fourth")),
    "sift": (sift.process, 2, "high", dict(draft="fourth", alternative="reprise")),
    "council": (council.process, 1, "high", dict(draft="fourth", one="reprise", two="witness")),
    "proofread": (proofread.process, 1, "xhigh", dict(draft="reprise")),
    "inflect": (inflect.process, 1, "xhigh", dict(draft="witness", alternative="reprise")),
}
METHODS = ("fourth", *RECIPES)


class PipelineError(ValueError):
    """Safe operator guidance."""


def plan(method):
    """List every required stage once, starting with the original and six-stage control."""
    if method not in METHODS:
        raise PipelineError("Unknown editorial method.")
    stages = list(CONTROL)

    def visit(label):
        if label not in stages:
            for parent in RECIPES[label][3].values():
                visit(parent)
            stages.append(label)

    visit(method)
    return stages


def _inputs(cases, chapters):
    for chapter in chapters:
        _validate_pair(chapter)
    chapters_for(cases, chapters)
    index = {chapter["chapter"]: chapter["english"] for chapter in chapters}
    seen = set()
    for case in cases:
        en = index[case["chapter"]]
        start = case["start"] - 1
        stop = start + len(case["english"])
        before, after = case["before"], case["after"]
        proof = case["alignment"]
        if (len(before) > start or before != en[start - len(before):start] or after != en[stop:stop + len(after)]
                or proof.get("id", case["id"]) != case["id"]
                or not {"first", "last", "first_cue", "last_cue"} <= proof.keys()):
            raise PipelineError("Check the original neighbors and literal source boundaries.")
        if not isinstance(case["terms"], list) or any(
            not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(t, str) and t.strip() for t in pair)
            for pair in case["terms"]
        ):
            raise PipelineError("Check bilingual term pairs.")
        for n in range(start, stop):
            key = (case["chapter"], n)
            if key in seen:
                raise PipelineError("English windows overlap.")
            seen.add(key)


def _files(folder, *, receipts=True):
    """Fingerprint stage records, keeping private text out of pipeline receipts."""
    result = {}
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder)
        if path.is_dir() or path.suffix not in (".json", ".jsonl") or ("calls" in relative.parts and not receipts):
            continue
        evidence._secure(path)
        result[str(relative)] = sha256(path.read_bytes()).hexdigest()
    return result


def _settings(label):
    if label in CONTROL:
        i = CONTROL.index(label)
        return dict(method=label, batch=4, effort="high", inputs={"draft": CONTROL[i - 1]} if i else {})
    _, batch, effort, inputs = RECIPES[label]
    return dict(method=label, batch=batch, effort=effort, inputs=inputs, budget=3000)


def _existing(root, stages, cases, model):
    complete = set()
    for name in stages:
        folder = root / name
        if not folder.exists():
            continue
        evidence._secure(folder, directory=True)
        settings = _settings(name)
        if not set(settings["inputs"].values()) <= complete and any(folder.iterdir()):
            raise PipelineError("A saved stage is missing a prerequisite. Restore the original run.")
        records = _files(folder)
        phases = {Path(path).parent for path in records if Path(path).name == "usage.json"}
        if "proposals.jsonl" in records:
            baseline.validated(cases, verify._rows(folder / "proposals.jsonl"), name)
            if name in CONTROL[1:] and "plan.json" not in records:
                raise PipelineError("Missing control stage plan.")
            phases.update(Path(p).parent for p in records if Path(p).name == "plan.json")
            phases.update(p.parent.relative_to(folder) for p in folder.rglob("calls"))
            complete.add(name)
        for phase in phases:
            cost, stored, _ = evidence._stage(folder / phase, {})
            if cost["incomplete_stages"] or model != stored["model"] or settings["effort"] != stored["effort"]:
                raise PipelineError("A completed stage has incompatible settings or incomplete attempts.")
    # A later standalone result also proves that its dependencies were completed.
    # A different requested recipe must never silently remake a shared prerequisite.
    for name in (*CONTROL, *RECIPES):
        if (root / name / "proposals.jsonl").is_file():
            earlier = CONTROL[:CONTROL.index(name)] if name in CONTROL else plan(name)[:-1]
            if not set(stages).intersection(earlier) <= complete:
                raise PipelineError("A dependent result is missing an earlier stage.")
    return complete


def _execute(root, cases, args, label, replay, runner):
    # Recreate completed stages in isolation. Missing records must never be regenerated
    # in place, even for phases that make no calls or use a private random draw.
    names = CONTROL if label == "fourth" else (label,)
    with TemporaryDirectory() if replay else nullcontext(root) as destination:
        target = Path(destination).resolve()
        settings = _settings(label)
        options = argparse.Namespace(out=target, model=args.model, workers=args.workers,
                                     retry_failed=4 if replay else args.retry_failed,
                                     batch=settings["batch"], effort=settings["effort"])

        def call(prompt, schema, out, **kwargs):
            actual = root / out.relative_to(target)
            phase = actual.parent.parent
            stage = root / actual.relative_to(root).parts[0]
            if (replay or (stage / "proposals.jsonl").exists() or (phase / "usage.json").exists()
                    or (actual / "receipt.json").exists()):
                return audit_proof._offline(phase.parent, {phase.name}, prompt, schema, out, **kwargs)
            result = (runner or baseline.resume)(prompt, schema, actual, **kwargs)
            _check(schema, result["answer"])
            return result

        if label == "fourth":
            rows = baseline.run(cases, options, call)
        else:
            options.out = target / label
            options.chapters = args.chapters
            options.budget = settings["budget"]
            options.upstream = settings["inputs"]["draft"]
            for key, parent in settings["inputs"].items():
                setattr(options, key, root / parent / "proposals.jsonl")
            if replay and label in ("sift", "council"):
                save(options.out / "draw.json", [evidence._record(root / label / "draw.json")])
            process = RECIPES[label][0]
            rows = baseline.validated(cases, process(cases, options, call), label)
            edit.publish(options, rows)

        if replay:
            for name in names:
                if _files(target / name, receipts=False) != _files(root / name, receipts=False):
                    raise PipelineError("A replay differs from the saved stage. Restore its original records.")
        return rows


def _run(root, args, runner):
    intake.check_tree(root)
    stages = plan(args.method)
    for path in (args.cases, args.chapters):
        evidence._outside(path)
        evidence._secure(path)
    cases, chapters = map(verify._rows, (args.cases, args.chapters))
    _inputs(cases, chapters)
    base = dict(version=1, model=args.model, cases=digest(cases), chapters=digest(chapters))
    folder = root / "pipeline"
    inputs, receipt = folder / "inputs.json", folder / (args.method + ".json")
    if folder.exists():
        evidence._secure(folder, directory=True)
        if evidence._record(inputs) != base:
            raise PipelineError("The input cases, chapters or model changed. Choose a new output directory.")
    for name in ("cases", "chapters"):
        path = root / (name + ".jsonl")
        if path.exists() and digest(verify._rows(path)) != base[name]:
            raise PipelineError("Supplied inputs differ from the intake records.")
    complete = _existing(root, stages, cases, args.model)
    if complete and not (root / "cases.jsonl").is_file():
        raise PipelineError("Missing original cases.")
    if (args.offline or receipt.exists()) and complete != set(stages):
        raise PipelineError("Restore all completed proposals before replay.")

    # Check prior receipts for the same stages, even when extending a different recipe.
    snapshots = {name: digest(_files(root / name)) for name in complete}
    for method in METHODS:
        saved = folder / (method + ".json")
        if not saved.exists():
            continue
        prior = evidence._record(saved)
        if any(prior[k] != value for k, value in base.items()) or prior["method"] != method:
            raise PipelineError("Saved recipe no longer matches the original inputs.")
        for name, item in zip(plan(method), prior["stages"], strict=True):
            if name in stages and item != dict(_settings(name), snapshot=snapshots.get(name)):
                raise PipelineError("A shared stage changed. Restore the completed run.")
    # Completed dependencies form a closed set. Check them all before incurring
    # any cost for a missing branch (for instance, reprise alongside witness).
    jobs = stages[len(CONTROL) - 1:]
    for name in sorted(jobs, key=lambda stage: stage not in complete):
        if name not in complete:
            save(inputs, [base])
        rows = _execute(root, cases, args, name, name in complete, runner)
    records = [dict(_settings(name), snapshot=digest(_files(root / name))) for name in stages]
    if any(snapshots.get(item["method"], item["snapshot"]) != item["snapshot"] for item in records):
        raise PipelineError("A completed stage changed during replay.")
    if digest(verify._rows(args.cases)) != base["cases"] or digest(verify._rows(args.chapters)) != base["chapters"]:
        raise PipelineError("An input changed during editing. Restore the original documents.")
    save(inputs, [base])
    save(receipt, [{**base, "method": args.method, "stages": records}])
    return rows


def run(args, runner=None):
    """Return the requested proposal rows, serializing writers to this private root."""
    try:
        plan(args.method)
        if (type(args.offline) is not bool or type(args.workers) is not int or args.workers < 1
                or type(args.retry_failed) is not int or not 0 <= args.retry_failed <= 4
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.model)):
            raise PipelineError("Check model, worker count, retry limit and offline mode.")
        if args.out.is_symlink() or args.offline and not args.out.is_dir():
            raise PipelineError("Expected an existing private directory for replay.")
        root = private_dir(args.out)
        fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            return _run(root, args, runner)
        finally:
            os.close(fd)
    except PipelineError:
        raise
    except evidence.UNSAFE:
        raise PipelineError("Check private inputs, stage records and matching receipts. Preserve failed attempts.") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check the method, private cases, chapters, output directory and saved receipts.")


def parser():
    cli = Parser(prog="pipeline.py", description=__doc__)
    for name in ("cases", "chapters", "out"):
        cli.add_argument("--" + name, type=Path, required=True)
    cli.add_argument("--method", choices=METHODS, required=True)
    cli.add_argument("--model", default="gpt-6.3-astra")
    cli.add_argument("--workers", default=3, type=int)
    cli.add_argument("--retry-failed", type=int, default=0)
    cli.add_argument("--offline", action="store_true")
    return cli


if __name__ == "__main__":
    cli = parser()
    try:
        run(cli.parse_args())
    except PipelineError:
        cli.error("")
