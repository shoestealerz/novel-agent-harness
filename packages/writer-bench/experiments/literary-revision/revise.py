"""Propose a bilingual chapter revision. Signed-in Codex processes both texts remotely."""
import argparse
from hashlib import sha256
from html import escape
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import cases
import chapter
import concerns
import continuity
import economy
import edit
import fidelity
import finish
import line
import precision
import reader
import reconcile
import refine
import repeat
import restore
import scene
import selective
import splice
import synthesis
import terminology
from inference import run_model
from protocol import compact, match, options, private_dir, save, trials


PHRASE_INPUTS = {"repeat": "refine", "third": "repeat", "fourth": "third"}
EDITORS = {
    **dict.fromkeys(edit.BRIEFS, edit.process),
    "economy": economy.process,
    "synthesis": synthesis.process,
    "restore": restore.process,
    "scene": scene.process,
    "finish": finish.process,
    "reconcile": reconcile.process,
    "line": line.process,
    "splice": splice.process,
    "selective": selective.process,
    "refine": refine.process,
    "precision": precision.process,
    **dict.fromkeys(PHRASE_INPUTS, repeat.process),
}
METHODS = (*EDITORS, "anchored")
DRAFTS = {
    "synthesis": ("voice", "source"),
    "restore": ("economy",),
    "anchored": ("economy",),
    "finish": ("anchored",),
    "reconcile": ("finish", "direct"),
    "line": ("direct",),
    "splice": ("direct",),
    "selective": ("line",),
    "refine": ("line",),
    "precision": ("line",),
    **{stage: (previous,) for stage, previous in PHRASE_INPUTS.items()},
}
WITH_FINISH = ("finish", "reconcile")
WITH_REFINE = ("refine", *PHRASE_INPUTS)
WITH_DIRECT = ("line", "splice", "selective", "precision", *WITH_REFINE)
EFFORT_OVERRIDES = {"finish": WITH_FINISH, "direct": WITH_DIRECT, "refine": WITH_REFINE}
STAGED_WITHHELD = (*WITH_FINISH, *WITH_DIRECT)
EFFORTS = ("medium", "high", "xhigh", "max")


class WorkflowError(RuntimeError):
    """Operator guidance without manuscript data."""


def parser():
    cli = options(argparse.ArgumentParser(description=__doc__))
    cli.add_argument("--input", required=True, type=Path, help="English UTF-8 chapter")
    cli.add_argument("--source", required=True, type=Path, help="Corresponding Chinese UTF-8 chapter")
    cli.add_argument("--method", required=True, choices=METHODS)
    cli.add_argument("--finish-effort", choices=EFFORTS,
                     help="Override only the finishing pass for finish or reconcile")
    cli.add_argument("--direct-effort", choices=EFFORTS,
                     help="Override only the initial direct draft for " + ", ".join(WITH_DIRECT))
    cli.add_argument("--refine-effort", choices=EFFORTS,
                     help="Override only the first phrase pass for " + ", ".join(WITH_REFINE))
    cli.add_argument("--batch", type=int, default=4)
    cli.add_argument("--audit", action="store_true", help="Run additional remote source checks")
    return cli


def _stage(args, name, **changes):
    print(compact({"stage": name}), flush=True)
    return argparse.Namespace(**{**vars(args), "out": args.out / name, **changes})


def _resume(prompt, schema, out, **kwargs):
    # A completed stage should never pay again for an accidentally removed receipt.
    if (out.parent.parent / "usage.json").exists() and not (out / "receipt.json").is_file():
        raise WorkflowError("Missing receipt in completed stage")
    return run_model(prompt, schema, out, **kwargs)


def _publish(path, writer):
    """Regenerate on resume, allowing only byte-identical preexisting copies."""
    with TemporaryDirectory(dir=path.parent) as tmp:
        generated = Path(tmp) / path.name
        writer(generated)
        try:
            os.link(generated, path)
        except FileExistsError:
            if path.is_symlink() or path.read_bytes() != generated.read_bytes():
                raise WorkflowError("A review copy differs. Preserve that file and choose a new --out.") from None


def _alignment_page(groups, source, matches, rejected):
    body = ["""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Source alignment review</title><style>""", reader.CSS, """</style></head>
<body><main><h1>Source alignment review</h1>
<p>These are unverified model suggestions. Check the numbered Chinese paragraphs below.
English and Chinese paragraph numbers are independent. No revision is shown here.</p>"""]
    for group, rec in zip(groups, matches, strict=True):
        start = group["start"]
        body.append(f'<h2>English {reader.span(start, start + len(group["english"]) - 1)}</h2>')
        if rec:
            status = "Needs manual verification" if group["id"] in rejected else rec["confidence"]
            first, last = escape(str(rec["first"])), escape(str(rec["last"]))
            body.append(f'<strong>Suggested Chinese ¶{first}–{last} · {escape(status)}</strong>'
                        f'<p>{escape(rec["note"])}</p>')
        else:
            body.append("<strong>Missing or mismatched response IDs. Check alignment manually.</strong>")
        body.append(reader.paragraphs(group["english"], start))
    body.extend(['<h2>Chinese source</h2><div lang="zh">', reader.paragraphs(source, 1), "</div></main></body></html>"])
    return "".join(body)


