"""Offer independently checked paragraph repairs alongside a complete private chapter review."""
from argparse import Namespace
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import bootstrap
import continuity_review as continuity
import desk
import evidence
from protocol import compact, digest, private_dir
import repairs_page
import resolve_links
import revise_chapter as chapter


ASSETS = {
    "repairs.html": "2efc17921b9a4d3ed159fa3595e74634771a486458a35a23881092987f050629",
    "repairs.js": "7050175e18f9ce970ae369cd0b47db6c9537a63d9afa60460a4562a4984dcb82",
    "repairs.css": "32f940b865a4b24d349b17e612e72127cc1731065eeb0f751c5259a2ef112e34",
}
ORDER = ("binding.json", "links", "manifest.json", "review.html")


def _assets():
    for name, expected in ASSETS.items():
        if sha256(repairs_page._asset(name).encode()).hexdigest() != expected:
            raise chapter.WorkflowError("Restore the original repair page assets before continuing.")


def _directory(args):
    first = continuity._report(args)
    report = continuity._report(Namespace(**{**vars(args), "report": args.repairs}))
    for a, b in ((first.root, report.root), (report.root, first.root)):
        continuity._require(not a.is_relative_to(b))
    if report.offline:
        continuity._require(report.root.is_dir())
    private_dir(report.root)
    return first, report


def _restore(args, first, result):
    """Reconstruct exactly the version of the desk that can export compatible choices."""
    data, edition = continuity._payload(args, first.run, result["chapter"])

    def rows(relative):
        path = first.root / relative
        evidence._secure(path)
        with path.open(encoding="utf-8") as source:
            return list(map(json.loads, source))

    linked = rows("audit/findings.jsonl")
    chosen = rows("alternatives/choices.jsonl")
    flags = continuity._notes(linked, chosen, result["scan"])
    data["flags"] = sorted([*data["flags"], *flags], key=lambda f: f["start"])
    continuity._require((first.root / result["review"]).read_bytes() == desk.render(data).encode())
    return data, edition


def _run(args, first, report):
    chapter._tree(report.root)
    names = {p.name for p in report.root.iterdir()}
    continuity._require(names == set(ORDER[:len(names)]))
    if report.offline:
        continuity._require(len(names) == len(ORDER))
    if names:
        # Preserve all prior readings and refuse to generate lost upstream evidence.
        args = Namespace(**{**vars(args), "offline": True})
    result = continuity.process(args)
    data, edition = _restore(args, first, result)
    binding = dict(version=1, model=chapter.MODEL, effort=continuity.EFFORT, edition=digest(edition),
                   desk=digest(data), continuity=chapter._hash(first.root / "manifest.json"))
    report.record("binding.json", binding)
    folder = report.root / "links"
    options = Namespace(out=folder, report=first.root, workers=args.workers,
                        offline=report.offline or "manifest.json" in names, retry_failed=args.retry_failed,
                        model=chapter.MODEL, effort=continuity.EFFORT)
    fixes, counts = resolve_links.run(edition, options)
    usage = evidence.inventory(folder) if any(folder.rglob("plan.json")) else dict.fromkeys(evidence.COST, 0)
    continuity._require(not usage["incomplete_stages"])
    _assets()
    continuity._require(binding["continuity"] == chapter._hash(first.root / "manifest.json"))
    continuity._require(binding["desk"] == digest(_restore(args, first, result)[0]))
    document = sha256(repairs_page.render(data, fixes).encode()).hexdigest()
    report.record("manifest.json", dict(input=digest(binding), seal=chapter._hash(folder / "seal.json"),
                                        review=document))
    page = report.root / "review.html"
    if not report.offline:
        repairs_page.publish(page, data, fixes)
    _assets()
    continuity._require(chapter._hash(page) == document)
    return dict(review=page.name, continuity=result, repairs=counts, usage=usage)


def process(args):
    """Keep the base proof and all review choices unchanged. Return relative names and counts only."""
    try:
        _assets()
        first, report = _directory(args)
        fd = os.open(report.root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            return _run(args, first, report)
        finally:
            os.close(fd)
    except chapter.WorkflowError:
        raise
    except evidence.UNSAFE:
        raise chapter.WorkflowError("Check the separate private repair folder, chapter files and saved attempts.") from None


def parser():
    cli = continuity.parser()
    cli.prog = "repair_chapter.py"
    cli.description = __doc__
    cli.add_argument("--repairs", required=True, type=Path, help="New private folder beside both review folders")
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
