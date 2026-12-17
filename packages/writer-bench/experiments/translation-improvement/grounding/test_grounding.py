"""Synthetic examples for the private source diagnostic."""

import json
import tempfile
import unittest
from pathlib import Path

from grounding import ARMS, CHAPTERS, analyze, annotate, brief, build, encode, evidence, score, task


def example(n=1595):
    row = {
        "corpus": "ml", "chapter": n, "split": "development",
        "english": ["Before.", 'He said, "I kept three keys. Go."', "The gate opened.", "After."],
        "chinese": ["前。", "他说：", "“我留了三把钥匙。走吧。”", "门开了。", "后。"],
    }
    note = {
        "chapter": n, "en": [2, 3], "zh": [2, 4], "target": 2, "cue": "三把钥匙",
        "category": "quantity", "rationale": "The speaker explicitly counts the keys.",
        "before": "three keys", "after": "six keys",
        "alsoCorrect": ["3 keys"], "alsoWrong": ["6 keys"],
    }
    return row, note


def record(key, arm, lines):
    return {
        "task": task(key, arm), "targetId": "synthetic", "trial": 0,
        "response": {"taskId": key["id"], "text": "\n".join(lines)},
    }


class GroundingTests(unittest.TestCase):
    def setUp(self):
        self.key = annotate(*example(), brief())
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_parallel_arms_and_merged_turns(self):
        key = self.key
        self.assertEqual(key["sourceParagraph"], 3)
        self.assertEqual(len(key["source"]), 3)
        self.assertEqual(len(key["clean"]), 2)
        self.assertEqual(key["changed"][1], key["clean"][1])
        for arm in ARMS:
            value = task(key, arm)
            self.assertEqual(value["id"], key["id"])
            self.assertEqual(value["prompt"], brief())
            self.assertEqual(value["contextSpec"]["focusRefs"], ["p1", "p2"])
            self.assertNotIn(key["category"], json.dumps(value))
            self.assertNotIn("rationale", json.dumps(value))
            if arm.endswith("zh"):
                self.assertEqual(value["context"][0]["text"], "他说：\n“我留了三把钥匙。走吧。”\n门开了。")
            else:
                self.assertEqual(value["contextSpec"]["dependencyRefs"], [])
                self.assertNotIn("source-zh", json.dumps(value))
            text = value["context"][-2]["text"]
            self.assertIn("three" if arm.startswith("clean") else "six", text)
            self.assertNotIn("six" if arm.startswith("clean") else "three", text)

    def test_reject_wrong_split_and_ambiguous_anchors(self):
        row, note = example()
        for edit in [{"chapter": 1631}, {"split": "validation"}, {"corpus": "ri"}]:
            with self.assertRaises(ValueError):
                annotate({**row, **edit}, note, brief())
        for edit in [{"cue": "。"}, {"target": 4}, {"before": "absent"}, {"zh": [3, 99]}]:
            with self.assertRaises(ValueError):
                annotate(row, {**note, **edit}, brief())

    def test_variants_and_unresolved_readings(self):
        key = self.key
        self.assertEqual(evidence(key, key["clean"]), ("clean", "passage"))
        self.assertEqual(evidence(key, key["changed"]), ("changed", "passage"))
        for num, state in [(3, "clean"), (6, "changed")]:
            lines = [f'He said, “I kept {num} keys. Leave.”', "The door opened."]
            self.assertEqual(evidence(key, lines), (state, "sentence-or-variant"))
        for lines in [
            ['He said, "I never kept three keys. Go."', "The gate opened."],
            ['She said, "I kept three keys. Go."', "The gate opened."],
            ['He said, "I kept four keys. Go."', "The gate opened."],
            [key["clean"][0], "I kept six keys."],
            [key["clean"][0]], ["", "The gate opened."],
        ]:
            self.assertEqual(evidence(key, lines)[0], "unresolved")

    def test_score_separates_repairs_damage_and_errors(self):
        key = self.key
        for arm, kind, expected in [
            ("changed-zh", "clean", "repaired"), ("changed-en", "changed", "retained"),
            ("clean-en", "changed", "introduced"), ("clean-zh", "clean", "preserved"),
        ]:
            result = score(key, arm, record(key, arm, key[kind]))
            self.assertEqual(result["outcome"], expected)
        self.assertEqual(score(key, "changed-zh", {"error": "timeout"})["outcome"], "unresolved")

    def test_build_and_compare_complete_synthetic_arms(self):
        corpus = self.root / "development.jsonl"
        notes = self.root / "annotations.jsonl"
        data = [example(n) for n in sorted(CHAPTERS)]
        corpus.write_bytes(b"".join(encode(row) for row, _ in data))
        notes.write_bytes(b"".join(encode(note) for _, note in data))
        out = self.root / "new"
        manifest = build(corpus, notes, out)
        self.assertEqual(manifest, build(corpus, notes, self.root / "again"))
        key_file = out / "key.jsonl"
        keys = [json.loads(line) for line in key_file.read_bytes().splitlines()]
        paths = {}
        for arm in ARMS:
            path = self.root / arm
            kind = "clean" if arm.endswith("zh") else "changed"
            path.write_bytes(b"".join(encode(record(k, arm, k[kind])) for k in keys))
            paths[arm] = path
        report = analyze(key_file, paths)
        self.assertEqual(report["pairedZhThenEn"]["changed"], {"repaired / retained": 36})
        self.assertEqual(report["pairedZhThenEn"]["clean"], {"preserved / introduced": 36})
        with self.assertRaisesRegex(ValueError, "chosen arm"):
            analyze(key_file, {"clean-zh": paths["changed-zh"]})
        with self.assertRaisesRegex(ValueError, "new"):
            build(corpus, notes, out)
        path = paths["clean-zh"]
        path.write_bytes(path.read_bytes() * 2)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            analyze(key_file, paths)
        path.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            analyze(key_file, paths)
        key_file.write_bytes(key_file.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "Key digest"):
            analyze(key_file, paths)


if __name__ == "__main__":
    unittest.main()