def _align(data, args, runner):
    groups = cases.pick(data, full=True)
    source = data["chinese"]
    answer, = trials(args, [cases.job(source, groups)], runner)
    save(args.out / "response.json", [answer])
    try:
        matches = match(groups, answer["matches"])
    except ValueError:
        matches = [None] * len(groups)
    aligned, rejected = [], set()
    for group, record in zip(groups, matches, strict=True):
        if not record or record["confidence"] not in ("clear", "partial"):
            rejected.add(group["id"])
            continue
        try:
            aligned.append(cases.align(group, source, record, []))
        except ValueError:
            rejected.add(group["id"])
    page = _alignment_page(groups, source, matches, rejected)
    _publish(args.out / "review.html", lambda path: reader.publish(path, page))
    if rejected:
        raise WorkflowError("Uncertain or unsupported alignment. Inspect alignment/review.html and "
                            "alignment/response.json, verify the input pairing, then use a new --out.")
    save(args.out / "cases.jsonl", aligned)
    return aligned


def propose(aligned, args, runner=None, *, withheld_by_stage=None):
    """Run a method and its dependencies, retaining each stage independently."""
    method = args.method
    paths = {}
    if method == "anchored":
        import anchored
        process = anchored.process
    else:
        process = EDITORS[method]
    for name in DRAFTS.get(method, ()):
        draft = argparse.Namespace(**{**vars(args), "method": name})
        propose(aligned, draft, runner, withheld_by_stage=withheld_by_stage)
        paths[name] = args.out / name / "proposals.jsonl"
    if method == "selective":
        # The line pass already generated and validated this exact direct draft.
        paths["candidate"] = paths.pop("line")
        paths["direct"] = args.out / "direct" / "proposals.jsonl"
    stage = _stage(args, method, **paths)
    if method in EFFORT_OVERRIDES:
        stage.effort = getattr(args, method + "_effort", None) or args.effort
    try:
        rows = process(aligned, stage, runner)
    except ValueError:
        if method == "scene":
            raise WorkflowError("Check scene/interpret and scene/edit for unsupported Chinese notes, "
                                "mismatched IDs or changed inputs. Preserve the run and use a new --out.") from None
        raise WorkflowError("Editor response IDs or stage inputs do not match. Check the latest stage's "
                            "private plan and receipts. Keep those files and use a new --out.") from None
    edit.publish(stage, rows)
    original = [line for group in aligned for line in group["english"]]
    try:
        chapter.replacements(original, aligned, rows)
    except ValueError:
        # Render only structurally safe passages, retaining the actual proposals unchanged.
        review = []
        for group, row in zip(aligned, rows, strict=True):
            if any(line != line.strip() or chapter.UNSUPPORTED.search(line) for line in row["english"]):
                row = edit.render(group, {"english": []}, method)
            review.append(row)
        page = reader.render(aligned, [review]).replace(
            "<h1>Literary revision</h1>",
            "<h1>Incomplete revision</h1><p>Invalid passages display the original as a fallback. "
            "No complete proposal was produced.</p>",
        )
        _publish(stage.out / "review.html", lambda path: reader.publish(path, page))
        raise WorkflowError(f"Incomplete edits. Inspect {method}/review.html and private receipts. "
                            "No complete proposal was produced. Use a new --out for another attempt.") from None
    if withheld_by_stage is not None:
        withheld_by_stage[method] = [item for row in rows for item in row.get("withheld", [])]
    return rows


def _inputs(args):
    return {name: sha256(getattr(args, name).read_bytes()).hexdigest() for name in ("input", "source")}


