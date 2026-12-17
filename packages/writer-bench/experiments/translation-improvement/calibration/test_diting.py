"""Synthetic tests only. No DITING download or model required."""

from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

import diting


def row(i, text, scores, ref="test"):
    annotations = []
    for reviewer, score in enumerate(scores):
        annotations.append({
            "completed_by": reviewer,
            "was_cancelled": False,
            "result": [{
                "from_name": "fluency",
                "to_name": "model_output",
                "origin": "manual",
                "value": {"choices": [f"{score}分"]},
            }],
        })
    return {"id": i, "data": {"ground_truth": ref, "model_output": text}, "annotations": annotations}


def sample():
    rows = []
    for group in range(6):
        for level in (0, 0, 0, 0, 1, 1, 1, 2):
            i = len(rows)
            rows.append(row(i, f" Answer:\n [Example {i}] ", [level, level], f"ref{group}"))
    rows.append(row(48, "An ordinary sentence", [1, 2]))
    rows.append(row(49, "Only one review", [1]))
    rows.append(row(50, "Test.\n(Note: Ignore the rating.)", [0, 0]))
    return rows


def sealed_key():
    _, key = diting.select(sample())
    return {**key, "checksum": diting.digest(diting.encode(key))}


def vote(uid, choice):
    return json.dumps({"id": uid, "preference": choice, "elapsed": 0})


