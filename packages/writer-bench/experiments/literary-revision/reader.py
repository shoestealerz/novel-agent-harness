"""Build an owner-only offline comparison from aligned cases and proposed readings."""
import argparse
from difflib import SequenceMatcher
from html import escape
from itertools import groupby
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from edit import evidence
from protocol import digest, load, match, private_dir


def text(value, *, optional=False):
    if not isinstance(value, str) or "\r" in value or "\0" in value:
        raise ValueError("Expected text without CR or NUL")
    if not value.strip():
        if optional:
            return ""
        raise ValueError("Expected nonempty text")
    return escape(value)


def versions(cases, files):
    """Check each complete variant against the cases before building any markup."""
    result = {}
    for rows in files:
        ordered = match(cases, rows)
        name = ordered[0]["method"]
        text(name)
        if name in result:
            raise ValueError("Duplicate method")
        for case, row in zip(cases, ordered, strict=True):
            if row["method"] != name or row["input"] != digest(case):
                raise ValueError("Mixed methods or mismatched case digest")
            old, new = case["english"], row["english"]
            if not isinstance(new, list) or len(new) != len(old):
                raise ValueError("Mismatched paragraph count")
            for a, b in zip(old, new, strict=True):
                text(b)
                if a.count("\n") != b.count("\n"):
                    raise ValueError("Mismatched line breaks")
            count = sum(a != b for a, b in zip(old, new, strict=True))
            if type(row["changed"]) is not int or row["changed"] != count:
                raise ValueError("Incorrect change count")
            if row["status"] not in ({"edited"} if count else {"unchanged", "invalid"}) | {
                "review", "partial", "withheld"
            }:
                raise ValueError("Inconsistent proposal status")
        result[name] = {r["id"]: r for r in ordered}
    return result


def highlight(original, proposal):
    """Decorate the two texts independently, preserving every token and space."""
    tokens = r"\w+|\s+|[^\w\s]"
    left, right = (re.findall(tokens, s) for s in (original, proposal))
    old, new = [], []
    for op, i, j, k, m in SequenceMatcher(None, left, right, autojunk=False).get_opcodes():
        for out, words in ((old, left[i:j]), (new, right[k:m])):
            if words:
                piece = escape("".join(words))
                out.append(piece if op == "equal" else f"<mark>{piece}</mark>")
    return "".join(old), "".join(new)


def comparison(case, row, index):
    name = text(row["method"])
    pairs = []
    for n, (a, b) in enumerate(zip(case["english"], row["english"], strict=True), case["start"]):
        original, proposed = highlight(a, b)
        pairs.append(f'<div class="pair"><p data-ref="¶{n} · Original">{original}</p>'
                     f'<p data-ref="¶{n} · {name}">{proposed}</p></div>')
    return (f'<section class="version v{index}"><div class="labels">'
            f'<strong>Original</strong><strong>{name}</strong></div>'
            f'<div class="status">{text(row["status"])} · {row["changed"]} of {len(pairs)} paragraphs changed</div>'
            + "".join(pairs) + "</section>")


def paragraphs(lines, start):
    return "".join(f'<p data-ref="¶{i}">{text(line)}</p>' for i, line in enumerate(lines, start))


def context(before, start, after, end, language):
    if not before and not after:
        return ""
    parts = [f"<details><summary>{language} context</summary>"]
    if before:
        parts.append("<h4>Before</h4>" + paragraphs(before, start - len(before)))
    if after:
        parts.append("<h4>After</h4>" + paragraphs(after, end + 1))
    return "".join(parts) + "</details>"


def span(start, end):
    return f"¶{start}" if start == end else f"¶{start}–{end}"