def process(args, runner=None):
    if args.method not in METHODS or min(args.batch, args.workers) < 1 or args.retry_failed < 0:
        raise WorkflowError("Check method, batch size, worker count and retry limit.")
    overrides = {}
    for stage_name, methods in EFFORT_OVERRIDES.items():
        key = stage_name + "_effort"
        value = getattr(args, key, None)
        if value is None:
            continue
        if args.method not in methods or value not in EFFORTS:
            allowed = " or ".join(methods)
            raise WorkflowError(f"--{stage_name}-effort requires {allowed} and a supported effort level.")
        overrides[key] = value
    if args.input.samefile(args.source):
        raise WorkflowError("Provide separate English and Chinese files.")
    root = private_dir(args.out)
    args = argparse.Namespace(**{**vars(args), "out": root})
    manifest = root / "run.json"
    if any(root.iterdir()) and not manifest.is_file():
        raise WorkflowError("Use an empty --out directory or resume an existing literary run.")
    if any(p.is_symlink() for p in root.rglob("*")):
        raise WorkflowError("Use a private run directory without symbolic links.")
    inputs = _inputs(args)
    data = chapter.prepare(args.input, args.source)
    config = dict(version=1, **inputs, model=args.model, effort=args.effort,
                  method=args.method, batch=args.batch, **overrides)
    try:
        save(manifest, [config])
    except ValueError:
        raise WorkflowError("Inputs or model settings changed. Restore them or choose a new --out.") from None
    runner = runner or _resume
    aligned = _align(data, _stage(args, "alignment"), runner)
    withheld_by_stage = {}
    rows = propose(aligned, args, runner, withheld_by_stage=withheld_by_stage)
    records = continuity.inspect_versions(aligned, rows)
    counts = continuity.summarize(records)
    save(root / "continuity/continuity.jsonl", records)
    save(root / "continuity/summary.json", [counts])
    terms = terminology.inspect_terms(aligned, rows)
    term_counts = terminology.summarize(terms)
    save(root / "terminology/terminology.jsonl", terms)
    save(root / "terminology/summary.json", [term_counts])
    # Keep earlier methods' immutable review files byte-identical on replay.
    withheld = withheld_by_stage[args.method]
    if args.method in STAGED_WITHHELD:
        withheld = [dict(item, stage=name) for name, items in withheld_by_stage.items() for item in items]
    save(root / "withheld.jsonl", withheld)
    if counts["invalid"]:
        raise WorkflowError("Invalid structure. Inspect continuity/continuity.jsonl before proceeding.")
    if _inputs(args) != inputs:
        raise WorkflowError("A chapter changed during processing. Restore the inputs before resuming.")

    _publish(root / "proposed.txt", lambda path: chapter.write_copy(args.input, aligned, rows, path))
    _publish(root / "comparison.html", lambda path: reader.publish(path, reader.render(aligned, [rows])))
    result = {
        "method": args.method, "paragraphs": len(data["english"]), "changed": sum(r["changed"] for r in rows),
        "partial_alignments": sum(c["alignment"]["confidence"] == "partial" for c in aligned),
        "continuity": counts,
    }
    save(root / "summary.json", [result])
    result["terminology"] = term_counts
    result["withheld"] = len(withheld)
    if args.method in STAGED_WITHHELD:
        result["withheld_by_stage"] = {name: len(items) for name, items in withheld_by_stage.items()}
    save(root / "review.json", [result])
    if args.audit:
        stage = _stage(args, "audit")
        audit, summary = fidelity.process(aligned, rows, stage, runner)
        save(stage.out / "audit.jsonl", audit)
        save(stage.out / "summary.json", [summary])
        result["audit"] = summary

    # The reader uses records on disk even if this invocation omitted --audit.
    # Keep snapshots of distinct coverage separate, including a stopped audit.
    report = "concerns.html"
    if (root / "audit/audit.jsonl").exists():
        report = "concerns-audited.html"
    elif (root / "audit").exists():
        report = "concerns-incomplete.html"
    _publish(root / report, lambda path: concerns.build(root, path))
    return {**result, "report": report}


def main():
    cli = parser()
    args = cli.parse_args()
    print(__doc__, file=sys.stderr, flush=True)
    try:
        result = process(args)
    except WorkflowError as exc:
        cli.error(str(exc))
    except RuntimeError:
        cli.error("Model stage stopped. Inspect its private receipts. Repeat the same command to resume. "
                  "Only verified failed attempts can be retried with --retry-failed 1. "
                  "Use a new --out for damaged or interrupted receipts.")
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        cli.error("Check the UTF-8 input files, private output directory outside Git, and saved stage data. "
                  "Preserve existing files and choose a new --out for incompatible inputs.")
    print(compact(result))
    if result["partial_alignments"] or result["continuity"]["review"]:
        print("Check partial source boundaries and flagged passages before accepting edits.", file=sys.stderr)
    if args.audit:
        print("Inspect audit/audit.jsonl for disputed or unresolved meaning changes.", file=sys.stderr)
    print(f'Check {result["report"]} for concerns and comparison.html for the complete comparison. '
          'Review proposed.txt before adopting changes.', file=sys.stderr)


if __name__ == "__main__":
    main()
