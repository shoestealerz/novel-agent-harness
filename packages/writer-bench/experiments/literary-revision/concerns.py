"""Build a private, offline review of concerns in one completed chapter proposal."""
import argparse
from collections import Counter
from html import escape
from pathlib import Path
import re

import chapter
from edit import evidence
from protocol import digest, load, match
import reader


SECTIONS = {
    "meaning": "Possible regressions", "continuity": "Continuity", "terminology": "Terminology",
    "withheld": "Withheld suggestions", "uncertainty": "Other concerns", "repairs": "Possible repairs",
}
VERDICTS = {
    "confirmed": "Second review agrees", "screen_only": "First review only",
    "downgraded": "Severity reduced", "dismissed": "Second review dismissed this",
    "disputed": "Reviewers disagree", "uncertain": "Uncertain",
    "unsupported": "Insufficient evidence", "inconsistent": "Inconsistent finding",
}


HELD_REASONS = {
    "uncertain": "The editor was unsure which reading the Chinese supports. Compare both in context.",
    "layout": "Check for empty text, outer spaces, line breaks or control characters.",
    "length": "A phrase exceeded 12 words or 96 characters.",
    "too_many": "More than three changes were proposed for this paragraph.",
    "coverage": "The changes covered the whole paragraph or more than half its words.",
    "ambiguous_or_absent": "The submitted phrase was missing or occurred more than once in the working paragraph.",
    "partial_word": "The change would split a word.",
    "overlap": "The change overlapped another suggestion. Check both against the same working text.",
}


def _method(name):
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", name):
        raise ValueError("Invalid stage name")
    return name


def _single(path):
    row, = load(path)
    return row


def _proposals(root, method, cases):
    rows = load(root / _method(method) / "proposals.jsonl")
    return reader.versions(cases, [rows])[method]


def _checks(root, name, cases, proposals, notices):
    path = root / name / f"{name}.jsonl"
    if not path.exists():
        if name == "audit":
            notices.append("Source audit incomplete." if path.parent.exists() else "Source audit unavailable.")
        else:
            notices.append(f"{name.capitalize()} report unavailable.")
        return {}
    records = match(cases, load(path))
    for row in records:
        proposal = proposals[row["id"]]
        if row["input"] != proposal["input"] or row["proposal"] != digest(proposal):
            raise ValueError("Stale diagnostic")
    return {row["id"]: row for row in records}


def _withheld(root, method, cases, proposals, notices):
    path = root / "withheld.jsonl"
    if not path.exists():
        notices.append("Withheld suggestion list unavailable.")
        return []
    queue = load(path) if path.stat().st_size else []
    # These records have paragraph numbers instead of IDs. Reconcile them with
    # each originating proposal before displaying a rejected line by the final text.
    report = _single(root / "review.json")
    stages = report.get("withheld_by_stage", {method: report["withheld"]})
    if method not in stages or report["withheld"] != len(queue):
        raise ValueError("Incomplete review")
    expected = []
    for stage, count in stages.items():
        rows = proposals if stage == method else _proposals(root, stage, cases)
        items = [item for row in rows.values() for item in row.get("withheld", [])]
        if count != len(items):
            raise ValueError("Inconsistent withheld count")
        expected.extend(dict(item, stage=stage) for item in items)
    normalized = [dict(item, stage=item.get("stage", method)) for item in queue]
    if Counter(map(digest, normalized)) != Counter(map(digest, expected)):
        raise ValueError("Mismatched withheld records")
    return normalized


def _cue(label, cue, lines, start):
    refs = ", ".join(f"¶{n}" for n, line in enumerate(lines, start) if cue.strip() and cue in line)
    return f'<p class="cue"><b>{label} {refs or "· no exact match"}</b> {escape(cue)}</p>'