def passage(case, proposals):
    e = evidence(case)
    start = case["start"]
    end = start + len(case["english"]) - 1
    lo, hi = case["zh_focus"]
    body = [f'<article id="c{case["chapter"]}-p{start}"><h3>English {span(start, end)}</h3>']
    if case["terms"]:
        body.append('<ul aria-label="Names and terms">')
        for zh, en in case["terms"]:
            body.append(f'<li><span lang="zh">{text(zh)}</span> · {text(en)}</li>')
        body.append("</ul>")
    body.append('<div class="layout"><div>')
    for index, rows in enumerate(proposals.values()):
        body.append(comparison(case, rows[case["id"]], index))
    body.append(context(case["before"], start, case["after"], end, "English"))
    body.append(f'</div><aside><strong>Chinese focus {span(lo, hi)}</strong>')
    alignment = case.get("alignment", {})
    if alignment.get("confidence"):
        body.append(f'<div class="status">Alignment · {text(alignment["confidence"])}</div>')
    body.append('<div lang="zh">' + paragraphs(e["zh_focus"], lo) + '</div>')
    body.append(context(e["zh_before"], lo, e["zh_after"], hi, "Chinese"))
    note = text(alignment.get("note", ""), optional=True)
    if note:
        body.append(f'<details><summary>Alignment note</summary><p>{note}</p></details>')
    return "".join(body) + "</aside></div></article>"


