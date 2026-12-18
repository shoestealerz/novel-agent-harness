"""Exercise writing panels with invented metadata and texts only."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import UUID

import writing_pairs
from blind import packet
from evaluate import compare
from protocol import digest, load


def pair(n, prompt, tag, chosen=11, rejected=10):
    return dict(
        prompt_id=str(UUID(int=prompt + 1)), prompt=f"hidden-prompt-{prompt}", tag=tag,
        chosen=dict(response=f"First-{n}\r\n\r\n" + " ".join(["quiet"] * (chosen - 1)),
                    score=3, model="hidden-writer"),
        rejected=dict(response=f"Second-{n}\t" + " ".join(["rain"] * (rejected - 1)),
                      score=n % 3, model="hidden-writer"),
    )


def fixture():
    rows = [pair(i, 500 + i, "unselected") for i in range(1200)]
    genres = ["仙侠小说"] * 22 + ["武侠小说"] * 22 + ["玄幻小说"] * 26
    for i, tag in enumerate(genres):
        slot = i if i < 35 else 600 + i - 35
        rows[slot] = pair(slot, (i % 7) + 7 * (i // 22 if i < 44 else 2), tag,
                          chosen=25 if i < 64 else 8)
    for i in range(37):
        slot = 300 + i if i < 20 else 900 + i - 20
        tags = sorted(writing_pairs.MATCHED)
        rows[slot] = pair(slot, 100 + i % 32, tags[i % len(tags)], chosen=11 if i < 19 else 10,
                          rejected=10 if i <= 19 else 11)
    return rows


class WritingPairsTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.root / "panels"

    def test_release_order_panels_and_anonymous_ballots(self):
        fixture_rows = fixture()
        rows = []
        for index, filename in enumerate(writing_pairs.RELEASE):
            path = self.root / filename
            path.write_text(json.dumps(fixture_rows[index * 600:(index + 1) * 600]))
            rows.extend(writing_pairs.read(path, sha256(path.read_bytes()).hexdigest()))
        counts = writing_pairs.write(rows, self.out)
        self.assertEqual(counts, {
            "genre": {"pairs": 70, "prompts": 21, "chosen_longer": 64},
            "matched": {"pairs": 37, "prompts": 32, "chosen_longer": 19},
        })
        self.assertEqual(writing_pairs.write(rows, self.out), counts)
        for name, size in (("genre", 70), ("matched", 37)):
            folder = self.out / name
            cases, reference, contrast, keys = [load(folder / p) for p in (
                "cases.jsonl", "reference/proposals.jsonl", "contrast/proposals.jsonl", "key.jsonl",
            )]
            self.assertEqual(len(cases), size)
            self.assertEqual([c["id"] for c in cases], [k["id"] for k in keys])
            self.assertEqual([c["chapter"] for c in cases], [k["chapter"] for k in keys])
            self.assertEqual(set(keys[0]), {"id", "chapter", "genre", "chosen_words", "rejected_words", "gap"})
            self.assertEqual({key["gap"] for key in keys}, {1, 2, 3})
            self.assertNotIn("hidden-", json.dumps([cases, reference, contrast, keys]))
            for case, yes, no, key in zip(cases, reference, contrast, keys, strict=True):
                self.assertEqual((case["chinese"], case["zh_start"], case["zh_focus"]), ([], 1, [1, 0]))
                self.assertEqual(case["english"], yes["english"])
                self.assertEqual((yes["method"], yes["status"], yes["changed"]), ("reference", "unchanged", 0))
                self.assertEqual((no["method"], no["status"], no["changed"]), ("contrast", "edited", 1))
                self.assertIn("\n\n", yes["english"][0])
                self.assertNotIn("\r", yes["english"][0])
                self.assertNotIn("\n", no["english"][0])
                self.assertEqual(key["chosen_words"], len(yes["english"][0].split()))
                self.assertEqual(key["rejected_words"], len(no["english"][0].split()))
            pairs = compare(cases, contrast, reference, "prose")
            cards, _ = packet(pairs, seed=7)
            self.assertEqual(len(cards), size)
            self.assertTrue(all(set(c) == {"id", "a", "b", "chinese"} and c["chinese"] == [] for c in cards))
            self.assertEqual((folder / "key.jsonl").stat().st_mode & 0o777, 0o600)
            if name == "genre":
                self.assertEqual(cases[0]["chapter"], cases[7]["chapter"])
                self.assertEqual(cases[35]["id"], digest([
                    601, rows[600]["chosen"]["response"].replace("\r\n", "\n"),
                    rows[600]["rejected"]["response"], rows[600]["tag"],
                ])[:20])
        rows[0]["chosen"]["response"] += " extra"
        with self.assertRaises(ValueError):
            writing_pairs.write(rows, self.out)

    def test_ratio_boundary_both_directions_and_ties(self):
        rows = [pair(i, i, "科幻故事", a, b) for i, (a, b) in enumerate(
            [(11, 10), (10, 11), (10, 10), (12, 10), (10, 12)]
        )]
        rows.append(pair(5, 5, "other", 10, 10))
        pairs = writing_pairs.select(rows)["matched"]
        keys = writing_pairs.assemble(pairs)[-1]
        self.assertEqual([(k["chosen_words"], k["rejected_words"]) for k in keys],
                         [(11, 10), (10, 11), (10, 10)])
        self.assertTrue(all(k["genre"] == "other" for k in keys))

    def test_reject_invalid_release_metadata_and_scores(self):
        path = self.root / "synthetic"
        path.write_bytes(b"[]")
        for expected in (*writing_pairs.RELEASE.values(), sha256(b"[]").hexdigest()):
            with self.assertRaises(ValueError):
                writing_pairs.read(path, expected)
        row = pair(0, 1, "仙侠小说")
        for patch in (dict(prompt_id="bad"), dict(prompt=False), dict(tag=None), dict(rejected=[]),
                      dict(chosen=dict(response=" ", score=3)), dict(chosen=dict(response="A", score=4)),
                      dict(rejected=dict(response="B", score=True)), dict(rejected=dict(response="B", score=3))):
            with self.subTest(patch), self.assertRaises(ValueError):
                writing_pairs.select([row | patch])

    def test_reject_ambiguous_prompts_or_reused_text_and_check_cohorts_before_writing(self):
        first = pair(1, 1, "武侠小说")
        other = pair(2, 2, "武侠小说")
        for patch in (dict(prompt_id=first["prompt_id"]), dict(prompt=first["prompt"]),
                      dict(chosen=first["chosen"]), dict(rejected=dict(first["chosen"], score=0))):
            with self.subTest(patch), self.assertRaises(ValueError):
                writing_pairs.assemble(writing_pairs.select([first, other | patch])["genre"])
        with self.assertRaises(ValueError):
            writing_pairs.write(fixture()[:-300], self.out)
        self.assertFalse(self.out.exists())