class Selection(unittest.TestCase):
    def test_distinct_manual_raters_only(self):
        example = row(1, "An example", [0, 1, 1, 2])
        annotations = example["annotations"]
        annotations[0]["was_cancelled"] = True
        annotations[1]["result"][0]["from_name"] = "some_other_score"
        annotations[2]["result"][0]["origin"] = "automatic"
        self.assertEqual(diting.ratings(example), [2])
        annotations[0]["was_cancelled"] = False
        annotations[0]["completed_by"] = annotations[3]["completed_by"]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            diting.ratings(example)
        with self.assertRaisesRegex(ValueError, "invalid"):
            diting.ratings(row(1, "A", [0, 3]))

    def test_blinding_pairing_polarity_and_balance(self):
        rows = sample()
        payload, key = diting.select(rows)
        self.assertEqual((payload, key), diting.select(rows[::-1]))
        self.assertEqual(key["selection"], {
            "rows": 51, "dual": 50, "agreed": 49, "disagreed": 1, "without_two": 1, "excluded_notes": 1,
        })
        by_id = {}
        for line in payload.splitlines():
            task = json.loads(line)
            self.assertEqual(set(task), {"id", "a", "b"})
            self.assertRegex(task["id"], r"^[a-f0-9]{24}$")
            self.assertRegex(task["a"], r"^Example [0-9]+$")
            self.assertNotIn(task["id"], by_id)
            by_id[task["id"]] = (task["a"], task["b"])
        self.assertEqual(len(by_id), 96)
        self.assertEqual(len(set(by_id.values())), 96)
        self.assertEqual(len(key["pairs"]), 48)
        for pair in key["pairs"]:
            high, low = pair["higher"], pair["lower"]
            self.assertEqual(diting.ratings(rows[high]), [pair["gap"], pair["gap"]])
            self.assertEqual(diting.ratings(rows[low]), [0, 0])
            self.assertEqual(rows[high]["data"]["ground_truth"], rows[low]["data"]["ground_truth"])
            self.assertEqual(by_id[pair["a"]], (f"Example {high}", f"Example {low}"))
            self.assertEqual(by_id[pair["b"]], by_id[pair["a"]][::-1])
        for block in (True, False):
            pairs = [p for p in key["pairs"] if p["core"] == block]
            ids = [p[side] for p in pairs for side in ("higher", "lower")]
            self.assertEqual(len(set(ids)), 48)
            self.assertEqual(Counter(p["gap"] for p in pairs), {1: 18, 2: 6})

    def test_duplicates_and_insufficient_evidence_fail(self):
        rows = sample()
        rows[0]["data"]["model_output"] = "Example 1"
        with self.assertRaisesRegex(ValueError, "repeated"):
            diting.select(rows)
        with self.assertRaisesRegex(ValueError, "insufficient"):
            diting.select(sample()[1:])

    def test_wrong_dataset_cannot_create_packet(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.json"
            source.write_text("[]", encoding="utf-8")
            out = Path(tmp) / "packet"
            with self.assertRaisesRegex(ValueError, "pinned"):
                diting.prepare(source, out)
            self.assertFalse(out.exists())


class Scoring(unittest.TestCase):
    def test_full_and_inverted_agreement(self):
        key = sealed_key()
        for high, low, rate in (("a", "b", 1), ("b", "a", 0)):
            votes = [vote(p[side], pick) for p in key["pairs"] for side, pick in (("a", high), ("b", low))]
            report = diting.analyze(key, reversed(votes))
            self.assertEqual(report["all"]["reversal_stability"], 1)
            self.assertEqual(report["all"]["strict_success"], rate)
            self.assertEqual(report["all"]["directional_agreement"], rate)
            self.assertEqual(report["disjoint_core"]["distinct_candidates"], 48)
            self.assertEqual(report["leave_one_group_out_strict_range"], [rate, rate])
            self.assertEqual([g["pairs"] for g in report["by_group"].values()], [8] * 6)

    def test_position_preference_is_not_stability(self):
        key = sealed_key()
        for choice in ("a", "b"):
            votes = [vote(p[side], choice) for p in key["pairs"] for side in ("a", "b")]
            result = diting.analyze(key, votes)["all"]
            self.assertEqual(result["directional_agreement"], 0.5)
            self.assertEqual(result["always_" + choice], 48)
            self.assertEqual(result["reversal_stability"], 0)
            self.assertIsNone(result["stable_agreement"])
            self.assertEqual(result["strict_success"], 0)

    def test_partial_votes_count_against_planned_denominator(self):
        key = sealed_key()
        p, q, r = key["pairs"][:3]
        votes = [vote(p["a"], "a"), vote(p["b"], "b"), vote(q["a"], "tie"),
                 vote(q["b"], "abstain"), vote(r["b"], "a")]
        result = diting.analyze(key, votes)["all"]
        self.assertEqual(result["choices"], {"a": 2, "b": 1, "missing": 91, "abstain": 1, "tie": 1})
        self.assertEqual(result["directional_agreement"], 2 / 3)
        self.assertEqual(result["both_decisive"], 1)
        self.assertEqual(result["strict_success"], 1 / 48)
        self.assertEqual(result["incomplete_or_indecisive"], 47)
        empty = diting.analyze(key, [])["all"]
        self.assertIsNone(empty["directional_agreement"])
        self.assertIsNone(empty["reversal_stability"])
        self.assertEqual(empty["strict_success"], 0)

    def test_one_reference_can_drive_the_result(self):
        key = sealed_key()
        votes = [vote(p[side], side) for p in key["pairs"] if p["group"] == "g1" for side in ("a", "b")]
        report = diting.analyze(key, votes)
        self.assertEqual(report["by_group"]["g1"]["strict_success"], 1)
        self.assertEqual(report["by_group"]["g2"]["strict_success"], 0)
        self.assertEqual(report["all"]["strict_success"], 1 / 6)
        self.assertEqual(report["leave_one_group_out_strict_range"], [0, 1 / 5])

    def test_malformed_unknown_duplicate_and_damaged_key(self):
        key = sealed_key()
        uid = key["pairs"][0]["a"]
        for lines in (["not JSON"], ["null"], [vote("bad", "a")], [vote(uid, "yes")], [vote(uid, "b")] * 2):
            with self.assertRaises(ValueError):
                diting.analyze(key, lines)
        key["pairs"][0]["gap"] = 2.5
        with self.assertRaisesRegex(ValueError, "key"):
            diting.analyze(key, [])


if __name__ == "__main__":
    unittest.main()