def render(cases, files):
    if not cases or not files:
        raise ValueError("Expected cases and proposed readings")
    for case in cases:
        numbers = (case["chapter"], case["start"], case["zh_start"], *case["zh_focus"])
        if any(type(n) is not int or n < 1 for n in numbers):
            raise ValueError("Invalid chapter or paragraph number")
        if not all(isinstance(case[k], list) for k in ("before", "after", "terms")):
            raise ValueError("Invalid context")
        if len(case["before"]) >= case["start"]:
            raise ValueError("Context precedes chapter")
        for s in case["english"]:
            text(s)
    ordered = sorted(cases, key=lambda c: (c["chapter"], c["start"]))
    proposals = versions(ordered, files)
    choices, selectors = [], []
    for i, name in enumerate(proposals):
        checked = " checked" if i == 0 else ""
        choices.append(f'<label><input type="radio" name="method" id="m{i}"{checked}>{text(name)}</label>')
        selectors.append(f'.tools:has(#m{i}:checked) ~ main .version:not(.v{i}) {{display:none}}')

    chapters, links = [], []
    for number, group in groupby(ordered, key=lambda c: c["chapter"]):
        rows = list(group)
        cursor = 1
        full = not rows[-1]["after"]
        for case in rows:
            if case["start"] < cursor:
                raise ValueError("Overlapping English passages")
            full &= cursor == case["start"]
            cursor = case["start"] + len(case["english"])
        coverage = "Full chapter" if full else "Selected excerpts"
        links.append(f'<a href="#c{number}">{number}</a>')
        anchors = "".join(f'<a href="#c{number}-p{r["start"]}">¶{r["start"]}</a>' for r in rows)
        chapters.append(f'<section id="c{number}"><h2>Chapter {number} <small>{coverage}</small></h2>'
                        f'<nav aria-label="English passages">{anchors}</nav>')
        chapters.extend(passage(case, proposals) for case in rows)
        chapters.append("</section>")

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Literary revision · Private comparison</title>
<style>{CSS}
{"".join(selectors)}</style></head>
<body><header id="top"><small>Private comparison</small><h1>Literary revision</h1>
<nav aria-label="Chapters"><strong>Chapters</strong>{"".join(links)}</nav></header>
<div class="tools"><div class="methods" role="radiogroup" aria-label="Compare with"><strong>Compare</strong>{"".join(choices)}</div>
<label><input type="checkbox" id="marks" checked>Highlight edits</label>
<label><input type="checkbox" id="source" checked>Chinese</label>
<a href="#top">Contents ↑</a></div>
<main>{"".join(chapters)}</main></body></html>
"""


def publish(path, page):
    path = Path(path)
    if path.suffix.lower() != ".html":
        raise ValueError("Expected an HTML output path")
    directory = private_dir(path.parent)
    with NamedTemporaryFile(dir=directory) as f:
        f.write(page.encode("utf-8"))
        f.flush()
        os.link(f.name, directory / path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--proposals", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        publish(args.out, render(load(args.cases), [load(p) for p in args.proposals]))
    except FileExistsError:
        parser.error("Choose a new output file")
    except (ValueError, TypeError, AttributeError, KeyError, OSError):
        parser.error("Check case and proposal integrity and use a private output directory outside Git")


CSS = """
* {box-sizing:border-box}
:root {--ink:#202e2c; --sea:#136459; --rule:#d7dbd0; --muted:#52645f; scroll-padding-top:5rem}
body {margin:auto; max-width:98rem; background:#fbfaf6; color:var(--ink);
      font:1rem/1.5 system-ui,sans-serif; overflow-wrap:anywhere}
header,main,.tools {padding-inline:clamp(1rem,4vw,4rem)}
header {padding-block:2rem 1.4rem}
h1,h2 {font:normal 2.1rem/1.1 Georgia,serif; margin:0 0 1rem; letter-spacing:-.025em}
h1 {font-size:clamp(2.4rem,5vw,4rem); margin-top:.2rem}
h2 {margin-top:2.5rem}
small,strong,h3,h4 {font:650 .78rem/1.5 system-ui,sans-serif; color:var(--sea); letter-spacing:.06em}
small {text-transform:uppercase; letter-spacing:.14em}
h2 small {margin-left:.7rem; color:var(--muted)}
a,summary {color:var(--sea); text-underline-offset:.22em}
nav,.tools,.methods,ul {display:flex; flex-wrap:wrap; gap:.5rem; align-items:center}
nav a {padding:.25rem .66rem; border:1px solid var(--rule); border-radius:5px; text-decoration:none}
nav a:hover,label:hover {background:#e7eee8}
.tools {position:sticky; top:0; z-index:1; background:#fffefb; padding-block:.65rem;
        border-block:1px solid var(--rule); flex-wrap:nowrap; white-space:nowrap}
.methods {flex-wrap:nowrap; overflow-x:auto; min-width:5rem}
.tools a {margin-left:auto}
label,.tools a,nav a,summary {font-size:.9rem; font-weight:550; cursor:pointer}
label {display:flex; align-items:center; gap:.45rem; padding:.45rem .7rem; border-radius:6px}
input {accent-color:var(--sea); margin:0; width:1rem; height:1rem}
label:has(:checked[type=radio]) {background:var(--sea); color:white}
.tools:has(#marks:not(:checked)) ~ main mark {background:none}
.tools:has(#source:not(:checked)) ~ main aside {display:none}
.tools:has(#source:not(:checked)) ~ main .layout {grid-template-columns:1fr; max-width:72rem}
article {padding:1.4rem 0 2rem; margin-top:1rem; border-top:1px solid var(--rule)}
h3 {margin:0 0 1rem; font-size:.95rem}
ul {padding:0; margin:0 0 1.2rem; list-style:none}
li {font-size:.92rem; padding:.22rem .6rem; border-radius:5px; background:#e9eee6}
.layout,.labels,.pair {display:grid; gap:clamp(1.4rem,3vw,3.5rem)}
.layout {grid-template-columns:minmax(0,2fr) minmax(0,1fr)}
.labels,.pair {grid-template-columns:repeat(2,minmax(0,1fr))}
.labels strong:last-child {color:var(--sea)}
.labels strong:first-child {color:#824728}
.status {color:var(--muted); font-size:.83rem; margin:.15rem 0 1.3rem}
p {margin:0 0 1.3rem; font:1.16rem/1.7 Georgia,"Songti SC",serif; white-space:pre-wrap}
p[data-ref]::before {content:attr(data-ref); display:block; color:var(--muted);
    font:500 .73rem/1.6 system-ui,sans-serif; letter-spacing:.04em}
mark {background:#f7e1cb; color:inherit}
.pair p:last-child mark {background:#c5ebdf}
aside {border-left:1px solid var(--rule); padding-left:clamp(1rem,2vw,2.2rem)}
aside p,details p {font-size:1.06rem; line-height:1.85}
details {border-top:1px solid var(--rule); padding-block:.7rem}
details p {color:var(--muted)}
@media (max-width:68rem) {
  .layout {grid-template-columns:1fr}
  aside {border:0; padding:.9rem 1.1rem; background:#f0f1eb; border-radius:6px}
}
@media (max-width:42rem) {
  :root {scroll-padding-top:7rem}
  .tools {flex-wrap:wrap; gap:.2rem; padding-block:.4rem}
  .methods {flex:1 1 100%}
  label,.tools a {padding:.4rem; font-size:.82rem}
  .pair {display:block; border-bottom:1px dotted var(--rule); margin-bottom:1rem}
  .labels {display:none}
  h2 small {display:block; margin:.5rem 0}
  p {font-size:1.1rem}
}
@media print {
  .tools,nav {display:none}
  .pair {break-inside:avoid}
}
"""

if __name__ == "__main__":
    main()
