"""Build the offline reader's data from one chapter and its completed checks."""
from hashlib import sha256
import re
import stat

import bootstrap
import change_audit
import chapter
import continuity
import edit
import evidence
import fidelity
import reader
import supplement as missing
import verify
from accounting import require
from context_window import context
from inference import _check
from protocol import compact, digest, match


CONTINUITY = {
    "term_count": "Check the number of references to a recurring term.",
    "quote_balance": "Check the opening and closing quotation marks.",
    "number_change": "A number changed. Check the quantity against the source.",
    "duplicate_boundary": "A phrase may repeat across the paragraph break.",
}
MEANING = {
    "agency": "Check who acts and who is affected.",
    "speaker": "Check who is speaking.",
    "omission": "Look for missing details.",
    "addition": "Look for details absent from the source.",
    "modality": "Check how certain the statement is.",
    "rank": "Check titles and rank.",
    "relationship": "Check the relationship between the characters.",
    "mechanics": "Check how the action works.",
    "chronology": "Check the order of events.",
    "terminology": "Check the choice of terms.",
    "other": "Check the meaning against the Chinese.",
}


def _rows(path):
    evidence._outside(path)
    evidence._secure(path.parent, directory=True)
    evidence._secure(path)
    return verify._rows(path)


def _layout(path, chapters_path, books):
    """Keep every byte outside the editable spans, including the leading BOM."""
    evidence._outside(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    text, english, spans = chapter.layout(path)
    require(1 <= len(books) <= 2)
    for i, book in enumerate(books):
        n = book["chapter"]
        require(type(n) is int and n > 0 and (not i or n == books[i - 1]["chapter"] + 1))
        for key in ("english", "chinese"):
            lines = book[key]
            require(isinstance(lines, list) and lines and all(map(missing._line, lines)))
    require(english == books[-1]["english"])

    manifest = chapters_path.with_name("intake.json")
    if manifest.exists() or manifest.is_symlink():
        meta = evidence._record(manifest)
        require(type(meta["version"]) is int and meta["version"] == 1)
        require(meta["input"] == sha256(text.encode("utf-8")).hexdigest())

    separators = []
    cursor = 0
    for start, end in spans:
        separators.append(text[cursor:start])
        cursor = end
    return [*separators, text[cursor:]]


def _windows(cases, book):
    windows = []
    previous_first = previous_last = 0
    end = 0
    for case in cases:
        alignment = case["alignment"]
        require(alignment.get("id", case["id"]) == case["id"])
        require({"first", "last", "first_cue", "last_cue"} <= alignment.keys())
        require(alignment["confidence"] in ("clear", "partial"))
        # This verifies the literal endpoints against the complete source and checks
        # both stored text slices at their original offsets.
        context(case, book, budget=0)
        first, last = case["zh_focus"]
        require(first >= previous_first and last >= previous_last and case["start"] == end + 1)
        end += len(case["english"])
        windows.append(dict(start=case["start"], end=end, first=first, last=last,
                            confidence=alignment["confidence"]))
        previous_first, previous_last = first, last
    require(end == len(book["english"]))
    return windows


def _version(cases, rows, book):
    # Validate the actual IDs and digests before adapting a chapter with a
    # predecessor to the single-chapter replacement function.
    method, = reader.versions(cases, [rows])
    require(re.fullmatch(r"[a-z][a-z0-9_-]*", method))
    ordered = match(cases, rows)
    local = [dict(case, chapter=1) for case in cases]
    bound = [dict(row, input=digest(case)) for row, case in zip(ordered, local, strict=True)]
    return ordered, chapter.replacements(book["english"], local, bound)


def _flag(window, kind, message):
    return dict(start=window["start"], end=window["end"], kind=kind, message=message)


def _local_flags(windows, cases, proposals):
    records = continuity.inspect_versions(cases, proposals)
    for window, row, record in zip(windows, proposals, records, strict=True):
        if window["confidence"] == "partial":
            yield _flag(window, "alignment", "The source match is partial. Check both ends of this passage.")
        held = row.get("withheld", [])
        require(isinstance(held, list))
        if held:
            yield _flag(window, "withheld", "The editor withheld one or more changes in this passage.")
        for finding in record["flags"]:
            message = CONTINUITY[finding["kind"]]
            yield _flag(window, "continuity", f"English paragraph {finding['paragraph']}. {message}")


def _coverage_flags(windows, rows, spans, gaps, checked):
    for row in rows:
        if row["status"] not in ("partial", "uncertain"):
            continue
        n = row["number"]
        if row["status"] == "partial":
            # The two English ranges overlap. Jump to the first paragraph they share.
            position = max(r["first"] for r in row["readings"])
            window = next(w for w in windows if w["start"] <= position <= w["end"])
            detail = "may be only partly translated"
        else:
            window = min(windows, key=lambda w: max(w["first"] - n, n - w["last"], 0))
            detail = "could not be matched with confidence"
        yield _flag(window, "coverage", f"Chinese paragraph {n} {detail}.")
    offered = {gap["first"] for gap in gaps}
    for span in spans:
        position = max(1, span["after"])
        window = next(w for w in windows if w["start"] <= position <= w["end"])
        label = reader.span(span["first"], span["last"])
        if span["first"] in offered:
            detail = "Review the optional translation separately."
        elif checked:
            detail = "A suggested translation was withheld."
        else:
            detail = "No additional translation was requested."
        yield _flag(window, "coverage", f"Chinese {label} appears to be missing. {detail}")


def _gaps(folder, edition, rows, spans):
    """Require exactly one decision per omission group from this edition and coverage run."""
    inputs = evidence._record(folder / "inputs.json")
    require(inputs["edition"] == digest(edition) and inputs["coverage"] == digest(rows))
    require(digest(evidence._record(folder / "edition.json")) == inputs["edition"])
    path = folder / "suggestions.jsonl"
    evidence._secure(path)
    decisions = verify._rows(path) if path.stat().st_size else []
    summary = evidence._record(folder / "summary.json")
    plan, receipts = _checks(folder, inputs, summary["checks"])
    gaps = []
    checked = translated = 0
    for span, decision in zip(spans, decisions, strict=True):
        require(set(decision) == {*span, "status", "english", "reason"})
        require(digest({k: decision[k] for k in span}) == digest(span))
        reason = decision["reason"]
        require(isinstance(reason, str) and any(c.isalnum() for c in reason))
        safe = missing._safe(span, rows)
        translated += safe
        if decision["status"] == "withheld":
            require(decision["english"] == [] and (reason == "conflicting_location") == (not safe))
            checked += safe and reason != "unavailable_translation"
            continue
        require(safe and decision["status"] == "proposed")
        lines = decision["english"]
        require(isinstance(lines, list) and len(lines) == span["last"] - span["first"] + 1)
        require(all(missing._line(line) and re.search("[a-zA-Z]", line) for line in lines))
        _verified(plan, receipts, edition, span, decision, checked)
        checked += 1
        gaps.append({k: decision[k] for k in ("first", "last", "after", "english", "reason")})
    expected = dict(groups=len(spans), paragraphs=sum(s["last"] - s["first"] + 1 for s in spans),
                    translations=translated, checks=checked, proposed=len(gaps), withheld=len(spans) - len(gaps))
    require(summary == expected and all(type(n) is int for n in summary.values()))
    return gaps


def _checks(folder, inputs, count):
    """Read the independent D5p verification plan without starting a runner."""
    stage = folder / "verify"
    if not count:
        require(not stage.exists() and not stage.is_symlink())
        return [], {}
    evidence._secure(stage, directory=True)
    evidence._secure(stage / "calls", directory=True)
    plan = evidence._record(stage / "plan.json")
    require(plan["model"] == inputs["model"] and plan["effort"] == inputs["effort"])
    require(isinstance(plan["requests"], list) and len(plan["requests"]) == count)
    # The injected runner used for offline fixtures can supply answers in memory.
    # For CLI runs, require the complete receipt sequence including all retries.
    if any((stage / "calls").iterdir()):
        totals, _, receipts = evidence._stage(stage, {})
        require(not totals["incomplete_stages"])
        return plan["requests"], receipts
    translations = folder / "translate"
    evidence._secure(translations, directory=True)
    evidence._secure(translations / "calls", directory=True)
    require(not any((translations / "calls").iterdir()))
    usage = evidence._record(stage / "usage.json")
    require(usage["calls"] == count + usage.get("failed_attempts", 0))
    return plan["requests"], {}


def _verified(plan, receipts, edition, span, decision, index):
    # Rebuild the exact D5p question so a different translation cannot reuse
    # an earlier verification at the same location.
    lines = decision["english"]
    texts = {k: list(enumerate(v, 1)) for k, v in edition.items()}
    card = dict(id=digest(["inspect-1", span, lines])[:20], **texts,
                first=span["first"], last=span["last"], candidate=lines)
    require(plan[index] == digest([missing.VERIFY + compact(card), missing.CHECK]))
    if receipts:
        answer = receipts[index]["answer"]
        require(missing._check_gap(edition, span, card, answer) is None)
        require(decision["reason"] == answer["reason"])


def _findings(case, proposal, row):
    """Recheck quoted evidence and decisions without showing private reviewer notes."""
    screen = row["screen"]
    findings = row["issues"]
    require(isinstance(findings, list))
    issues = [{k: finding[k] for k in fidelity.ISSUE["properties"]} for finding in findings]
    _check(fidelity.SCREEN_SCHEMA, dict(reviews=[dict(screen, issues=issues)]))
    require(screen["id"] == digest(["screen", case["id"], proposal["input"]])[:20])
    card = edit.evidence(case)
    card.update(id=screen["id"], original=card.pop("english"), revision=proposal["english"])
    unresolved = screen["status"] == "uncertain"
    for i, issue in enumerate(issues):
        verdict = fidelity._check_issue(card, issue)
        saved = findings[i]
        if verdict == "pending":
            question, side = fidelity._blind(card, issue, i)
            answer = saved["verification"]
            _check(fidelity.VERIFY_SCHEMA, dict(reviews=[answer]))
            require(answer["id"] == question["id"] and saved["revision_side"] == side)
            verdict = fidelity._verdict(issue, question, side, answer)
        else:
            require("verification" not in saved and "revision_side" not in saved)
        require(verdict == saved["verdict"])
        unresolved |= verdict not in ("confirmed", "screen_only")
    require(row["status"] == ("unresolved" if unresolved else "complete"))
    return findings


def _audit_flags(folder, windows, cases, proposals, *, control=None, books=None):
    changing = control is not None
    baseline = "the supplied English"
    if changing:
        baseline = "the comparison version"
        cases, proposals, bindings = change_audit.rebase(cases, control, proposals, books)
        for key, expected in (("bindings", bindings), ("cases", cases), ("proposals", proposals)):
            require(digest(_rows(folder / f"{key}.jsonl")) == digest(expected))

    rows = _rows(folder / "audit.jsonl")
    for i, (window, case, proposal, row) in enumerate(zip(windows, cases, proposals, rows, strict=True)):
        require(row["id"] == case["id"] and row["input"] == digest(case))
        require(row["proposal"] == digest(proposal))
        if changing and bindings[i]["identical"]:
            require(row["status"] == "identical" and row["issues"] == [] and "screen" not in row)
            continue
        issues = _findings(case, proposal, row)
        if row["screen"]["status"] == "uncertain":
            yield _flag(window, "meaning", f"The source check against {baseline} was inconclusive.")
        for issue in issues:
            verdict, kind = issue["verdict"], issue["kind"]
            if verdict == "dismissed" or verdict == "confirmed" and kind == "repaired":
                continue
            if verdict == "confirmed":
                detail = f"Two readings suggest a change from {baseline}."
            elif kind == "pre_existing" and verdict == "screen_only":
                detail = f"The proposal may share a problem with {baseline}."
            elif kind == "repaired":
                detail = f"A possible repair to {baseline} remains unverified."
            else:
                detail = f"The comparison with {baseline} needs a closer reading."
            yield _flag(window, "meaning", f"{MEANING[issue['category']]} {detail}")

    summary = fidelity.summarize(rows)
    if changing:
        same = sum(b["identical"] for b in bindings)
        summary.update(identical=same, changed=len(rows) - same, changed_paragraphs=sum(p["changed"] for p in proposals))
    saved = evidence._record(folder / "summary.json")
    require(digest(saved) == digest(summary))


def build(input_path, chapters_path, cases_path, control_path, proposals_path, *,
          coverage=None, supplement=None, change=None, audit=None):
    """Return version 1 of the reading desk payload. No writes, inference or automatic edits."""
    try:
        books = _rows(chapters_path)
        separators = _layout(input_path, chapters_path, books)
        book = books[-1]
        cases = _rows(cases_path)
        windows = _windows(cases, book)
        prior, control = _version(cases, _rows(control_path), book)
        rows, proposal = _version(cases, _rows(proposals_path), book)
        flags = list(_local_flags(windows, cases, rows))
        paths = dict(coverage=coverage, supplement=supplement, change=change, audit=audit)
        for folder in paths.values():
            if folder is not None:
                evidence._outside(folder)
                evidence._secure(folder, directory=True)
        require(supplement is None or coverage is not None)
        gaps = []
        if coverage is not None:
            edition, readings, spans = missing._load(coverage)
            require(edition == dict(english=proposal, chinese=book["chinese"]))
            counts = {k: sum(r["status"] == k for r in readings) for k in missing.STATUSES}
            summary = dict(english_paragraphs=len(proposal), chinese_paragraphs=len(readings), **counts)
            saved = evidence._record(coverage / "summary.json")
            require(saved == summary and all(type(n) is int for n in saved.values()))
            if supplement is not None:
                gaps = _gaps(supplement, edition, readings, spans)
            flags.extend(_coverage_flags(windows, readings, spans, gaps, supplement is not None))
        if change is not None:
            flags.extend(_audit_flags(change, windows, cases, rows, control=prior, books=books))
        if audit is not None:
            flags.extend(_audit_flags(audit, windows, cases, rows))
        return dict(version=1, method=rows[0]["method"], english=book["english"], control=control,
                    proposal=proposal, chinese=book["chinese"], separators=separators, windows=windows,
                    flags=sorted(flags, key=lambda f: f["start"]), gaps=gaps,
                    checks={k: v is not None for k, v in paths.items()})
    except evidence.UNSAFE:
        raise ValueError("Check the original chapter, alignment, proposals and optional review records") from None
