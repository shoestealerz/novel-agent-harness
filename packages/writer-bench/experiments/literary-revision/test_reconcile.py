"""Offline checks for reconciling two anonymous readings."""
import argparse
import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from edit import render
from protocol import load, save
from reconcile import prepare, process
from test_proof import passage


REPAIR = dict(number=2, cue="或许", replacement="“She might return.”")


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.args = argparse.Namespace(out=root / "run", finish=root / "working", direct=root / "other",
                                       batch=4, workers=1, model="fake", effort="high")
        self.cases, self.working = map(list, zip(*(passage(i) for i in range(1, 6))))
        self.other = []
        for case in self.cases:
            lines = [f"Her uncle came to Jade Hall at {case['chapter']}.", "“She may return.”", "Rain\nat noon."]
            self.other.append(render(case, {"english": lines}, "direct") | {"reason": "private-comment"})
        self.prompts = []
        self.corrections = [REPAIR]
        self.omit = False

    def runner(self, prompt, schema, out, **kwargs):
        self.prompts.append(prompt)
        cards = json.loads(prompt.splitlines()[-1])
        edits = [{"id": c["id"], "corrections": self.corrections} for c in reversed(cards)]
        if self.omit:
            edits.pop()
        return dict(answer={"edits": edits}, seconds=1, cached=False,
                    usage=dict(input_tokens=2, cached_input_tokens=0, output_tokens=1, reasoning_output_tokens=0))

    def trial(self):
        save(self.args.finish, reversed(self.working))
        save(self.args.direct, self.other[1:] + self.other[:1])
        with contextlib.redirect_stdout(io.StringIO()):
            return process(self.cases, self.args, self.runner)

    def test_one_pass_anonymous_cards_and_exact_matching(self):
        rows = self.trial()
        self.assertEqual(load(self.args.out / "usage.json")[0]["calls"], 2)
        self.assertEqual(len(self.prompts), 2)
        for hidden in ("private-", "direct", "finish", "anchored", "reconcile", "evidence=", "withheld"):
            self.assertNotIn(hidden, str(self.prompts))
        cards = [card for prompt in self.prompts for card in json.loads(prompt.splitlines()[-1])]
        for card, case, working, other, row in zip(cards, self.cases, self.working, self.other, rows, strict=True):
            self.assertEqual(card["english"][0], [1, working["english"][0]])
            self.assertEqual(card["earlier_english"], case["english"])
            self.assertEqual(card["other_reading"], other["english"])
            self.assertEqual(card["zh_focus"], case["chinese"][1:4])
            self.assertEqual(row["method"], "reconcile")
            self.assertEqual(row["id"], case["id"])
            self.assertEqual(row["input"], working["input"])
            self.assertEqual(row["english"], [working["english"][0], REPAIR["replacement"], "Rain\nat noon."])
            self.assertEqual(row["evidence"], [{"paragraph": 8, "cue": "或许"}])

    def test_keep_working_copy_and_inherited_locks(self):
        self.corrections = []
        row = self.trial()[0]
        self.assertEqual(row["english"], self.working[0]["english"])
        self.assertEqual(row["changed"], self.working[0]["changed"])
        self.assertIn("waited", row["protected"][0]["expressions"])

    def test_withhold_bad_siblings(self):
        self.corrections += [
            dict(number=1, cue="舅父", replacement="His uncle came to the hall."),
            dict(number=3, cue="天晴", replacement="Sun\nat noon."),
        ]
        row = self.trial()[0]
        self.assertEqual(row["withheld"][0]["missing"], ["Jade Hall", "waited"])
        self.assertTrue(row["withheld"][1]["unsupported"])
        self.assertEqual(row["english"][1:], [REPAIR["replacement"], "Rain\nat noon."])

    def test_quotes_and_layout(self):
        self.corrections = [dict(REPAIR, replacement="She might return.")]
        self.assertTrue(self.trial()[0]["withheld"][0]["quotation_change"])
        self.args.out = self.args.out.parent / "layout"
        self.corrections = [dict(number=3, cue="午雨", replacement="Rain at noon.")]
        row = self.trial()[0]
        self.assertEqual((row["method"], row["status"]), ("reconcile", "invalid"))

    def test_invalid_upstream_inputs_never_start_a_trial(self):
        case, draft, other = self.cases[0], self.working[0], self.other[0]
        for patch in ({"input": "foreign"}, {"method": "copy"}, {"id": "foreign"}, {"status": "invalid"},
                      {"changed": True}, {"changed": 0}, {"english": ["one", "two", "broken"]}):
            with self.subTest(patch), self.assertRaises(ValueError):
                prepare(case, draft, other | patch)
            with self.subTest(patch), self.assertRaises(ValueError):
                prepare(case, draft | patch, other)
        self.other.pop()
        with self.assertRaises(ValueError):
            self.trial()
        self.assertEqual(self.prompts, [])

    def test_incomplete_result_fails(self):
        self.omit = True
        with self.assertRaises(ValueError):
            self.trial()