def _issue(case, proposal, issue):
    kind = issue["kind"]
    section = {"introduced": "meaning", "repaired": "repairs", "pre_existing": "uncertainty"}[kind]
    category, severity = issue["category"], issue["severity"]
    title = {"agency": "Who acted or was affected?", "speaker": "Who spoke?"}.get(category, category.capitalize())
    verdict = issue["verdict"]
    state = VERDICTS[verdict]
    if section == "meaning" and verdict == "dismissed":
        section = "uncertainty"
        title = "Dismissed concern · " + title
    if kind == "pre_existing":
        title = "Present in both readings · " + title
    original = kind == "repaired"
    lines = case["english"] if original else proposal["english"]
    body = (
        f'<p>{escape(issue["note"])}</p>'
        + _cue("Original" if original else "Proposal", issue["en"], lines, case["start"])
        + _cue("Chinese", issue["zh"], evidence(case)["zh_focus"], case["zh_focus"][0])
    )
    if check := issue.get("verification"):
        side = check["faulty"]
        attribution = {"both": "both readings", "neither": "neither reading", "uncertain": "uncertain"}
        if side in ("A", "B"):
            if issue["revision_side"] not in ("A", "B"):
                raise ValueError("Missing verifier side")
            attribution[side] = "proposal" if side == issue["revision_side"] else "original"
        body += (f'<blockquote><b>Second review · Fault attributed to {attribution[side]}'
                 f' · {escape(check["severity"])}</b><p>{escape(check["note"])}</p>')
        if check.get("zh") and check["zh"] != issue["zh"]:
            body += _cue("Chinese", check["zh"], evidence(case)["zh_focus"], case["zh_focus"][0])
        if side in ("A", "B") and check.get("en"):
            revised = side == issue["revision_side"]
            if check["en"] != issue["en"] or revised == original:
                lines = proposal["english"] if revised else case["english"]
                body += _cue(attribution[side].capitalize(), check["en"], lines, case["start"])
        body += "</blockquote>"
    elif verdict == "confirmed":
        raise ValueError("Missing confirmation")
    priority = (severity == "minor", category not in ("agency", "speaker"),
                severity != "critical", verdict != "confirmed")
    return section, priority, title, f"{severity.capitalize()} · {state}", body


def _flag(flag):
    kind = flag["kind"]
    if kind == "quote_balance":
        return "Unmatched quotation mark", f'Check the {flag["side"]} mark at ¶{flag["unpaired"]}.'
    if kind == "number_change":
        return "Number changed", f'{", ".join(flag["before"])} → {", ".join(flag["after"])}'
    if kind == "duplicate_boundary":
        return "Repeated passage", f'{flag["words"]} words overlap with ¶{flag["neighbor"]}.'
    if kind == "term_count":
        return flag["term"], f'{flag["zh"]} · Mentions changed from {flag["before"]} to {flag["after"]}.'
    if kind in ("missing", "possible_substitution"):
        line = f'Original mentions in this chapter · {flag["occurrences"]}. '
        line += ("Possible replacement · " + ", ".join(flag["candidates"]) if flag["candidates"]
                 else "The expression may have disappeared.")
        if flag["cautions"]:
            line += " Check for a legitimate change involving " + " or ".join(flag["cautions"]) + "."
        return flag["term"], line
    return kind.replace("_", " ").capitalize(), flag["reason"]


