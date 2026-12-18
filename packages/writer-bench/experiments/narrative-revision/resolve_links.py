"""Test both current endpoints of a verified connection. Never modify a chapter."""
from argparse import Namespace
from collections import Counter, defaultdict
import fcntl
import os

import bootstrap
import evidence
import pipeline
import reference_audit as audit
import reference_choice as choice
import reference_patch as patch
import revise_chapter as chapter
from accounting import require
from protocol import digest, private_dir
from verify import _rows


OUTPUTS = ("binding.json", "opposite", "patch", "review", "decisions.jsonl", "summary.json", "seal.json")


def _options(args, folder, offline, **fields):
    return Namespace(out=folder, offline=offline, workers=args.workers, model=args.model,
                     effort=args.effort, retry_failed=args.retry_failed, **fields)


def _eligible(pair):
    return sorted(a["en"] for a in (pair["first"], pair["second"]) if not a["previous"])


def _matches(pair, number, answer):
    here, other = pair["first"], pair["second"]
    if here["previous"] or here["en"] != number:
        here, other = other, here
    return (not here["previous"] and here["en"] == number
            and audit._address(answer["target"]) == audit._address(here)
            and audit._address(answer["link"]) == audit._address(other))


def _votes(folder, rows):
    """Only call immediately after verifying a complete alternative run."""
    eligible = {r["number"] for r in rows if r["outcome"] == "control"}
    if not eligible:
        return {}
    record = evidence._record(folder / "bindings.json")
    numbers = {b["id"]: b["number"] for b in record["bindings"]}
    votes = defaultdict(list)
    for item in _rows(folder / "readings.jsonl"):
        n = numbers[item["id"]]
        if n in eligible:
            require(item["verdict"] == "control")
            votes[n].append(item["answer"])
    require(eligible == set(votes) and all(len(group) == 2 for group in votes.values()))
    return votes


def _specific(pair, votes):
    return [n for n in _eligible(pair) if n in votes and len(votes[n]) == 2
            and all(_matches(pair, n, answer) for answer in votes[n])]


def _fix(pair, number, origin, text, reason):
    def cite(anchor):
        location = "preceding chapter, " if anchor["previous"] else ""
        return (f"{location}English {anchor['en']} “{anchor['english']}” "
                f"and Chinese {anchor['zh']} “{anchor['chinese']}”")
    return dict(number=number, origin=origin, text=text, reason=reason,
                connection=f"Compare {cite(pair['first'])} with {cite(pair['second'])}.")


def _resolve(edition, pairs, args, initial, runner):
    root = args.out
    # Every endpoint is considered once per distinct wording. Anchor comparisons
    # must establish the particular link, even for an already approved change.
    used = Counter(n for pair in pairs for n in _eligible(pair))
    original = {r["number"] for r in initial}
    other = sorted(n for n in used.keys() - original if edition["control"][n - 1] != edition["english"][n - 1])
    options = _options(args, root / "opposite", args.offline or (root / "patch").exists(), targets=other)
    extra, _ = choice.run(edition, options, runner)
    votes = {**_votes(args.report / "alternatives", initial), **_votes(options.out, extra)}

    results, pending = [], []
    for i, pair in enumerate(pairs):
        eligible = _eligible(pair)
        supported = _specific(pair, votes)
        row = dict(index=i, pair=digest(pair), eligible=eligible, supported=supported, fix=None)
        results.append(row)
        if any(used[n] > 1 for n in eligible):
            row["decision"] = "overlap"
        elif len(supported) > 1:
            row["decision"] = "conflict"
        elif supported:
            n, = supported
            row.update(decision="control", fix=_fix(pair, n, "control", edition["control"][n - 1],
                       "Both readings favored the six-stage wording and cited this same connection."))
        else:
            pending.append(i)

    options = _options(args, root / "patch", args.offline or (root / "review").exists(),
                       pairs=[pairs[i] for i in pending])
    edits, totals = patch.run(edition, options, runner)
    changes = {}
    for offset, (i, edit) in enumerate(zip(pending, edits, strict=True)):
        require(edit["index"] == offset)
        row = results[i]
        row["decision"] = edit["status"]
        if edit["status"] == "proposed":
            n = edit["number"]
            require(n in row["eligible"] and n not in changes and edit["text"] != edition["english"][n - 1])
            if edit["text"] == edition["control"][n - 1]:
                row["decision"] = "duplicate"
            else:
                changes[n] = (i, edit)
    # Each anonymous card shows the unchanged proposal except for one
    # comparison slot. No reader sees the other potential substitutions.
    alternatives = edition["english"].copy()
    for n, (_, edit) in changes.items():
        alternatives[n - 1] = edit["text"]
    options = _options(args, root / "review", args.offline, targets=sorted(changes))
    final, _ = choice.run(dict(edition, control=alternatives), options, runner)
    fresh_votes = _votes(options.out, final)
    for choice_row in final:
        n = choice_row["number"]
        i, edit = changes[n]
        row = results[i]
        row["review"] = choice_row["outcome"]
        if n in _specific(pairs[i], fresh_votes):
            row.update(decision="patch", fix=_fix(pairs[i], n, "patch", edit["text"], edit["reason"]))
        else:
            row["decision"] = "unverified"

    counts = Counter(r["decision"] for r in results)
    summary = dict(pairs=len(pairs), initial_targets=len(original), extra_targets=len(other),
                   initial_control=sum(r["decision"] == "control" and r["fix"]["number"] in original for r in results),
                   extra_control=sum(r["decision"] == "control" and r["fix"]["number"] in other for r in results),
                   edits=totals, checked=len(changes), **{k: counts[k] for k in
                   ("overlap", "conflict", "control", "unchanged", "withheld", "duplicate", "unverified", "patch")})
    summary["offered"] = counts["control"] + counts["patch"]
    return results, summary


