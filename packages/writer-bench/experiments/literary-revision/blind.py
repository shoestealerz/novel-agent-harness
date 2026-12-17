"""Private, reproducible order reversals and passage-weighted paired estimates."""

import hmac
import json
import random
from collections import Counter


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _encode(*values):
    return json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode()


def _token(secret, *values):
    return hmac.digest(secret, _encode(*values), "sha256")


def packet(pairs, seed, reverse=False):
    """Use the same private seed in both calls. Only cards go to the reviewer."""
    if type(seed) is not int and not _text(seed):
        raise ValueError("expected a private integer or string seed")
    if type(reverse) is not bool:
        raise ValueError("expected a boolean direction")
    secret = _encode(seed)
    key = {}
    cards = []
    for pair in pairs:
        if not isinstance(pair, dict) or not _text(pair.get("id")) or pair["id"] in key:
            raise ValueError("expected a unique nonempty pair ID")
        chapter = pair.get("chapter")
        if type(chapter) is not int or chapter < 1:
            raise ValueError("expected a positive integer chapter")
        left, right, chinese = pair.get("left"), pair.get("right"), pair.get("chinese", [])
        for paragraphs in (left, right, chinese):
            if not isinstance(paragraphs, list) or not all(map(_text, paragraphs)):
                raise ValueError("expected lists of nonempty paragraphs")
        if not left or not right:
            raise ValueError("missing English version")

        case = pair["id"]
        digest = _token(secret, "pair", case, chapter, left, right, chinese)
        entry = {
            "chapter": chapter,
            "digest": digest.hex(),
            "reverse": reverse,
            "card_id": None,
            "a": None,
        }
        key[case] = entry
        if left == right:
            continue
        # Separate domains for orientation, public identity and review order.
        swapped = bool(_token(digest, "side")[0] & 1) ^ reverse
        card_id = _token(digest, "card", reverse).hex()[:32]
        entry["card_id"] = card_id
        entry["a"] = "right" if swapped else "left"
        a, b = (right, left) if swapped else (left, right)
        cards.append({"id": card_id, "a": a.copy(), "b": b.copy(), "chinese": chinese.copy()})

    if not key:
        raise ValueError("empty comparison")
    cards.sort(key=lambda card: _token(secret, "order", card["id"]))
    return cards, key


def _decode(key, votes, reverse):
    if not isinstance(key, dict) or not key or not isinstance(votes, list):
        raise ValueError("expected a nonempty key and a list of votes")
    decoded = {}
    pending = {}
    for case, entry in key.items():
        if not _text(case) or not isinstance(entry, dict) or entry.get("reverse") is not reverse:
            raise ValueError("invalid key or presentation direction")
        if type(entry.get("chapter")) is not int or entry["chapter"] < 1 or not _text(entry.get("digest")):
            raise ValueError("invalid chapter or digest")
        if "card_id" not in entry or "a" not in entry:
            raise ValueError("incomplete card mapping")
        card, side = entry["card_id"], entry["a"]
        if card is None and side is None:
            decoded[case] = "identical"
            continue
        if not _text(card) or card in pending or side not in ("left", "right"):
            raise ValueError("invalid or duplicate card mapping")
        pending[card] = case

    for vote in votes:
        if not isinstance(vote, dict) or not _text(vote.get("id")) or vote["id"] not in pending:
            raise ValueError("unexpected or duplicate vote")
        choice = vote.get("choice")
        if choice not in ("A", "B", "tie", "abstain"):
            raise ValueError("invalid choice")
        case = pending.pop(vote["id"])
        side = key[case]["a"]
        if choice == "B":
            side = "left" if side == "right" else "right"
        decoded[case] = side if choice in ("A", "B") else choice
    if pending:
        raise ValueError("missing votes")
    return decoded


def _interval(chapters):
    """Percentile bootstrap. Retain all passages from each sampled chapter."""
    if len(chapters) < 2:
        return None
    totals = [chapters[c] for c in sorted(chapters)]
    rng = random.Random(0)
    draws = []
    for _ in range(10_000):
        sample = rng.choices(totals, k=len(totals))
        draws.append(sum(c["delta"] for c in sample) / sum(c["n"] for c in sample))
    draws.sort()
    return [draws[249], draws[9749]]


def score(key, votes, reverse_key, reverse_votes):
    """Return stable right minus left as a fraction of *all* input pairs."""
    first = _decode(key, votes, False)
    second = _decode(reverse_key, reverse_votes, True)
    if first.keys() != second.keys():
        raise ValueError("mismatched pair coverage")
    cards = {entry["card_id"] for entry in key.values() if entry["card_id"] is not None}
    if any(entry["card_id"] in cards for entry in reverse_key.values()):
        raise ValueError("reused public ID")

    counts = dict.fromkeys(("left", "right", "tie", "identical", "disagreement", "abstain"), 0)
    failures = dict.fromkeys(("opposed", "split_tie", "one_abstain", "both_abstain"), 0)
    chapters = {}
    outcomes = {}
    for case, entry in key.items():
        other = reverse_key[case]
        if entry["digest"] != other["digest"] or entry["chapter"] != other["chapter"]:
            raise ValueError("different pair, chapter or seed")
        a, b = first[case], second[case]
        if "identical" in (a, b):
            if a != b:
                raise ValueError("inconsistent automatic tie")
        elif entry["a"] == other["a"]:
            raise ValueError("presentations are not reversed")

        outcome = a
        if "abstain" in (a, b):
            outcome = "abstain"
            failures["both_abstain" if a == b else "one_abstain"] += 1
        elif a != b:
            outcome = "disagreement"
            failures["split_tie" if "tie" in (a, b) else "opposed"] += 1
        counts[outcome] += 1
        outcomes[case] = outcome
        chapter = chapters.setdefault(entry["chapter"], Counter())
        chapter["n"] += 1
        chapter["delta"] += (outcome == "right") - (outcome == "left")

    agreements = counts["left"] + counts["right"] + counts["tie"]
    agreement_n = agreements + counts["disagreement"]
    return {
        "n": len(key),
        "chapters": len(chapters),
        "counts": counts,
        "failures": failures,
        "net": (counts["right"] - counts["left"]) / len(key),
        "ci95": _interval(chapters),
        "agreements": agreements,
        "agreement_n": agreement_n,
        "agreement_rate": agreements / agreement_n if agreement_n else None,
        "outcomes": outcomes,
    }
