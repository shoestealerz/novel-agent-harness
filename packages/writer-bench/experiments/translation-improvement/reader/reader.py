"""Create a private, offline reading copy of matched revision runs."""

import argparse
import base64
import difflib
import hashlib
import json
import os
from pathlib import Path
import re


def require(ok, message):
    if not ok:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and value.strip()


def load_run(path):
    records = {}
    target = None
    with path.open(encoding="utf-8") as lines:
        for i, line in enumerate(lines, 1):
            row = json.loads(line)
            task, response = row["task"], row["response"]
            uid = task["id"]
            require(nonempty(uid) and uid not in records, f"Missing or duplicate task at line {i}")
            require(not row.get("error") and type(row["trial"]) is int and row["trial"] == 0,
                    f"Failed record or unexpected trial at line {i}")
            require(response["taskId"] == uid and isinstance(response["text"], str), f"Response mismatch at line {i}")
            require(task["job"] == "revise" and task["authority"] == "propose", "Expected proposal-only revision tasks")
            target = target or row["targetId"]
            require(nonempty(target) and row["targetId"] == target, "Expected one target per file")
            records[uid] = (task, response)
    require(records, "Empty run")
    return target, records


def difference(original, proposed):
    """A one-part span is shared. A two-part span holds the old and new text."""
    if original == proposed:
        return None
    old, new = (re.findall(r"\w+|\s+|[^\w\s]", s) for s in (original, proposed))
    spans = []
    for op, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        before = "".join(old[a:b])
        spans.append([before] if op == "equal" else [before, "".join(new[c:d])])
    return spans


def proposal(draft, response):
    text = response["text"]
    status = response.get("metadata", {}).get("status", "")
    lines = text.split("\n")
    if status in ("incomplete", "unaligned") or len(lines) != len(draft) or any(not line.strip() or "\r" in line for line in lines):
        return {"status": "incomplete" if status == "incomplete" or not text.strip() else "unaligned", "block": text}
    require(status in ("", "invalid", "withheld", "partial", "edited", "unchanged"), "Unknown revision status")
    if status in ("invalid", "withheld", "unchanged"):
        require(lines == draft, "Expected unchanged text for this status")
    return {"status": status, "diffs": [difference(a, b) for a, b in zip(draft, lines)]}


def window(task, responses):
    refs = task["contextSpec"]["focusRefs"]
    context = task["context"]
    require(isinstance(refs, list) and refs and isinstance(context, list), "Missing focus or context")
    require(len({p["ref"] for p in context}) == len(context), "Duplicate context reference")
    paragraphs = [p for p in context if p["kind"] == "manuscript"]
    require(refs == [p["ref"] for p in paragraphs] and re.fullmatch(r"p[1-9][0-9]*", refs[0]), "Invalid paragraph order")
    start = int(refs[0][1:])
    require(all(ref == f"p{start + i}" for i, ref in enumerate(refs)), "Noncontiguous paragraph IDs")
    draft = [p["text"] for p in paragraphs]
    require(all(nonempty(s) and not re.search(r"[\r\n]", s) for s in draft), "Invalid English paragraph")
    source = next((p for p in context if p["ref"] == "source-zh"), None)
    if source:
        require(source["kind"] == "story_state" and nonempty(source["text"]), "Invalid Chinese evidence")
    meta = task["metadata"]
    require(all(type(meta[k]) is int for k in ("chapter", "index", "chunks")), "Invalid window metadata")
    require(meta["chapter"] > 0 and 0 <= meta["index"] < meta["chunks"], "Window outside chapter")
    require(nonempty(meta["corpus"]) and nonempty(meta["split"]) and meta["coverage"] in ("sample", "full"), "Invalid chapter")
    header = {k: meta[k] for k in ("chapter", "corpus", "split", "coverage", "chunks")}
    header["source"] = source["text"] if source else ""
    return header, {
        "index": meta["index"], "start": start, "draft": draft,
        "versions": [proposal(draft, r) for r in responses],
    }