def _held(item):
    reason = item.get("reason")
    fragment = "before" in item
    # Older runs replay immutable HTML. Preserve their wording and markup.
    expanded = fragment or item.get("stage") in ("line", "selective") or reason == "uncertain"
    reasons = []
    if reason in HELD_REASONS:
        reasons.append(HELD_REASONS[reason])
    if reason == "unsupported_cue" or item.get("unsupported"):
        reasons.append("The Chinese cue was empty or did not match the focus exactly."
                       if expanded else "Chinese cue unsupported")
    if reason == "quotation_change" or item.get("quotation_change"):
        reasons.append("Check quotation marks and where the speaker’s words begin and end."
                       if expanded else "Quotation boundaries changed")
    if reason == "protected" or item.get("missing"):
        label = "Check for lost mentions of protected wording" if expanded else "Protected wording lost"
        terms = ", ".join(item.get("missing", []))
        reasons.append(label + (" · " + terms if terms else ""))
    if not reasons:
        reasons.append("Reason unavailable. Compare the suggestion with the working text.")

    body = f'<p>{escape(" · ".join(reasons))}</p>'
    if not expanded or item["cue"].strip():
        body += f'<p class="cue"><b>Submitted cue</b> {escape(item["cue"])}</p>'
    else:
        body += '<p class="cue">No Chinese cue supplied.</p>'

    suggestion = escape(item["suggestion"])
    if fragment:
        before = escape(item["before"]) if item["before"].strip() else "<i>Empty fragment</i>"
        after = suggestion if item["suggestion"].strip() else "<i>Empty fragment</i>"
        return (body + f'<blockquote><b>Submitted fragment</b><p>{before}</p>'
                f'<b>Proposed fragment · Not applied in this pass</b><p>{after}</p></blockquote>')
    label = "Proposed paragraph · Not applied in this pass" if expanded else "Not applied in this pass"
    return body + f'<blockquote><b>{label}</b><p>{suggestion}</p></blockquote>'


def _collect(root, method, cases, proposals, notices):
    groups = {name: [] for name in SECTIONS}
    audit = _checks(root, "audit", cases, proposals, notices)
    flags = {name: _checks(root, name, cases, proposals, notices) for name in ("continuity", "terminology")}
    by_number = {}
    if audit:
        incomplete = sum(row["status"] != "complete" for row in audit.values())
        if incomplete:
            notices.append(f"Source review unresolved or unavailable for {incomplete} of {len(cases)} passages.")
    for case in cases:
        key = case["id"]
        start = case["start"]
        for n in range(start, start + len(case["english"])):
            by_number[n] = case
        if case["alignment"]["confidence"] != "clear":
            groups["uncertainty"].append(((1,), case, "Check source boundaries", "Alignment",
                                          f'<p>{escape(case["alignment"]["note"])}</p>'))
        if audit:
            row = audit[key]
            if row["status"] != "complete":
                note = row.get("screen", {}).get("note", "")
                groups["uncertainty"].append(((0,), case, "Source review incomplete", row["status"],
                                              f'<p>{escape(note) or "No further explanation available."}</p>'))
            for issue in row["issues"]:
                category, priority, title, state, body = _issue(case, proposals[key], issue)
                if category == "uncertainty":
                    priority = (2, *priority)
                groups[category].append((priority, case, title, state, body))
        for name, check in flags.items():
            if not check:
                continue
            row = check[key]
            if row["status"] in ("invalid", "unavailable"):
                groups["uncertainty"].append(((0,), case, name.capitalize(), "Unavailable", ""))
            for flag in row["flags"]:
                n = flag["paragraph"]
                if by_number[n] is not case:
                    raise ValueError("Misplaced flag")
                title, line = _flag(flag)
                priority = (flag["kind"] != "quote_balance", bool(flag.get("cautions")), n)
                groups[name].append((priority, case, title, f"¶{n} · Check manually", f"<p>{escape(line)}</p>"))

    for item in _withheld(root, method, cases, proposals, notices):
        n = item["paragraph"]
        priority = (not (item.get("quotation_change") or item.get("reason") == "quotation_change"), n)
        groups["withheld"].append((priority, by_number[n], f'{item["stage"].capitalize()} pass',
                                   f"¶{n} · Withheld", _held(item)))
    return groups


def _card(index, finding, proposals):
    _, case, title, state, body = finding
    start = case["start"]
    en = reader.span(start, start + len(case["english"]) - 1)
    zh = reader.span(*case["zh_focus"])
    passage = reader.passage(case, proposals).replace('id="c1-p', f'id="passage-{index}-', 1)
    return f"""<div class="card" id="item-{index}">
    <small>{escape(state)}</small><h3>{escape(title)}</h3>{body}
    <details class="excerpt"><summary>Compare English {en} and Chinese {zh}</summary>{passage}</details>
    </div>"""


