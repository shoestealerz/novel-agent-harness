"""Locate potential English terminology changes in a single proposed reading."""
import argparse
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
import re
import unicodedata

from protocol import compact, digest, load, save
from reader import versions


WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")
JOIN = re.compile(r"[ \t\-‐‑]+")
LINKS = {"of", "the", "in", "to", "from", "on", "for"}
PRONOUNS = set("i me my mine he she it him her his hers its they them their theirs we us our you your yours".split())
SKIP = PRONOUNS | set((
    "a an the and but or so then as if at by in on to when while after before from for with of this that these "
    "those is are was were what why where who how do did does no yes now here there oh ah hey well please"
).split())
MARKERS = set((
    "art arts scripture technique sutra manual method formation array path sword sigil seal pill talisman "
    "sect clan hall rank stage realm master elder disciple lord general emperor immortal venerable patriarch"
).split())


def words(line, glossary=()):
    text = unicodedata.normalize("NFKC", line).replace("’", "'")
    tokens = list(WORD.finditer(text))
    keys = [t[0].casefold().removesuffix("'s") for t in tokens]
    titles = {}
    i = 0
    while i < len(tokens):
        if not tokens[i][0].removesuffix("'s").istitle() or keys[i] in SKIP:
            i += 1
            continue
        start = i
        last = i
        i += 1
        while i < len(tokens) and JOIN.fullmatch(text[tokens[i - 1].end():tokens[i].start()]):
            if tokens[i][0].removesuffix("'s").istitle() and keys[i] not in SKIP:
                last = i
            elif keys[i] not in LINKS or i - last > 2 or (keys[i] == "the" and i == last + 1):
                break
            i += 1
        if last > start:
            titles[start, last + 1] = tuple(keys[start:last + 1])
    # Include supplied compounds even when their typography is lowercase.
    for term in sorted(glossary, key=lambda t: (-len(t), t)):
        for i in range(len(keys) - len(term) + 1):
            end = i + len(term)
            if keys[i] != term[0] or tuple(keys[i:end]) != term or any(a < end and b > i for a, b in titles):
                continue
            if all(JOIN.fullmatch(text[tokens[j - 1].end():tokens[j].start()]) for j in range(i + 1, end)):
                titles[i, end] = term
    return text, tokens, keys, titles


def phrase(parsed, start, end):
    text, tokens, _, _ = parsed
    return text[tokens[start].start():tokens[end - 1].end()]


def changes(original, revision, frequencies, glossary):
    left = words(original, glossary)
    right = words(revision)
    _, _, old, titles = left
    _, _, new, candidates = right
    if not titles:
        return
    edits = SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
    lost = Counter(titles.values())
    for term in lost:
        lost[term] -= sum(tuple(new[i:i + len(term)]) == term for i in range(len(new)))
    for (start, end), term in sorted(titles.items()):
        # Ignore reordering and typography, but detect a change to just one of two mentions.
        if lost[term] <= 0:
            continue
        affected = [(a, b, c, d) for tag, a, b, c, d in edits
                    if tag != "equal" and a < end and b > start]
        if not affected:
            continue
        lost[term] -= 1
        substitutes = [phrase(right, i, j) for (i, j), key in candidates.items()
                       if key not in titles.values() and any(i < d and j > c for _, _, c, d in affected)]
        repeated = frequencies[term] > 1
        if not (repeated or term in glossary or len(term) >= 3 or MARKERS.intersection(term) or substitutes):
            continue

        cautions = []
        if re.search(r'["“”]', original):
            cautions.append("speech")
        if not substitutes and len(affected) == 1:
            a, b, c, d = affected[0]
            if a == start and b == end and 0 < d - c <= 6:
                if new[c] in PRONOUNS:
                    cautions.append("pronoun")
                elif new[c] not in SKIP:
                    substitutes.append(phrase(right, c, d))
        yield {
            "kind": "possible_substitution" if substitutes else "missing",
            "term": phrase(left, start, end), "occurrences": frequencies[term],
            "supplied_term": term in glossary, "candidates": substitutes, "cautions": cautions,
        }


def inspect_terms(cases, proposals):
    """Compare original focus paragraphs to final proposals, independently of intermediate passes."""
    if not cases:
        raise ValueError("Missing cases")
    rows, = versions(cases, [proposals]).values()
    chapters = defaultdict(dict)
    glossary = defaultdict(set)
    focus = set()
    for case in cases:
        chapter, start = case["chapter"], case["start"]
        if any(type(n) is not int or n < 1 for n in (chapter, start)):
            raise ValueError("Invalid chapter or paragraph index")
        before, after = case.get("before", []), case.get("after", [])
        original = case["english"]
        if not isinstance(original, list) or not original or len(before) >= start:
            raise ValueError("Invalid passage extent")
        for number, line in enumerate(before + original + after, start - len(before)):
            if not isinstance(line, str) or not line.strip() or chapters[chapter].setdefault(number, line) != line:
                raise ValueError("Conflicting or invalid original paragraph")
            if start <= number < start + len(original):
                if (chapter, number) in focus:
                    raise ValueError("Overlapping focus")
                focus.add((chapter, number))
        for entry in case.get("terms", []):
            if not isinstance(entry, (tuple, list)) or len(entry) != 2 or not isinstance(entry[1], str):
                raise ValueError("Malformed terminology evidence")
            key = tuple(words(entry[1])[2])
            if len(key) > 1:
                glossary[chapter].add(key)

    frequencies = defaultdict(Counter)
    for chapter, lines in chapters.items():
        for line in lines.values():
            _, _, _, titles = words(line, glossary[chapter])
            frequencies[chapter].update(titles.values())
    records = []
    for case in cases:
        chapter = case["chapter"]
        row = rows[case["id"]]
        unavailable = row["status"] in ("invalid", "withheld")
        flags = []
        if not unavailable:
            for n, (old, new) in enumerate(zip(case["english"], row["english"], strict=True), case["start"]):
                if old != new:
                    flags.extend(dict(flag, paragraph=n) for flag in
                                 changes(old, new, frequencies[chapter], glossary[chapter]))
        records.append({
            "id": case["id"], "chapter": chapter, "input": row["input"], "proposal": digest(row),
            "status": "unavailable" if unavailable else "review" if flags else "clear", "flags": flags,
        })
    return records


def summarize(records):
    statuses = Counter(row["status"] for row in records)
    flags = [flag for row in records for flag in row["flags"]]
    return {
        "passages": len(records), **{s: statuses[s] for s in ("clear", "review", "unavailable")},
        "flags": len(flags), "recurrent": sum(f["occurrences"] > 1 for f in flags),
        "possible_substitutions": sum(f["kind"] == "possible_substitution" for f in flags),
        "speech": sum("speech" in f["cautions"] for f in flags),
        "pronoun": sum("pronoun" in f["cautions"] for f in flags),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cases", "proposals", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        records = inspect_terms(load(args.cases), load(args.proposals))
        summary = summarize(records)
        save(args.out / "terminology.jsonl", records)
        save(args.out / "summary.json", [summary])
    except (KeyError, TypeError, ValueError, OSError, AttributeError, IndexError):
        parser.error("Check aligned cases, proposals and private output directory")
    print(compact(summary))


if __name__ == "__main__":
    main()
