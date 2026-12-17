"""Offline, order-balanced agreement diagnostic for the pinned public DITING sample."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re


SOURCE_SHA256 = "563e473f01671a9fccfad955f68bbceb6bb535f663c63d6b856d2e8a8ea5f865"
VERSION = "diting-fluency-v1"
CHOICES = ("a", "b", "tie", "abstain")


def digest(data):
    return sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def ratings(row):
    scores = {}
    for annotation in row["annotations"]:
        if annotation["was_cancelled"]:
            continue
        for item in annotation["result"]:
            if item["from_name"] != "fluency" or item["to_name"] != "model_output" or item["origin"] != "manual":
                continue
            reviewer = annotation["completed_by"]
            choices = item["value"]["choices"]
            if reviewer in scores or choices not in (["0分"], ["1分"], ["2分"]):
                raise ValueError("duplicate or invalid manual fluency rating")
            scores[reviewer] = int(choices[0][0])
    return sorted(scores.values())


def select(rows):
    """Match 2,1,1,1 against four distinct zeros twice in each reference group."""
    pools = defaultdict(lambda: defaultdict(list))
    counts = Counter(rows=len(rows))
    seen = set()
    for row in sorted(rows, key=lambda r: digest(encode([VERSION, r["id"]]))):
        scores = ratings(row)
        if len(scores) != 2:
            counts["without_two"] += 1
            continue
        counts["dual"] += 1
        if scores[0] != scores[1]:
            counts["disagreed"] += 1
            continue
        counts["agreed"] += 1
        text = row["data"]["model_output"].strip()
        if re.search(r"\bNote\s*:", text, re.I):
            counts["excluded_notes"] += 1
            continue
        text = re.sub(r"^Answer\s*:\s*", "", text, flags=re.I).strip()
        if text.startswith("[") and text.endswith("]"):
            text = text[1:-1].strip()
        if not text or text in seen:
            raise ValueError("empty or repeated candidate after cleaning")
        seen.add(text)
        pools[row["data"]["ground_truth"]][scores[0]].append((row["id"], text))

    if len(pools) != 6:
        raise ValueError("expected six reference groups")
    packet, pairs = [], []
    for number, reference in enumerate(sorted(pools), 1):
        zero, one, two = (pools[reference][i] for i in range(3))
        if len(zero) < 4 or len(one) < 3 or not two:
            raise ValueError("insufficient consensus candidates")
        used = set()
        for block in range(2):
            better = [two[block % len(two)]] + [one[(3 * block + i) % len(one)] for i in range(3)]
            worse = [zero[(4 * block + i) % len(zero)] for i in range(4)]
            if any((h, l) in used for h, l in zip(better, worse)):
                worse = worse[1:] + worse[:1]
            for index, (high, low) in enumerate(zip(better, worse)):
                if (high, low) in used:
                    raise ValueError("repeated pair")
                used.add((high, low))
                pair = {
                    "group": f"g{number}",
                    "core": block == 0,
                    "gap": 2 if index == 0 else 1,
                    "higher": high[0],
                    "lower": low[0],
                    "han": bool(re.search(r"[\u3400-\u9fff]", high[1] + low[1])),
                }
                for expected, a, b in (("a", high[1], low[1]), ("b", low[1], high[1])):
                    # Bind each opaque ID to exactly what the reviewer sees.
                    uid = digest(encode([VERSION, a, b]))[:24]
                    packet.append({"id": uid, "a": a, "b": b})
                    pair[expected] = uid
                pairs.append(pair)
    if len({row["id"] for row in packet}) != len(packet):
        raise ValueError("duplicate presentation")
    payload = b"".join(encode(row) for row in sorted(packet, key=lambda r: r["id"]))
    key = {"version": VERSION, "source": SOURCE_SHA256, "packet": digest(payload), "selection": counts, "pairs": pairs}
    return payload, key


def prepare(source, out):
    raw = source.read_bytes()
    if digest(raw) != SOURCE_SHA256:
        raise ValueError("input does not match the pinned public sample")
    location = out.resolve()
    if any((path / ".git").exists() for path in (location, *location.parents)):
        raise ValueError("choose a private output directory outside Git")
    packet, key = select(json.loads(raw))
    location.mkdir(mode=0o700, parents=True, exist_ok=False)
    (location / "pairs.jsonl").write_bytes(packet)
    (location / "key.json").write_bytes(encode({**key, "checksum": digest(encode(key))}))
    return {"presentations": len(key["pairs"]) * 2, "packet_sha256": key["packet"], "selection": key["selection"]}


def read_votes(lines, expected):
    votes = {}
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            raise ValueError(f"invalid JSON on vote line {number}") from None
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or row.get("preference") not in CHOICES:
            raise ValueError(f"invalid response on vote line {number}")
        if row["id"] not in expected or row["id"] in votes:
            raise ValueError(f"unknown or duplicate ID on vote line {number}")
        votes[row["id"]] = row["preference"]
    return votes


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def summarize(pairs, votes):
    choices = Counter()
    correct = wrong = both_a = both_b = 0
    for pair in pairs:
        first = votes.get(pair["a"], "missing")
        reverse = votes.get(pair["b"], "missing")
        choices.update((first, reverse))
        correct += first == "a" and reverse == "b"
        wrong += first == "b" and reverse == "a"
        both_a += first == reverse == "a"
        both_b += first == reverse == "b"
    n = len(pairs)
    decisive = choices["a"] + choices["b"]
    hits = sum(votes.get(p[side]) == side for p in pairs for side in ("a", "b"))
    stable = correct + wrong
    comparable = stable + both_a + both_b
    return {
        "pairs": n,
        "distinct_candidates": len({p[field] for p in pairs for field in ("higher", "lower")}),
        "presentations": n * 2,
        "choices": {choice: choices[choice] for choice in (*CHOICES, "missing")},
        "decisive": decisive,
        "correct_presentations": hits,
        "directional_agreement": ratio(hits, decisive),
        "first_position_share": ratio(choices["a"], decisive),
        "both_decisive": comparable,
        "both_correct": correct,
        "both_wrong": wrong,
        "always_a": both_a,
        "always_b": both_b,
        "incomplete_or_indecisive": n - comparable,
        "reversal_stability": ratio(stable, comparable),
        "stable_agreement": ratio(correct, stable),
        "strict_success": ratio(correct, n),
    }


def analyze(key, lines):
    if not isinstance(key, dict):
        raise ValueError("invalid key")
    content = {k: v for k, v in key.items() if k != "checksum"}
    if (
        key.get("checksum") != digest(encode(content))
        or key.get("version") != VERSION
        or key.get("source") != SOURCE_SHA256
    ):
        raise ValueError("unrecognized or damaged key")
    pairs = key["pairs"]
    votes = read_votes(lines, {p[side] for p in pairs for side in ("a", "b")})
    by_group = {
        group: summarize([p for p in pairs if p["group"] == group], votes)
        for group in sorted({p["group"] for p in pairs})
    }
    leave_one_out = [
        summarize([p for p in pairs if p["group"] != group], votes)["strict_success"]
        for group in by_group
    ]
    return {
        "version": VERSION,
        "packet_sha256": key["packet"],
        "selection": key["selection"],
        "all": summarize(pairs, votes),
        "disjoint_core": summarize([p for p in pairs if p["core"]], votes),
        "by_gap": {str(gap): summarize([p for p in pairs if p["gap"] == gap], votes) for gap in (1, 2)},
        "without_han": summarize([p for p in pairs if not p["han"]], votes),
        "by_group": by_group,
        "leave_one_group_out_strict_range": [min(leave_one_out), max(leave_one_out)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("prepare")
    make.add_argument("--input", type=Path, required=True)
    make.add_argument("--out", type=Path, required=True)
    score = commands.add_parser("analyze")
    score.add_argument("--key", type=Path, required=True)
    score.add_argument("--votes", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            os.umask(0o077)
            result = prepare(args.input, args.out)
        else:
            with args.votes.open(encoding="utf-8") as votes:
                result = analyze(json.loads(args.key.read_bytes()), votes)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