def _page(method, groups, notices, proposals):
    links, sections = [], []
    index = 0
    for name, label in SECTIONS.items():
        items = groups[name]
        links.append(f'<a href="#{name}">{label} <b>{len(items)}</b></a>')
        sections.append(f'<section id="{name}"><h2>{label} <small>{len(items)}</small></h2>')
        if not items:
            sections.append('<p class="empty">No entries in the available records.</p>')
        for item in sorted(items, key=lambda i: i[0]):
            index += 1
            sections.append(_card(index, item, proposals))
        sections.append('<a class="back" href="#top">Back to overview ↑</a></section>')
    status = "".join(f"<p>{escape(message)}</p>" for message in notices)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chapter review</title><style>{reader.CSS}{CSS}</style></head>
<body><header id="top"><small>Private reading copy · {escape(method)}</small><h1>Chapter review</h1>
<p>Start with possible changes in meaning and dialogue. Expand a finding to check both readings against
the Chinese. Counts describe review notes. Even agreement between two model reviews can be wrong.</p>
<div class="notice">{status}</div></header>
<nav class="tools" aria-label="Review sections">{"".join(links)}</nav>
<main>{"".join(sections)}</main></body></html>"""


CSS = """
body {max-width:84rem; padding-bottom:5rem}
header {padding-bottom:1rem}
header p {white-space:normal}
header p, .card > p {max-width:72ch; margin:.45rem 0 .7rem}
.notice {color:#8a3c1f; font-weight:bold}
.tools {overflow-x:auto; gap:.5rem; flex-wrap:nowrap}
.tools a {margin:0; padding:.4rem .6rem}
.tools b {color:#824728; margin-left:.3rem}
.card {background:#fffefb; padding:1.4rem clamp(1rem,3vw,2.2rem); margin-bottom:1rem;
       border:1px solid var(--rule); border-left:4px solid var(--sea); border-radius:.45rem}
#meaning .card, #continuity .card {border-left-color:#a04d2b}
#meaning small, #continuity small {color:#924223}
.card h3 {font:normal 1.55rem/1.25 Georgia,serif; color:var(--ink); margin:.4rem 0}
.card p.cue, .notice p, .empty {font:1rem/1.65 system-ui,sans-serif}
.cue b, blockquote b {font:600 .83rem/1.45 system-ui,sans-serif; color:var(--sea); margin-right:.6rem}
blockquote {margin:1rem 0; background:#eef3ed; padding:.8rem 1rem; border-radius:.35rem}
blockquote p {margin:0; font-size:1.06rem}
.excerpt {margin-top:1rem; padding-bottom:0}
.excerpt article {margin:0; border:none; padding-bottom:0}
.excerpt .pair p {font-size:1.06rem; color:var(--ink)}
.back {font-size:.9rem}
"""


def build(root, out):
    """Write one new HTML report and return only section counts."""
    root = Path(root).expanduser().resolve()
    if root.stat().st_mode & 0o077 or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("Expected an owner-only chapter directory without symlinks")
    method = _method(_single(root / "run.json")["method"])
    cases = sorted(load(root / "alignment/cases.jsonl"), key=lambda c: c["start"])
    proposals = _proposals(root, method, cases)
    original = [line for c in cases for line in c["english"]]
    chapter.replacements(original, cases, list(proposals.values()))
    for case in cases:
        evidence(case)
        if any(type(n) is not int for n in [case["zh_start"], *case["zh_focus"]]):
            raise ValueError("Expected numeric source references")
    notices = []
    groups = _collect(root, method, cases, proposals, notices)
    counts = {name: len(items) for name, items in groups.items()}
    reader.publish(out, _page(method, groups, notices, {method: proposals}))
    return counts


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        build(args.root, args.out)
    except FileExistsError:
        cli.error("Choose a new output file.")
    except (KeyError, ValueError, TypeError, AttributeError, IndexError, OSError):
        cli.error("Check the private chapter records and use a private HTML path outside Git.")


if __name__ == "__main__":
    main()
