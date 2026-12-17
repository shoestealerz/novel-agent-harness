"""Review layout, quotation, terminology and continuity changes without editing text."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
import unicodedata

from edit import evidence
from protocol import compact, digest, load, match, save


def inspect_versions(cases, proposals):
    """Return one private diagnostic record per case in input order."""
    ordered = match(cases, proposals)
    if not cases or not ordered[0]["method"]:
        raise ValueError("Expected a nonempty proposal set")

    records = []
    chapters = defaultdict(dict)
    for case, proposal in zip(cases, ordered, strict=True):
        if proposal["input"] != digest(case) or proposal["method"] != ordered[0]["method"]:
            raise ValueError("Mismatched case or mixed proposal methods")
        chapter, start = case["chapter"], case["start"]
        if any(type(n) is not int or n < 1 for n in (chapter, start)):
            raise ValueError("Invalid chapter or paragraph reference")
        card = evidence(case)
        old = case["english"]
        new = proposal["english"]
        flags = []
        record = {"id": case["id"], "chapter": chapter, "input": proposal["input"],
                  "proposal": digest(proposal), "status": "clear", "flags": flags}
        records.append(record)
        if proposal["status"] in ("invalid", "withheld"):
            flags.append(dict(kind="unavailable", paragraph=start, reason=proposal["status"]))
        elif not isinstance(new, list) or len(new) != len(old):
            flags.append(dict(kind="layout", paragraph=start, reason="paragraph_count"))
        else:
            for n, (a, b) in enumerate(zip(old, new, strict=True), start):
                if not isinstance(b, str) or not b.strip() or "\r" in b or "\0" in b:
                    flags.append(dict(kind="layout", paragraph=n, reason="invalid_text"))
                elif [bool(s.strip()) for s in a.split("\n")] != [bool(s.strip()) for s in b.split("\n")]:
                    flags.append(dict(kind="layout", paragraph=n, reason="line_breaks"))
        if flags:
            record["status"] = "invalid"
        else:
            if proposal["status"] in ("review", "partial"):
                flags.append(dict(kind="proposal_status", paragraph=start, reason=proposal["status"]))
            elif proposal["status"] != ("unchanged" if old == new else "edited"):
                raise ValueError("Unexpected proposal status")
            count = sum(a != b for a, b in zip(old, new, strict=True))
            if type(proposal["changed"]) is not int or proposal["changed"] != count:
                raise ValueError("Incorrect change count")
            flags.extend(_term_changes(card, new, start))

        # Merge neighboring windows by actual chapter position. Edited focus takes
        # precedence over read-only context. Never compare across unobserved gaps.
        lines = chapters[chapter]
        before = case["before"]
        if len(before) >= start:
            raise ValueError("Context outside chapter")
        for n, line in enumerate(before + old + case["after"], start - len(before)):
            if not isinstance(line, str) or not line.strip():
                raise ValueError("Invalid neighboring text")
            if n in lines and lines[n][0] != line:
                raise ValueError("Conflicting original context")
            if start <= n < start + len(old):
                if n in lines and lines[n][2] is not None:
                    raise ValueError("Overlapping focus paragraphs")
                revised = new[n - start] if record["status"] != "invalid" else None
                lines[n] = (line, revised, record)
            else:
                lines.setdefault(n, (line, line, None))

    for lines in chapters.values():
        _review_chapter(lines)
    for record in records:
        if record["flags"] and record["status"] == "clear":
            record["status"] = "review"
    return records


def _normalize(s):
    return unicodedata.normalize("NFKC", s).casefold().replace("’", "'").replace("‑", "-").replace("‐", "-")


def _term_changes(card, revision, start):
    # Count whole expressions over the focus, so moving a name between sentences
    # or replacing its punctuation style does not create two spurious warnings.
    source = "".join(card["zh_focus"])
    seen = set()
    for zh, term in card["names_and_terms"]:
        key = _normalize(term)
        if not key.strip() or not zh.strip():
            raise ValueError("Empty term")
        if key in seen or zh not in source:
            continue
        seen.add(key)
        pattern = re.compile(r"(?<!\w)" + r"\s+".join(map(re.escape, key.split())) + r"(?!\w)")
        old, new = [[len(pattern.findall(_normalize(s))) for s in lines]
                    for lines in (card["english"], revision)]
        if sum(old) and sum(old) != sum(new):
            n = next(i for i, pair in enumerate(zip(old, new, strict=True), start) if pair[0] != pair[1])
            yield dict(kind="term_count", paragraph=n, zh=zh, term=term, before=sum(old), after=sum(new))


def _marks(line):
    for m in re.finditer('[“”"]', line):
        left = line[:m.start()]
        leading = not left.rsplit("\n", 1)[-1].strip()
        opening = m[0] == "“"
        if m[0] == '"':
            if left[-1:].isdigit() and line.count('"') == 1:
                continue  # Likely a measurement.
            opening = leading or left[-1:] in " \t([{—:"
        yield opening, leading


def _unpaired(paragraphs):
    faults = Counter()
    pending = previous = None
    for n, line in paragraphs.items():
        if pending and n != previous + 1:
            faults[pending, "open"] += 1
            pending = None
        for opening, leading in _marks(line):
            if opening:
                # One speaker may repeat the opening mark at each paragraph
                # or verse line, with only one closing mark at the end.
                if pending and not (leading and n - pending <= 1):
                    faults[pending, "open"] += 1
                pending = n
            elif pending:
                pending = None
            else:
                faults[n, "close"] += 1
        previous = n
    if pending:
        faults[pending, "open"] += 1
    return faults


def _overlap(a, b):
    left, right = (re.findall(r"\w+", _normalize(s)) for s in (a, b))
    if left == right and len(left) >= 7:
        return len(left)
    for size in range(min(60, len(left), len(right)), 6, -1):
        if left[-size:] == right[:size]:
            return size
    return 0


def _review_chapter(lines):
    valid = {n: lines[n] for n in sorted(lines) if lines[n][1] is not None}
    old = {n: a for n, (a, b, record) in valid.items()}
    new = {n: b for n, (a, b, record) in valid.items()}
    changed = {n: record["flags"] for n, (a, b, record) in valid.items() if a != b}

    for (n, side), count in (_unpaired(new) - _unpaired(old)).items():
        # A missing mark can strand its partner in unchanged neighboring text.
        candidates = [n, n + 1 if side == "open" else n - 1]
        for pos in candidates:
            if pos in changed and list(_marks(old[pos])) != list(_marks(new[pos])):
                changed[pos].append(dict(kind="quote_balance", paragraph=pos, unpaired=n, side=side, count=count))
                break

    numbers = r"(?<!\w)\d+(?:,\d{3})*(?:\.\d+)?(?!\w)"
    for n, flags in changed.items():
        a, b = ([x.replace(",", "") for x in re.findall(numbers, s)] for s in (old[n], new[n]))
        if a and len(a) == len(b) and Counter(a) != Counter(b):
            flags.append(dict(kind="number_change", paragraph=n, before=a, after=b))

    for n in valid:
        if n - 1 not in valid or (n not in changed and n - 1 not in changed):
            continue
        size = _overlap(new[n - 1], new[n])
        if size and not _overlap(old[n - 1], old[n]):
            pos = n if n in changed else n - 1
            changed[pos].append(dict(kind="duplicate_boundary", paragraph=pos,
                                     neighbor=n - 1 if n == pos else n, words=size))


def summarize(records):
    statuses = Counter(r["status"] for r in records)
    return {"passages": len(records), **{k: statuses[k] for k in ("clear", "review", "invalid")},
            "flags": dict(Counter(f["kind"] for r in records for f in r["flags"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cases", "proposals", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        rows = inspect_versions(load(args.cases), load(args.proposals))
        counts = summarize(rows)
        save(args.out / "continuity.jsonl", rows)
        save(args.out / "summary.json", [counts])
    except (ValueError, TypeError, KeyError, AttributeError, OSError):
        parser.error("Check case and proposal integrity and use a fresh private directory outside Git")
    print(compact(counts))


if __name__ == "__main__":
    main()