def _locked(edition, args, runner):
    root = args.out
    names = {p.name for p in root.iterdir()}
    require(names <= set(OUTPUTS))
    completed = args.offline or "seal.json" in names
    if completed:
        require(names == set(OUTPUTS))
    if names:
        require("binding.json" in names)
    for i, name in enumerate(OUTPUTS[1:], 1):
        if name in names:
            require(OUTPUTS[i - 1] in names)
    for path in root.rglob("*"):
        evidence._secure(path, directory=path.is_dir())
    findings, _ = audit.run(edition, _options(args, args.report / "audit", True))
    pairs = [dict(first=r["first"], second=r["second"]) for r in findings if r["status"] == "confirmed"]
    targets = sorted({n for row in findings for n in row["targets"]})
    initial, _ = choice.run(edition, _options(args, args.report / "alternatives", True, targets=targets))
    binding = dict(edition=digest(edition), findings=digest(findings), initial=digest(initial),
                   audit=digest(pipeline._files(args.report / "audit")),
                   alternatives=digest(pipeline._files(args.report / "alternatives")),
                   model=args.model, effort=args.effort)
    audit._save(root / "binding.json", [binding], completed)
    options = Namespace(**{**vars(args), "offline": completed or "decisions.jsonl" in names})
    decisions, summary = _resolve(edition, pairs, options, initial, runner)
    require(digest(edition) == binding["edition"])
    audit._save(root / "decisions.jsonl", decisions, completed)
    audit._save(root / "summary.json", [summary], completed)
    audit._save(root / "seal.json", [choice._seal(root)], completed)
    fixes = sorted([row["fix"] for row in decisions if row["fix"]], key=lambda fix: fix["number"])
    require(len(fixes) == len({f["number"] for f in fixes}) == summary["offered"])
    return fixes, summary


def run(edition, args, runner=None):
    """Return optional private replacements and numeric counts following verified source checks."""
    try:
        report, out = map(chapter._path, (args.report, args.out))
        require(not report.is_relative_to(out) and not out.is_relative_to(report))
        evidence._outside(report)
        evidence._secure(report, directory=True)
        for folder in (report / "audit", report / "alternatives"):
            evidence._secure(folder, directory=True)
        if not args.offline:
            private_dir(out)
        evidence._outside(out)
        evidence._secure(out, directory=True)
        options = Namespace(**{**vars(args), "out": out, "report": report})
        fd = os.open(out, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH if args.offline else fcntl.LOCK_EX)
            return _locked(edition, options, runner)
        finally:
            os.close(fd)
    except evidence.UNSAFE:
        raise ValueError("Check the private continuity evidence and completed comparisons.") from None
