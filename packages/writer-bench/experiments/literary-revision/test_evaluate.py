import argparse
import json
import tempfile
import unittest
from pathlib import Path

from edit import render
from evaluate import compare, review
from test_edit import fixture


class Comparison(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.args = argparse.Namespace(out=Path(self.temp.name), batch=3, workers=1, rubric="prose",
                                       model="test", effort="high")
        self.cases = [fixture(i) for i in range(2, 9)]
        self.left = [render(c, c, "original") for c in self.cases]
        self.right = [render(c, {"english": ["Evening fell.", "Two\nlines."]}, "editor") for c in self.cases]

    def test_corrupt_input(self):
        bad = [*self.right]
        bad[1] = {**bad[1], "input": "missing"}
        with self.assertRaises(ValueError):
            compare(self.cases, self.left, bad, "prose")
        with self.assertRaises(ValueError):
            compare(self.cases, self.left, self.left, "prose")

    def test_no_source_or_label_in_fluency(self):
        observed = []
        def synthetic(prompt, schema, path, **kwargs):
            cards = json.loads(prompt.splitlines()[-1])
            for card in cards:
                self.assertEqual(set(card), {"a", "b", "id", "chinese"})
                self.assertFalse(card["chinese"])
                self.assertNotIn(card["id"], [x["id"] for x in self.cases])
            observed.extend(cards)
            return {"answer": {"votes": [{"id": c["id"], "reason": "cadence",
                                         "choice": "A" if c["a"][0].startswith("Evening") else "B"}
                                         for c in cards]}, "cached": False, "seconds": 1,
                    "usage": dict(input_tokens=12, output_tokens=3, cached_input_tokens=1, reasoning_output_tokens=1)}
        result = review(self.args, self.cases, self.left, self.right[::-1], synthetic)
        self.assertEqual(len(observed), 14)
        self.assertEqual(result["net"], 1)
        self.assertNotIn("outcomes", result)
        self.assertEqual(result["positions"], {"A": 7, "B": 7})
        self.assertEqual(compare(self.cases, self.left, self.right, "fidelity")[0]["chinese"], ["黄昏", "两行"])

    def test_no_calls_for_identical(self):
        same = [{**r, "method": "copy"} for r in self.left]
        result = review(self.args, self.cases, self.left, same)
        self.assertEqual(result["counts"]["identical"], 7)
        self.assertEqual(result["net"], 0)
        self.assertFalse((self.args.out / "calls").exists())