def compare(paths):
    require(2 <= len(paths) <= 3, "Supply two or three records files")
    targets, runs = zip(*(load_run(path) for path in paths))
    require(len(set(targets)) == len(targets), "Targets must be distinct")
    require(all(run.keys() == runs[0].keys() for run in runs), "Missing or extra tasks")
    chapters = {}
    for uid, (task, _) in runs[0].items():
        signatures = {json.dumps(run[uid][0], sort_keys=True, allow_nan=False) for run in runs}
        require(len(signatures) == 1, "Task contents differ across targets")
        header, part = window(task, [run[uid][1] for run in runs])
        chapter = chapters.setdefault((header["corpus"], header["chapter"]), (header, []))
        require(chapter[0] == header, "Inconsistent chapter metadata or source evidence")
        chapter[1].append(part)
    result = []
    for _, (header, parts) in sorted(chapters.items()):
        parts.sort(key=lambda p: p["index"])
        previous, end = -1, 0
        for part in parts:
            require(part["index"] > previous and part["start"] > end, "Repeated window or overlapping paragraphs")
            missing = part["index"] - previous - 1
            if not missing:
                require(part["start"] == end + 1, "Paragraph gap between adjacent windows")
            else:
                require(part["start"] > end + missing, "Missing window without a paragraph gap")
            previous, end = part["index"], part["start"] + len(part["draft"]) - 1
        result.append({**header, "windows": parts})
    return {"targets": targets, "chapters": result}



