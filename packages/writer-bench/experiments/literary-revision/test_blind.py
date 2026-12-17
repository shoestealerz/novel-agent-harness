import json
import unittest

from blind import packet, score


def passage(i, chapter=1):
    return {
        "id": f"draft-{i}",
        "chapter": chapter,
        "left": [f"At bell {i}, she locked the gate."],
        "right": [f"The bell struck {i}. She locked the gate."],
        "chinese": [f"钟响了{i}下，她锁上了门。"],
    }


def ballots(pairs, decisions):
    """Turn preferred text or literal tie/abstain into public votes."""
    result = []
    for reverse in (False, True):
        cards, key = packet(pairs, "test", reverse)
        votes = []
        for card in cards:
            pair = next(p for p in pairs if p["chinese"] == card["chinese"])
            pick = decisions[pair["id"]][int(reverse)]
            if pick in ("left", "right"):
                pick = "A" if pair[pick] == card["a"] else "B"
            votes.append({"id": card["id"], "choice": pick})
        result.extend([key, votes])
    return result


class PacketTests(unittest.TestCase):
    def test_blind_reproducible_reversal(self):
        pairs = [dict(passage(i), method="secret") for i in range(20)]
        cards, key = packet(pairs, 57)
        other, reverse = packet(list(reversed(pairs)), 57, True)
        self.assertEqual(packet(list(reversed(pairs)), 57), (cards, key))
        self.assertNotEqual(packet(pairs, 58)[0], cards)
        self.assertNotEqual([c["chinese"] for c in cards], [c["chinese"] for c in other])
        self.assertTrue({c["id"] for c in cards}.isdisjoint(c["id"] for c in other))
        for batch in (cards, other):
            self.assertEqual(len(batch), len(pairs))
            self.assertNotIn("secret", json.dumps(batch))
            self.assertNotIn("draft-", json.dumps(batch))
            self.assertTrue(all(set(c) == {"id", "a", "b", "chinese"} for c in batch))
            self.assertTrue(any(c["a"][0].startswith("At") for c in batch))
            self.assertTrue(any(c["a"][0].startswith("The") for c in batch))
        for p in pairs:
            first = next(c for c in cards if c["id"] == key[p["id"]]["card_id"])
            second = next(c for c in other if c["id"] == reverse[p["id"]]["card_id"])
            self.assertEqual((first["a"], first["b"]), (second["b"], second["a"]))
            self.assertEqual(first["chinese"], p["chinese"])
            self.assertEqual(second["chinese"], p["chinese"])

    def test_no_source_and_no_aliasing(self):
        pair = passage(1)
        del pair["chinese"]
        cards, _ = packet([pair], "fluency")
        self.assertEqual(cards[0]["chinese"], [])
        cards[0]["a"].clear()
        self.assertTrue(pair["left"] and pair["right"])

    def test_invalid_pairs(self):
        p = passage(1)
        for pairs in ([], [p, p], [None], *([p | change] for change in (
            {"id": " "}, {"chapter": True}, {"chapter": "1"}, {"chinese": [""]},
            {"left": ["  "]}, {"right": []}, {"chinese": None}, {"right": "prose"},
        ))):
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                packet(pairs, 0)


class ScoreTests(unittest.TestCase):
    def test_counts_and_denominators(self):
        picks = [
            ("right", "right"), ("right", "right"), ("left", "left"), ("tie", "tie"),
            ("left", "right"), ("tie", "right"), ("abstain", "left"), ("abstain", "abstain"),
        ]
        pairs = [passage(i) for i in range(len(picks))]
        pairs.append(dict(passage(8), right=passage(8)["left"]))
        args = ballots(pairs, {p["id"]: d for p, d in zip(pairs, picks)})
        args[1].reverse()
        result = score(*json.loads(json.dumps(args)))
        self.assertEqual(result["n"], 9)
        self.assertEqual(result["chapters"], 1)
        self.assertEqual(result["net"], 1 / 9)
        self.assertIsNone(result["ci95"])
        self.assertEqual(result["counts"], {
            "left": 1, "right": 2, "tie": 1, "identical": 1, "disagreement": 2, "abstain": 2,
        })
        self.assertEqual(result["failures"], {
            "opposed": 1, "split_tie": 1, "one_abstain": 1, "both_abstain": 1,
        })
        self.assertEqual(result["agreements"], 4)
        self.assertEqual(result["agreement_n"], 6)
        self.assertEqual(result["agreement_rate"], 4 / 6)
        self.assertEqual(result["outcomes"]["draft-0"], "right")
        self.assertEqual(result["outcomes"]["draft-8"], "identical")

    def test_all_identical(self):
        p = passage(1)
        p["right"] = p["left"].copy()
        cards, key = packet([p], "seed")
        reversed_cards, other = packet([p], "seed", True)
        self.assertEqual(cards + reversed_cards, [])
        result = score(key, [], other, [])
        self.assertEqual(result["net"], 0)
        self.assertEqual(result["agreement_n"], 0)
        self.assertIsNone(result["agreement_rate"])

    def test_position_bias_is_zero(self):
        pairs = [passage(i) for i in range(8)]
        args = ballots(pairs, {p["id"]: ("A", "A") for p in pairs})
        result = score(*args)
        self.assertEqual(result["net"], 0)
        self.assertEqual(result["failures"]["opposed"], len(pairs))
        self.assertEqual(result["agreement_rate"], 0)

    def test_resample_whole_chapters_preserving_passage_weights(self):
        pairs = [passage(i, 1 if i < 30 else 2) for i in range(40)]
        picks = {p["id"]: ("left",) * 2 if p["chapter"] == 1 else ("right",) * 2 for p in pairs}
        args = ballots(pairs, picks)
        result = score(*args)
        self.assertEqual(result["net"], -0.5)
        self.assertEqual(result["chapters"], 2)
        self.assertEqual(result["ci95"], [-1, 1])
        self.assertEqual(result, score(*args))

    def test_invalid_votes_and_missing_coverage(self):
        key, votes, other, back = ballots([passage(1)], {"draft-1": ("left", "left")})
        for invalid in (None, [], votes * 2, back, [{}], [dict(votes[0], choice="a")],
                        [dict(votes[0], choice=None)], [dict(votes[0], id="unknown")]):
            with self.subTest(votes=invalid), self.assertRaises(ValueError):
                score(key, invalid, other, back)
        with self.assertRaises(ValueError):
            score(key, votes, other, [])
        with self.assertRaises(ValueError):
            score(key, votes, key, votes)

    def test_mismatched_presentations(self):
        p = passage(1)
        key, votes, other, back = ballots([p], {p["id"]: ("left", "left")})
        for change in ({"id": "other"}, {"chapter": 4}, {"chinese": []},
                       {"right": ["Another version."]}, {"left": p["right"]}):
            cards, changed = packet([p | change], "test", True)
            with self.subTest(change=change), self.assertRaises(ValueError):
                score(key, votes, changed, [{"id": c["id"], "choice": "tie"} for c in cards])
        other[p["id"]]["a"] = key[p["id"]]["a"]
        with self.assertRaises(ValueError):
            score(key, votes, other, back)
