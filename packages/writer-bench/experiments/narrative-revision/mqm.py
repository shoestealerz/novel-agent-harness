"""Select private error and control pairs from pinned WMT20 professional judgments."""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import re

import bootstrap
from calibrate import assemble
from protocol import compact, private_dir, save

MQM_SHA = "10ae3522e3a675b42171d2e00de3c00e7faad670cd6b526456ddd468f62b4961"
ISSUES_SHA = "86a9a321bc56b97078a250a56e3dcc2229e4a0c8096db64ed202407cfde8efce"
PANEL_SHA = "fee48d0505ba6d08c656766a81c33a151ad23c887a8c34b96b718a7ecec942be"


def rows(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("Unexpected WMT release")
    for line in raw.decode("utf-8").splitlines()[1:]:
        fields = line.split("\t")
        if len(fields) != (8 if expected == ISSUES_SHA else 9):
            raise ValueError("Unexpected WMT row")
        yield fields


def unmark(text):
    return text.replace("<v>", "").replace("</v>", "").strip()


def read(mqm, issues):
    skip = {(entry[1], int(entry[2])) for entry in issues}
    source, target = {}, {}
    votes = defaultdict(lambda: defaultdict(list))
    for name, doc, pos, _, rater, zh, en, kind, severity in mqm:
        item = doc, int(pos)
        if item in skip or name.startswith("Human-"):
            continue
        if (source.setdefault(item, unmark(zh)) != unmark(zh)
                or target.setdefault((item, name), unmark(en)) != unmark(en)):
            raise ValueError("Disputed translation identity")
        votes[item, name][rater].append((kind, severity, en))
    return source, target, votes


def eligible(data):
    source, target, votes = data
    names = sorted({name for _, name in votes})
    good, flawed = {}, {}
    for item in sorted(source):
        if len({tuple(sorted(votes.get((item, n), {}))) for n in names}) != 1:
            raise ValueError("Missing or inconsistent raters")
        clean, serious = set(), set()
        for name in names:
            ratings = votes[item, name]
            if len(ratings) != 3:
                raise ValueError("Expected all three professional judgments")
            if all([(k, s) for k, s, _ in r] == [("No-error", "no-error")] for r in ratings.values()):
                clean.add(name)
            if all(any(k.startswith("Accuracy/") and s == "Major" for k, s, _ in r)
                   for r in ratings.values()):
                serious.add(name)
        for accepted, group in [(clean, good), (serious, flawed)]:
            veto = {target[item, n] for n in names if n not in accepted}
            group[item] = [n for n in names if target[item, n] not in veto]
    return good, flawed


def panels(data, limit=29):
    source, target, _ = data
    good, flawed = eligible(data)
    positives, negatives = {}, {}
    for key in sorted(source):
        if good[key] and flawed[key]:
            positives.setdefault(key[0], (key, good[key][0], flawed[key][0]))
    for key in sorted(source):
        if key[0] in positives or key[0] in negatives or not good[key]:
            continue
        first = good[key][0]
        for second in good[key][1:]:
            if target[key, first] != target[key, second]:
                negatives[key[0]] = key, first, second
                break
        if len(negatives) >= limit:
            break
    return list(positives.values()), list(negatives.values())


def panel_hash(panel):
    return sha256("".join(f"{doc}\t{pos}\t{a}\t{b}\n" for (doc, pos), a, b in panel).encode()).hexdigest()


def write(data, panel, folder):
    source, target, votes = data
    cases, reference, contrast = assemble(
        (n, [target[k, a]], [target[k, b]], [source[k]]) for n, (k, a, b) in enumerate(panel, 1))
    key = []
    for case, (item, _, bad) in zip(cases, panel, strict=True):
        reviews = votes[item, bad]
        flagged = any(category.split("/")[0] in ("Fluency", "Style")
                      for scores in reviews.values() for category, _, _ in scores)
        errors = [[dict(category=kind, spans=re.findall(r"<v>(.*?)</v>", text))
                   for kind, severity, text in scores if severity == "Major" and kind.startswith("Accuracy/")]
                  for scores in reviews.values()]
        key.append(dict(id=case["id"], fluency_or_style=flagged, major=errors))
    save(folder / "cases.jsonl", cases)
    save(folder / "key.jsonl", key)
    save(folder / "reference/proposals.jsonl", reference)
    save(folder / "contrast/proposals.jsonl", contrast)
    return {"pairs": len(key), "without_style_flags": sum(not r["fluency_or_style"] for r in key)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("out", "mqm", "issues"):
        cli.add_argument("--" + name, type=Path, required=True)
    args = cli.parse_args()
    data = read(rows(args.mqm, MQM_SHA), rows(args.issues, ISSUES_SHA))
    if len(data[0]) != 1950 or len(data[1]) != 15600:
        raise ValueError("Incomplete release")
    yes, no = panels(data)
    if (len(yes), len(no)) != (29, 29) or panel_hash(yes) != PANEL_SHA:
        raise ValueError("Unexpected calibration sample")
    folder = private_dir(args.out)
    print(compact({name: write(data, panel, folder / name)
                   for name, panel in [("positive", yes), ("negative", no)]}))


if __name__ == "__main__":
    main()