STYLE = """
:root{--ink:#252e2a;--green:#175e50;--line:#dcded8;--muted:#5f6b64;--paper:#fcfbf7;--size:19px;
 --serif:Georgia,"Iowan Old Style",serif;color:var(--ink);background:var(--paper);
 font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
:root[data-size="0"]{--size:17px}:root[data-size="2"]{--size:22px}:root[data-size="3"]{--size:25px}
*{box-sizing:border-box}
body{max-width:1280px;margin:auto;padding:0 clamp(18px,5vw,66px) 70px;overflow-wrap:anywhere}
header,nav,.row,.bar,.tools,.arrows,.size,.modes,label{display:flex;align-items:center;gap:10px}
header,.bar,.tools,footer{justify-content:space-between}
header{padding:22px 0;border-bottom:1px solid var(--line);color:var(--green)}
.brand{font: bold 20px var(--serif);letter-spacing:-.5px}
small,.hint,.intro,footer{font-size:13px;color:var(--muted)}
small:before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:#4d8874;margin-right:7px}
.bar{padding:36px 0 24px;align-items:end;flex-wrap:wrap}
.intro,.head,.label{font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.12em}
h1{font:normal clamp(36px,4vw,50px)/1.15 var(--serif);margin:6px 0 0;letter-spacing:-.025em}
button,select{color:inherit;cursor:pointer;background:transparent;border:1px solid var(--line);
 border-radius:8px;min-height:40px;padding:0 13px;font:inherit;font-size:14px}
select{min-width:0;max-width:225px;background:white}
button:disabled{opacity:.35;cursor:default}
button:hover:enabled,select:hover{background:#e8eee9}
:focus-visible{outline:3px solid #3c8272;outline-offset:3px}
.arrows,.size{gap:5px}.arrows button,.size button{padding:0;width:40px}
.arrows button{font-size:19px}
.tools{position:sticky;z-index:1;top:0;background:var(--paper);padding:11px 0;gap:12px;flex-wrap:wrap;border-block:1px solid var(--line)}
.modes,.size{gap:4px}
.modes button,.size button{border-color:transparent;font-weight:500}
button[aria-pressed=true],button[aria-pressed=true]:hover:enabled{color:white;background:var(--green)}
#edition{color:var(--green);font-weight:600;text-transform:capitalize}
.size{border-left:1px solid var(--line);padding-left:10px}
#status{margin:14px 0 30px;font-size:14px;color:var(--muted)}
#status.warning,.notice{color:#83441f}
.head,.pair{display:grid;grid-template-columns:1fr 1fr;column-gap:6%;position:relative}
.head,.label{color:var(--muted);padding-bottom:12px}
.head span:last-child,.label.accent{color:var(--green)}
.pair{align-items:baseline;padding:9px 0}
p{font:normal var(--size)/1.72 var(--serif);margin:0;white-space:pre-wrap}
del,ins{border-radius:2px;text-decoration:none;box-decoration-break:clone}
del{background:#f7e6d9;color:#843f27;text-decoration:line-through;text-decoration-color:#b07558}
ins{background:#dcefe3;color:#145542;border-bottom:1px solid #98cbb2}
.ref{position:absolute;width:5%;left:47.5%;text-align:center;font:12px/1.5 ui-monospace,monospace;
 font-variant-numeric:tabular-nums;color:#738077;top:calc(9px + var(--size) * .42)}
.seam,.notice,.gap{font-size:12px;line-height:1.6}
.seam{border-top:1px solid var(--line);padding:10px 0 5px;color:var(--muted);margin-top:22px}
.head+.seam{margin-top:0}
.notice,.gap{margin:10px 0;background:#fbefd9;border-left:3px solid #bf7743;padding:9px 12px;font-size:14px}
.gap{text-align:center;color:#754828}
#page.read{max-width:680px;margin:auto}
#page.read p,.source p,details p{margin:0 0 1em}
#page.source{display:grid;grid-template-columns:1fr 1fr;gap:6%}
details{position:sticky;top:94px;align-self:start;max-height:calc(100dvh - 120px);overflow:auto;
 background:#f3f3eb;border-radius:10px;padding:18px 23px}
summary{cursor:pointer;color:var(--green);font-weight:600}
details .hint{margin:9px 0 18px}
details p{font-family:"Songti SC","Noto Serif CJK SC",serif;line-height:1.95}
.label{display:none}
footer{display:flex;gap:10px;flex-wrap:wrap;margin-top:36px;border-top:1px solid var(--line);padding-top:18px}
footer a{color:var(--green)}
[hidden]{display:none!important}
@media(max-width:760px){
 header{padding:12px 0}.brand{font-size:17px;gap:7px}small span{display:none}.bar{padding:16px 0 12px;gap:12px}
 .arrows{width:100%}.arrows select{flex:1;max-width:none;min-width:0}
 .tools{gap:6px;padding:7px 0}.tools>.row{width:100%;justify-content:space-between}
 .modes{width:100%;gap:2px}.modes button{flex:auto;padding:0 6px;font-size:13px}
 #edition{max-width:min(calc(100vw - 206px),225px)}.size{padding:0;border:none}
 #status{margin:12px 0;font-size:13px}
 .head,.same p:last-child{display:none}.label{display:block;padding-bottom:4px}
 .same .label{display:none}.pair{display:block;padding:9px 0 9px 25px}.pair p+p{margin-top:12px}
 .ref{width:20px;left:0;top:9px;text-align:left;font-size:11px}
 .same .ref{top:calc(9px + var(--size) * .42)}
 .seam{margin-top:14px}#page.source{display:block}details{position:static;max-height:50dvh;margin:0 0 20px}
}
@media print{header,.tools,.arrows,footer{display:none}.pair{break-inside:avoid}details{position:static;max-height:none}}
"""

BODY = """
<header id="top">
  <div class="row brand"><svg width="27" height="25" viewBox="0 0 28 26" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round">
    <path d="M14 23C11 20 6 19 2 19V4c5 0 9 1 12 4 3-3 7-4 12-4v15c-5 0-9 1-12 4ZM14 8v15M6 9l4 1.5M6 13l4 1.5"/>
  </svg>Novel Harness</div>
  <small>Private <span>reading </span>copy</small>
</header>
<div class="bar">
  <div><div id="book" class="intro"></div><h1 id="title"></h1></div>
  <nav class="arrows" aria-label="Chapter navigation">
    <button id="prev" aria-label="Previous chapter">←</button>
    <select aria-label="Choose chapter" id="chapter"></select>
    <button id="next" aria-label="Next chapter">→</button>
  </nav>
</div>
<div class="tools">
  <nav class="modes" aria-label="Views">
    <button id="compare">Compare</button>
    <button id="changes">Changes</button>
    <button id="read">Read</button>
    <button id="source">Chinese</button>
  </nav>
  <div class="row">
    <label class="hint">Proposal<select id="edition"></select></label>
    <div class="size">
      <button id="smaller" aria-label="Decrease text size">A−</button>
      <button id="larger" aria-label="Increase text size">A+</button>
    </div>
  </div>
</div>
<div id="status" role="status"></div>
<main id="page"></main>
<footer><span>Read-only · Original files unchanged</span><a href="#top">Back to top ↑</a></footer>
<noscript>Enable JavaScript to read this offline comparison.</noscript>
"""


