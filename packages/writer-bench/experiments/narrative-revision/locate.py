"""Locate likely chapter correspondences using anonymous opening and closing excerpts."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

import bootstrap
from accounting import INVALID, require
from baseline import resume
from inference import _check
from protocol import DATA_RULE, STRING, array_schema, compact, digest, groups, match, object_schema
from protocol import options, private_dir, save, trials
from verify import _rows

LIMIT = 45
CUES = ("en_start", "en_end", "zh_start", "zh_end")
FAILURES = {"missing", "ambiguous", "unsupported", "oversized", "unreadable", "xml",
            "heading", "markup", "boundaries", "empty", "misnumbered"}
HEADING = re.compile(r"^\s*(?:chapter\s+\d+\b|第[\d零〇一二三四五六七八九十百千万两]+章)", re.I | re.M)
PROMPT = (
    "Find translations by content alone. For every English id independently, consider only its eligible "
    "Chinese ids. Compare opening to opening and ending to ending, allowing natural translation and "
    "different paragraph breaks. Look for a distinctive action, image or exchange at each edge. Names, "
    "setting, repeated formulas, order in the list and continuation of the same scene cannot establish "
    "a match. Never assume a sequence, force a pairing or infer one answer from another. "
    "Return one match per English id. Use exact only when both edges independently correspond to the "
    "same unique candidate. Set source to that id. Copy four short exact quotes, each from a single "
    "corresponding start or end excerpt. The two opening quotes must describe the same event, as must "
    "the two closing quotes. Choose different, nonoverlapping events near opposite ends. Prefer 5–12 "
    "English words and 8–18 Chinese characters each, with exact punctuation and no added quotation marks. "
    "Use partial if just one edge matches, boundaries drift or there is uncertainty. Supply a candidate "
    "id if supported, otherwise an empty source. Use absent and an empty source if none corresponds. "
    "Leave unsupported quotes empty. Do not edit, translate or add explanations. " + DATA_RULE + "\n"
)
SCHEMA = object_schema(matches=array_schema(object_schema(
    id=STRING, source=STRING, status={**STRING, "enum": ["exact", "partial", "absent"]},
    **{k: STRING for k in CUES},
)))


def edges(paragraphs, limit):
    """Return the literal first and last characters of newline-joined body text."""
    if type(limit) is not int or limit <= 0:
        raise ValueError("Invalid excerpt limit")
    text = "\n".join(paragraphs)
    return text[:limit], text[-limit:]


def supported(paragraphs, start_cue, end_cue, limit):
    """Check literal evidence on opposite edges, including texts shorter than two excerpts."""
    if limit not in (450, 240):
        return False
    start, end = edges(paragraphs, limit)
    cues = start_cue, end_cue
    for cue, edge in zip(cues, (start, end)):
        if not isinstance(cue, str) or not cue.strip() or cue != cue.strip() or cue not in edge or "\n" in cue:
            return False
        if limit == 240:
            if len(re.findall(r"[\u3400-\u9fff]", cue)) < 4:
                return False
        elif len(re.findall(r"[A-Za-z]+(?:[’'-][A-Za-z]+)*", cue)) < 3:
            return False
    if len({re.sub(r"\W", "", cue).casefold() for cue in cues}) != 2:
        return False
    text = "\n".join(paragraphs)
    a, b = text.find(start_cue), text.rfind(end_cue)
    return (a + len(start_cue) <= b and 2 * a + len(start_cue) < len(text)
            and 2 * b + len(end_cue) > len(text))


def edition(path):
    records = _rows(path)
    require(1 <= len(records) <= 120)
    index = {}
    for row in records:
        n = row["chapter"]
        require(type(n) is int and n > 0 and (not index or n == max(index) + 1))
        if row["status"] == "ok":
            require(set(row) == {"chapter", "status", "sha256", "paragraphs"})
            require(re.fullmatch(r"[0-9a-f]{64}", row["sha256"]))
            lines = row["paragraphs"]
            require(isinstance(lines, list) and lines and all(
                isinstance(s, str) and s.strip() and "\r" not in s and "\0" not in s
                and not HEADING.search(s) for s in lines))
        else:
            require(set(row) == {"chapter", "status"} and row["status"] in FAILURES)
        index[n] = row
    return index


def _card(row, limit):
    start, end = edges(row["paragraphs"], limit)
    token = digest(["locate-1", limit, row["chapter"], row["sha256"]])[:16]
    # Even the anonymous IDs contain no digits that could suggest a chapter number.
    return {"id": token.translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop")),
            "start": start, "end": end}


def _batches(eligible, batch):
    pending, pool = {}, set()
    for n, candidates in eligible.items():
        for part in groups(sorted(candidates), LIMIT):
            if n in pending or len(pending) == batch or len(pool.union(part)) > LIMIT:
                yield pending, sorted(pool)
                pending, pool = {}, set()
            pending[n] = part
            pool.update(part)
    if pending:
        yield pending, sorted(pool)


def _assess(answer, allowed, candidates, target, chinese):
    status, key = answer["status"], answer["source"]
    if key and key not in allowed:
        return "unknown_source"
    if status == "absent":
        return "conflicting_absence" if key or any(answer[k] for k in CUES) else "absent"
    if status == "partial":
        return "partial"
    if not key:
        return "unknown_source"
    if not supported(target["paragraphs"], answer["en_start"], answer["en_end"], 450):
        return "english_evidence"
    hits = [k for k in candidates if supported(chinese[k]["paragraphs"], answer["zh_start"], answer["zh_end"], 240)]
    if key not in hits:
        return "chinese_evidence"
    return "exact" if len(hits) == 1 else "ambiguous_source"


def run(args, runner=None):
    require(all(type(n) is int and n >= 1 for n in (args.start, args.end, args.batch, args.radius, args.workers)))
    require(0 <= args.retry_failed <= 4 and args.start <= args.end)
    english, source = edition(args.english), edition(args.chinese)
    require(args.start in english and args.end in english)
    numbers = range(args.start, args.end + 1)
    targets = {n: _card(english[n], 450) for n in numbers if english[n]["status"] == "ok"}
    cards, chinese = {}, {}
    for row in source.values():
        if row["status"] == "ok" and args.start - args.radius <= row["chapter"] <= args.end + args.radius:
            card = _card(row, 240)
            require(card["id"] not in cards)
            cards[card["id"]] = card
            chinese[card["id"]] = row
    by_id = {card["id"]: n for n, card in targets.items()}
    require(len(by_id) == len(targets) and not by_id.keys() & cards.keys())
    eligible = {n: [key for key, row in chinese.items() if abs(n - row["chapter"]) <= args.radius]
                for n in targets}
    jobs, batches = [], []
    for pending, pool in _batches(eligible, args.batch):
        queries = sorted((dict(targets[n], eligible=ids) for n, ids in pending.items()), key=lambda q: q["id"])
        payload = {"english": queries, "chinese": [cards[key] for key in pool]}
        jobs.append((PROMPT + compact(payload), SCHEMA))
        batches.append(queries)

    out = private_dir(args.out)
    require(not (out / "calls").is_symlink())
    published = any((out / f).exists() for f in ("matches.jsonl", "evidence.jsonl"))
    if published or (out / "plan.json").exists():
        require((out / "search.json").is_file())
    if published and jobs:
        require(all((out / f).is_file() for f in ("plan.json", "usage.json")))
    if not jobs:
        require(not any((out / f).exists() for f in ("plan.json", "usage.json", "calls")))
    save(out / "search.json", [{
        "english": digest(english), "chinese": digest(source), "start": args.start, "end": args.end,
        "radius": args.radius, "batch": args.batch, "targets": by_id,
        "candidates": {key: row["chapter"] for key, row in chinese.items()},
    }])
    replies = trials(args, jobs, runner or resume) if jobs else []
    evidence = defaultdict(list)
    for i, (queries, reply) in enumerate(zip(batches, replies, strict=True)):
        _check(SCHEMA, reply)
        for query, answer in zip(queries, match(queries, reply["matches"]), strict=True):
            n = by_id[query["id"]]
            assessment = _assess(answer, query["eligible"], eligible[n], english[n], chinese)
            evidence[n].append({"job": i, "assessment": assessment, "answer": answer})

    records = []
    for n in numbers:
        record = {"chapter": n, "input": english[n].get("sha256"), "source": None, "source_sha256": None,
                  "radius": args.radius, "status": "absent" if n in targets else "missing"}
        findings = [r for r in evidence[n] if r["assessment"] != "absent"]
        if findings:
            # A split search must have one supported hit and no rival, partial or invalid claim.
            status = findings[0]["assessment"]
            record["status"] = status if len(findings) == 1 and status in ("exact", "partial") else "unsupported"
            if record["status"] == "exact":
                answer = findings[0]["answer"]
                row = chinese[answer["source"]]
                record.update(source=row["chapter"], source_sha256=row["sha256"], **{k: answer[k] for k in CUES})
        records.append(record)
    save(out / "evidence.jsonl", [{"chapter": n, "checks": evidence[n]} for n in numbers])
    save(out / "matches.jsonl", records)
    return records


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check the edition files, range, private directory and location receipts")


def parser():
    cli = options(Parser(prog="locate.py", description=__doc__))
    for name in ("english", "chinese"):
        cli.add_argument("--" + name, required=True, type=Path)
    for name in ("start", "end"):
        cli.add_argument("--" + name, required=True, type=int)
    cli.add_argument("--radius", type=int, default=18)
    cli.add_argument("--batch", type=int, default=3)
    return cli


def main():
    cli = parser()
    try:
        records = run(cli.parse_args())
    except (*INVALID, RuntimeError):
        cli.error("")
    print(compact(dict(Counter(r["status"] for r in records))))


if __name__ == "__main__":
    main()
