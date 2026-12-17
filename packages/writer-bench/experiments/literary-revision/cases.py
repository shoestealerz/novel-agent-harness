"""Select separated passages and locate their actual Chinese source ranges."""
import argparse
import re
from pathlib import Path

from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, digest, load, match, object_schema, options, save, trials

ALIGN = (
    "You are a bilingual Chinese–English textual alignment specialist. " + DATA_RULE +
    "Match each English focus across the entire numbered Chinese chapter. Paragraphs can be merged, split or "
    "reordered. Identify the first and last Chinese paragraph covering the focus, inclusive, excluding material "
    "only in the neighbors where possible. Boundaries can cut across a paragraph. Give a short EXACT substring "
    "of the first and last Chinese paragraphs respectively (prefer 6–12 characters, preserve punctuation) as "
    "first_cue and last_cue. Never use paragraph indices as cues. Mark confidence clear, partial (overlapping "
    "neighbors or loose translation but identifiable) or uncertain (misaligned or missing). Return a brief "
    "English boundary note. No edits or interpretation beyond the correspondence.\n"
)
SCHEMA = object_schema(matches=array_schema(object_schema(
    id=STRING, first=INTEGER, last=INTEGER, first_cue=STRING, last_cue=STRING,
    confidence={"type": "string", "enum": ["clear", "partial", "uncertain"]}, note=STRING,
)))


def windows(paragraphs, budget=165, breaks=()):
    """Partition without splitting long paragraphs or crossing a declared scene break."""
    if budget < 1 or not paragraphs:
        raise ValueError("No passage available")
    result = []
    start = total = 0
    for i, text in enumerate(paragraphs):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Missing paragraph")
        size = len(text.split())
        if i > start and (i in breaks or total >= budget or total + size > budget and total >= budget * 0.75):
            result.append((start, i))
            start, total = i, 0
        total += size
    return result + [(start, len(paragraphs))]


def pick(row, full=False, breaks=()):
    texts = row["english"]
    chapter = row["chapter"]
    chunks = windows(texts, breaks=breaks)
    if not full:
        eligible = [(i, j) for i, j in chunks if 105 <= len(" ".join(texts[i:j]).split()) <= 255]
        halves = [[p for p in eligible if (p[0] >= len(texts) / 2) == late] for late in (False, True)]
        if not all(halves):
            raise ValueError("Missing eligible passage in one chapter half")
        chunks = [min(half, key=lambda p: digest(["scene-1", chapter, p])) for half in halves]
    return [{
        "id": digest(["focus-1", chapter, start, end])[:16], "chapter": chapter, "start": start + 1,
        "english": texts[start:end], "before": texts[max(start - 2, 0):start], "after": texts[end:end + 2],
    } for start, end in chunks]


def job(source, excerpts):
    cards = [{key: e[key] for key in ("id", "english", "before", "after")} for e in excerpts]
    data = {"chapter": [[i, t] for i, t in enumerate(source, 1)], "focuses": cards}
    return ALIGN + compact(data), SCHEMA


def glossary(path):
    """Retain only indexed terms. Commentary and URLs are never used for inference."""
    if not path:
        return []
    result = []
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = [v.strip() for v in line.strip("|").split("|")]
        if len(fields) != 4 or not line.startswith("|"):
            continue
        zh, en, evidence, _ = fields
        refs = re.findall(r"\[EN (\d+)\]", evidence)
        if refs and re.fullmatch(r"[\u3400-\u9fff]{2,30}", zh) and 1 < len(en) <= 75 and "/" not in en:
            result.append((max(map(int, refs)), zh, en))
    return result


def align(focus, source, record, terms):
    i, j = record["first"], record["last"]
    if not (1 <= i <= j <= len(source)):
        raise ValueError("Source indices out of range")
    for pos, key in [(i, "first_cue"), (j, "last_cue")]:
        cue = record[key].strip()
        if not cue or cue not in source[pos - 1]:
            raise ValueError("Source boundary not supported by literal evidence")
    english = " ".join(focus["english"])
    raw = "".join(source[i - 1:j])
    relevant = [[z, e] for ref, z, e in terms if ref < focus["chapter"] and z in raw and e in english]
    start = max(1, i - 2)
    return {
        **focus, "chinese": source[start - 1:j + 2], "zh_start": start, "zh_focus": [i, j],
        "alignment": record, "terms": sorted(relevant, key=lambda pair: -len(pair[0])),
    }


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--chapters", type=Path, required=True)
    parser.add_argument("--glossary", type=Path)
    parser.add_argument("--chapter", type=int, action="append")
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    rows = load(args.chapters)
    if len({r["chapter"] for r in rows}) != len(rows) or len({r["split"] for r in rows}) != 1:
        raise ValueError("Expected one split with unique chapter numbers")
    if args.chapter:
        rows = [r for r in rows if r["chapter"] in args.chapter]
        if len(rows) != len(args.chapter):
            raise ValueError("Unknown or duplicate chapter")
    terms = glossary(args.glossary)
    path = args.chapters.with_name("manifest.json")
    breaks = {}
    if path.exists():
        meta = load(path)[0]["sources"]["english"]["chapters"]
        breaks = {r["chapter"]: r["breaksAfter"] for r in meta}
    selected = [pick(r, args.full, breaks.get(r["chapter"], ())) for r in rows]
    answers = trials(args, [job(row["chinese"], group) for row, group in zip(rows, selected, strict=True)])
    result = []
    concerns = []
    for row, group, answer in zip(rows, selected, answers, strict=True):
        for e, rec in zip(group, match(group, answer["matches"]), strict=True):
            try:
                case = align(e, row["chinese"], rec, terms)
            except ValueError:
                concerns.append(e["id"])
                continue
            if rec["confidence"] == "uncertain":
                concerns.append(e["id"])
            result.append(case)
    if concerns:
        raise ValueError("Check source correspondence for " + ", ".join(concerns))
    save(args.out / "cases.jsonl", result)
    print(compact({"chapters": len(rows), "excerpts": len(result), "partial": sum(
        r["alignment"]["confidence"] == "partial" for r in result)}))


if __name__ == "__main__":
    main()
