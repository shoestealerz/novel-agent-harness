"""Review recurring details across a full chapter, keeping every choice optional."""
from argparse import Namespace
from dataclasses import dataclass
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import sys

import bootstrap
import desk
import evidence
import pipeline
from protocol import compact, digest, private_dir, save
import reference_audit
import reference_choice
import review_data
import revise_chapter as chapter


EFFORT = "xhigh"
FILES = {"source.json", "audit", "alternatives", "manifest.json", "review.html"}
ERROR = "Check the chapter, separate private report directory and saved records. Preserve all failed attempts."


def _require(valid):
    if not valid:
        raise chapter.WorkflowError(ERROR)


@dataclass(frozen=True)
class Report:
    run: Path
    root: Path
    offline: bool

    def preflight(self):
        if self.offline:
            _require(self.root.is_dir())
        private_dir(self.root)
        chapter._tree(self.root)
        names = {p.name for p in self.root.iterdir()}
        _require(names <= FILES)
        if self.offline:
            _require(names == FILES)
        if names:
            _require("source.json" in names)
        if "alternatives" in names:
            _require("audit" in names)
        if "manifest.json" in names:
            _require({"audit", "alternatives"} <= names)
        if "review.html" in names:
            _require("manifest.json" in names)

    def record(self, name, value):
        path = self.root / name
        if self.offline or path.exists():
            _require(path.read_bytes() == (compact(value) + "\n").encode())
        else:
            save(path, [value])


def _report(args):
    run, folder = map(chapter._path, (args.out, args.report))
    _require(not run.is_relative_to(folder) and not folder.is_relative_to(run))
    for name in ("input", "source", "previous_input", "previous_source"):
        path = getattr(args, name)
        if path is not None:
            _require(not chapter._path(path).is_relative_to(folder))
    return Report(run, folder, args.offline)


def _payload(args, root, base):
    names = chapter._checks(args.method, args.audit, args.coverage)
    paths = {name: root / "checks" / args.method / name for name in names}
    report = review_data.build(chapter._path(args.input), root / "chapters.jsonl", root / "cases.jsonl",
                               root / "fourth/proposals.jsonl", root / args.method / "proposals.jsonl", **paths)
    _require((root / base["review"]).read_bytes() == desk.render(report).encode())
    books = review_data._rows(root / "chapters.jsonl")
    _require(len(books) in (1, 2))
    previous = {key: books[0][key] for key in ("english", "chinese")} if len(books) == 2 else None
    return report, dict(english=report["proposal"], control=report["control"],
                        chinese=report["chinese"], previous=previous)


def _link(anchor):
    scope = "previous chapter, " if anchor["previous"] else ""
    return f"{scope}English {anchor['en']} and Chinese {anchor['zh']}"


def _notes(findings, choices, audit):
    by_number = {row["number"]: row for row in choices}
    for row in findings:
        if row["status"] == "dismissed":
            continue
        first, second = row["first"], row["second"]
        label = "Check the connection" if row["targets"] else "Unresolved connection"
        description = f"{label} between {_link(first)} and {_link(second)}. {row['reason']}"
        for n in row["targets"] or [second["en"]]:
            message = description
            if row["targets"]:
                choice = by_number[n]
                if choice["outcome"] == "control":
                    message += f" For English {n}, compare Six-stage. " + choice["reason"]
                elif choice["outcome"] == "proposal":
                    message += f" A separate comparison favored Proposal for English {n}. Review both readings."
                else:
                    message += f" No verified alternative for English {n}."
            yield dict(start=n, end=n, kind="continuity", message=message)
    if audit["invalid"] or audit["invalid_scan"] or audit["incomplete_scan"]:
        yield dict(start=1, end=1, kind="continuity",
                   message="The continuity scan has gaps or unverified evidence. Check recurring details throughout.")


def _finish(args, report, base, source):
    data, edition = _payload(args, report.run, base)
    binding = dict(version=1, method=args.method, model=chapter.MODEL, effort=EFFORT,
                   source=source, edition=digest(edition), review=digest(data))
    report.record("source.json", binding)
    sealed = (report.root / "manifest.json").exists()
    audit_only = sealed or (report.root / "alternatives").exists()
    settings = chapter._options(args, report.root / "audit", offline=audit_only or report.offline)
    settings.effort = EFFORT
    rows, scan = reference_audit.run(edition, settings)
    targets = sorted({n for row in rows for n in row["targets"]})
    _require(len(targets) == scan["targets"])
    settings = Namespace(**{**vars(settings), "out": report.root / "alternatives",
                            "targets": targets, "offline": sealed or report.offline})
    choices, comparison = reference_choice.run(edition, settings)
    _require([r["number"] for r in choices] == targets)
    notes = list(_notes(rows, choices, scan))
    data["flags"] = sorted(data["flags"] + notes, key=lambda f: f["start"])

    chapter._assets()
    chapter._tree(report.root)
    _require(_source(args, report.run, base) == source)
    usage = evidence.inventory(report.root)
    _require(not usage["incomplete_stages"])
    page = report.root / "review.html"
    manifest = dict(source=digest(binding), audit=digest(pipeline._files(settings.out.parent / "audit")),
                    alternatives=digest(pipeline._files(settings.out)), review=sha256(desk.render(data).encode()).hexdigest())
    report.record("manifest.json", manifest)
    if not report.offline:
        desk.publish(page, data)
    _require(chapter._hash(page) == manifest["review"])
    return dict(review=page.name, chapter=base, scan=scan, alternatives=comparison,
                added_flags=len(notes), usage=usage)


def _source(args, root, base):
    return dict(versions=chapter._binding(root, args.method, chapter._checks(args.method, args.audit, args.coverage)),
                proof=chapter._hash(root / base["proof"]), review=chapter._hash(root / base["review"]),
                inputs={name: chapter._hash(chapter._path(path)) for name in
                        ("input", "source", "previous_input", "previous_source") if (path := getattr(args, name))})


def process(args):
    """Run a chapter and publish an additional private report, never a replacement proof."""
    try:
        report = _report(args)
        report.preflight()
        fd = os.open(report.root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            report.preflight()
            # Once reports exist, the upstream run must be reproducible without new requests.
            saved = report.root / "source.json"
            if saved.exists():
                args = Namespace(**{**vars(args), "offline": True})
            base = chapter.process(args)
            return _finish(args, report, base, _source(args, report.run, base))
        finally:
            os.close(fd)
    except chapter.WorkflowError:
        raise
    except evidence.UNSAFE:
        raise chapter.WorkflowError(ERROR) from None


def parser():
    cli = chapter.parser()
    cli.prog = "continuity_review.py"
    cli.description = __doc__
    cli.add_argument("--report", required=True, type=Path, help="Separate private directory outside the chapter run")
    return cli


if __name__ == "__main__":
    cli = parser()
    args = cli.parse_args()
    if not args.offline:
        print("Online runs send current and preceding chapters to GPT-6.3 Astra and may incur charges.",
              file=sys.stderr, flush=True)
    try:
        print(compact(process(args)))
    except chapter.WorkflowError as exc:
        cli.exit(2, f"{exc}\n")
