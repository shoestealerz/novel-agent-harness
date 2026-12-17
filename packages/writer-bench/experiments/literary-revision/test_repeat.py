"""Offline replay of two successive span passes."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from protocol import load, save
import refine
import repeat
import splice
from test_refine import CHANGE, example


class RepeatTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.args = argparse.Namespace(out=root / "first", line=root / "line.jsonl", refine=root / "refine.jsonl",
                                       model="synthetic", effort="high", workers=1, batch=4)
        self.cases, drafts = map(list, zip(*(example(n) for n in range(1, 6))))
        self.cards = []
        self.spans = [CHANGE]
        self.omit = False
        save(self.args.line, drafts)
        with redirect_stdout(StringIO()):
            self.refined = refine.process(self.cases, self.args, self.runner)
        self.args.out = root / "second"
        self.spans = [dict(CHANGE, before="tiptoed", after="stepped softly")]
        self.cards.clear()

    def runner(self, prompt, schema, path, **kwargs):
        self.assertTrue(prompt.startswith(splice.PROMPT))
        self.assertEqual(schema, splice.SCHEMA)
        self.assertNotIn("private-", prompt)
        cards = json.loads(prompt.removeprefix(splice.PROMPT))
        self.cards.extend(cards)
        edits = [dict(id=c["id"], spans=self.spans) for c in reversed(cards)]
        if self.omit:
            edits.pop()
        return dict(answer=dict(edits=edits), cached=False, seconds=1,
                    usage=dict(input_tokens=2, cached_input_tokens=0, output_tokens=1, reasoning_output_tokens=0))

    def trial(self):
        save(self.args.refine, reversed(self.refined))
        with redirect_stdout(StringIO()):
            return repeat.process(self.cases, self.args, self.runner)

    def test_one_more_pass_on_refined_text(self):
        rows = self.trial()
        self.assertEqual(load(self.args.out / "usage.json")[0]["calls"], 2)
        for case, prior, card, row in zip(self.cases, self.refined, self.cards, rows, strict=True):
            self.assertEqual(row["id"], case["id"])
            self.assertEqual(row["method"], "repeat")
            self.assertEqual(row["input"], prior["input"])
            self.assertEqual(card["earlier_english"], case["english"])
            self.assertEqual(card["english"][0][1], prior["english"][0])
            self.assertEqual(row["english"][0], prior["english"][0].replace("tiptoed", "stepped softly"))
            self.assertEqual(row["evidence"][0]["before"], "tiptoed")
            self.assertEqual(row["evidence"][0]["paragraph"], 7)
        self.assertEqual(load(self.args.refine), self.refined[::-1])

    def test_inherited_lock_and_missing_cue_keep_first_pass(self):
        self.spans = [dict(CHANGE, before="the grove", after="the wood"),
                      dict(CHANGE, number=2, before="Come", after="Hurry", cue="北风")]
        row = self.trial()[0]
        self.assertEqual(row["english"], self.refined[0]["english"])
        self.assertEqual(row["evidence"], [])
        self.assertEqual(row["withheld"][0]["missing"], ["the grove"])
        self.assertEqual(row["withheld"][1]["reason"], "unsupported_cue")

    def test_incorrect_method_metadata_or_coverage(self):
        for patch in [{"method": "line"}, {"method": "direct"}, {"method": "repeat"}, {"input": "foreign"},
                      {"status": "invalid"}, {"changed": True}, {"english": []},
                      {"protected": [{"number": 1, "expressions": ["absent"]}]}]:
            with self.subTest(patch), self.assertRaises(ValueError):
                repeat.prepare(self.cases[0], self.refined[0] | patch)
        self.refined.pop()
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.cards)

    def test_empty_edits_preserve_first_pass(self):
        self.spans = []
        row = self.trial()[0]
        self.assertEqual(row["english"], self.refined[0]["english"])
        self.assertEqual(row["changed"], self.refined[0]["changed"])
        self.assertEqual(row["withheld"], [])

    def test_invalid_passage_retains_method(self):
        self.spans = [dict(CHANGE, number=0)]
        row = self.trial()[0]
        self.assertEqual((row["method"], row["status"]), ("repeat", "invalid"))

    def test_incomplete_reply_stops_trial(self):
        self.omit = True
        with self.assertRaises(ValueError):
            self.trial()