SCRIPT = """
"use strict";
const el = id => document.getElementById(id);
const {chapters, targets} = JSON.parse(el("data").textContent);
const page = el("page"), chapter = el("chapter"), edition = el("edition");
const modes = ["compare", "changes", "read", "source"];
const messages = {
  invalid: "Proposal failed validation. Showing the original window.",
  withheld: "Changes withheld for review. Showing the original window.",
  partial: "Some edits were withheld for review.",
  incomplete: "Incomplete response. No paragraph alignment is available.",
  unaligned: "Paragraphs do not align. Compare the entire window."
};
const book = c => c.corpus === "ri" ? "Reverend Insanity" : c.corpus === "ml" ? "Mirror Legacy" : c.corpus;
const label = (n, word) => n + " " + word + (n === 1 ? "" : "s");
let mode = "compare", size = 1;

function make(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function pair(ref, spans, name, same) {
  const row = make("div", same ? "pair same" : "pair");
  row.append(make("span", "ref", ref));
  for (const side of [0, 1]) {
    const p = make("p");
    p.append(make("span", "label" + (side ? " accent" : ""), side ? name : "Input"));
    for (const part of spans) {
      if (part.length === 1) p.append(part[0]);
      else if (part[side]) p.append(make(side ? "ins" : "del", "", part[side]));
    }
    row.append(p);
  }
  return row;
}

function render(restore = false) {
  const top = document.querySelector(".tools").getBoundingClientRect();
  const anchor = restore && top.top <= 0 &&
    [...page.querySelectorAll("[data-paragraph]")].find(p => p.getBoundingClientRect().bottom > top.bottom);
  const i = chapter.selectedIndex, j = edition.selectedIndex, c = chapters[i], name = targets[j];
  const full = c.coverage === "full" && c.windows.length === c.chunks;
  if (!c.source && mode === "source") mode = "compare";
  const parallel = mode === "compare" || mode === "changes";
  el("title").textContent = "Chapter " + c.chapter;
  el("book").textContent = book(c) + " · " + c.split;
  el("prev").disabled = i === 0;
  el("next").disabled = i === chapters.length - 1;
  el("source").hidden = !c.source;
  for (const id of modes) el(id).setAttribute("aria-pressed", mode === id);
  page.className = mode;
  page.replaceChildren();
  const body = make("section");
  if (mode === "source") {
    const source = make("details");
    source.open = true;
    source.append(make("summary", "", "Chinese source"),
      make("div", "hint", "Chapter evidence. Paragraphs may be split or merged in English."));
    if (c.corpus === "ml" && c.chapter === 1646)
      source.append(make("div", "notice", "This chapter’s source alignment needs verification."));
    for (const line of c.source.split("\\n")) {
      const p = make("p", "", line);
      p.lang = "zh";
      source.append(p);
    }
    page.append(source);
  }
  page.append(body);
  if (parallel) {
    const head = make("div", "head");
    head.append(make("span", "", "English input"), make("span", "", name));
    body.append(head);
  }
  let changed = 0, unaligned = 0, review = 0, previous = -1, paragraphs = 0;
  function gap(end) {
    const count = end - previous - 1;
    if (count > 0) body.append(make("div", "gap", label(count, "window") + " omitted from this excerpt"));
  }
  for (const w of c.windows) {
    gap(w.index);
    previous = w.index;
    const v = w.versions[j], note = messages[v.status];
    const edits = v.diffs ? v.diffs.filter(Boolean).length : 0;
    const end = w.start + w.draft.length - 1;
    const range = end === w.start ? "Paragraph " + end : "Paragraphs " + w.start + "–" + end;
    paragraphs += w.draft.length;
    changed += edits;
    if (!v.diffs) unaligned++;
    else if (note) review++;
    if (mode === "changes" && !edits && !note) continue;
    if (parallel || note) body.append(make("div", "seam", "Window " + (w.index + 1) + " of " + c.chunks + " · " + range));
    if (note) body.append(make("div", "notice", note));
    if (!v.diffs) {
      const output = v.block || "No completed text returned.";
      if (parallel) {
        const row = make("div", "pair");
        for (const [heading, text] of [["Input", w.draft.join("\\n\\n")], [name, output]]) {
          const p = make("p");
          p.append(make("span", "label", heading), text);
          row.append(p);
        }
        body.append(row);
      } else body.append(make("p", "", output));
      continue;
    }
    w.draft.forEach((line, k) => {
      const diff = v.diffs[k];
      if (mode === "changes" && !diff) return;
      const p = parallel ? pair(w.start + k, diff || [[line]], name, !diff)
                         : make("p", "", diff ? diff.map(part => part.at(-1)).join("") : line);
      p.dataset.paragraph = w.start + k;
      body.append(p);
    });
  }
  gap(c.chunks);
  if (mode === "changes" && !changed && !unaligned)
    body.append(make("p", "hint", "No paragraph changes in the displayed text."));
  const status = [
    !full ? "Excerpt" : unaligned ? "Incomplete comparison" : "Full chapter",
    c.windows.length + "/" + c.chunks + " windows", label(paragraphs, "paragraph"),
    changed + (unaligned ? " aligned changes" : " changed")
  ];
  if (unaligned) status.push(label(unaligned, "unaligned window"));
  if (review) status.push(label(review, "window") + " with edits withheld or invalid");
  el("status").textContent = status.join("  ·  ");
  el("status").className = !full || unaligned || review ? "warning" : "";
  if (anchor) {
    const next = [...page.querySelectorAll("[data-paragraph]")].find(p => +p.dataset.paragraph >= +anchor.dataset.paragraph);
    if (next) window.scrollBy(0, next.getBoundingClientRect().top - top.bottom - 12);
    else window.scrollTo(0, 0);
  }
}

function resize(step) {
  size += step;
  document.documentElement.dataset.size = size;
  el("smaller").disabled = size === 0;
  el("larger").disabled = size === 3;
}
function switchChapter(step) {
  chapter.selectedIndex += step;
  render();
  window.scrollTo(0, 0);
}
chapters.forEach(c => chapter.add(new Option(book(c) + " · " + c.chapter)));
targets.forEach(name => edition.add(new Option(name)));
edition.selectedIndex = targets.length - 1;
for (const id of modes) el(id).onclick = () => { mode = id; render(true); };
el("prev").onclick = () => switchChapter(-1);
el("next").onclick = () => switchChapter(1);
el("smaller").onclick = () => resize(-1);
el("larger").onclick = () => resize(1);
chapter.onchange = () => switchChapter(0);
edition.onchange = () => render(true);
render();
"""


def checksum(content):
    return base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()


def render(data):
    # JSON data never becomes markup, even if a character quotes a closing script tag.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{checksum(SCRIPT)}'; style-src 'sha256-{checksum(STYLE)}'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Novel Harness · Private reading copy</title>
<style>{STYLE}</style></head><body>
{BODY}
<script id="data" type="application/json">{payload}</script>
<script>{SCRIPT}</script>
</body></html>
"""


def write_reader(paths, out):
    destination = out.parent.resolve() / out.name
    require(out.suffix.lower() == ".html", "Use a new .html file")
    require(not any((p / ".git").exists() for p in destination.parents), "Choose a private location outside Git")
    data = compare(paths)
    page = render(data).encode("utf-8")
    with open(destination, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as handle:
        handle.write(page)
    return {"chapters": len(data["chapters"]), "targets": len(data["targets"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path, nargs="+")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(write_reader(args.records, args.out)))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    except (KeyError, TypeError, AttributeError):
        parser.error("Malformed revision record")


if __name__ == "__main__":
    main()
