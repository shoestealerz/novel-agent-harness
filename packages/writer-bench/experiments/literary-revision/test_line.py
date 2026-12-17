import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from edit import render
from line import process
from protocol import load, save


def passage(n):
    case = {
        "id": f"private-{n}", "chapter": n, "start": 11, "zh_start": 8, "zh_focus": [9, 10],
        "before": ["He listened."], "after": ["Stillness."], "terms": [["北塔", "North Tower"]],
        "chinese": ["他侧耳。", f"北塔钟声或有{n}下。", "“再听。”", "寂然。"],
        "english": [f"Maybe {n} strokes from North Tower.", "“Listen again.”"],
        "alignment": {"note": "private-alignment"},
    }
    working = [f"The bell at North Tower may have sounded {n} times.", "“Listen again.”"]
    draft = render(case, {"english": working}, "direct")
    draft["review"] = "private-note"
    return case, draft


class LineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.args = argparse.Namespace(out=Path(tmp.name) / "line", direct=Path(tmp.name) / "direct.jsonl",
                                       workers=1, batch=4, effort="high", model="fake")
        self.cases, self.drafts = map(list, zip(*(passage(i) for i in range(2, 7))))
        self.prompts = []
        self.change = self.recast
        self.missing = False

    def recast(self, card):
        n = card["zh_focus"][0][-3]
        return [dict(number=1, cue="或有", replacement=f"North Tower's bell may have struck {n} times.")]

    def runner(self, prompt, schema, out, **kwargs):
        self.prompts.append(prompt)
        cards = json.loads(prompt.splitlines()[-1])
        edits = [dict(id=c["id"], corrections=self.change(c)) for c in reversed(cards)]
        if self.missing:
            edits.pop()
        return dict(answer=dict(edits=edits), seconds=1, cached=False,
                    usage=dict(input_tokens=2, cached_input_tokens=0, output_tokens=1, reasoning_output_tokens=0))

    def trial(self):
        save(self.args.direct, reversed(self.drafts))
        with contextlib.redirect_stdout(io.StringIO()):
            return process(self.cases, self.args, self.runner)

    def test_anonymous_batches_and_reordered_edits(self):
        rows = self.trial()
        self.assertEqual(load(self.args.out / "usage.json")[0]["calls"], 2)
        self.assertNotIn("private-", str(self.prompts))
        card = json.loads(self.prompts[0].splitlines()[-1])[0]
        self.assertEqual(card["english"][0], [1, self.drafts[0]["english"][0]])
        self.assertEqual(card["earlier_english"], self.cases[0]["english"])
        self.assertEqual(card["zh_focus"], self.cases[0]["chinese"][1:3])
        for case, row in zip(self.cases, rows, strict=True):
            self.assertEqual(row["id"], case["id"])
            self.assertEqual(row["method"], "line")
            self.assertEqual(row["english"][0], f"North Tower's bell may have struck {case['chapter']} times.")
            self.assertEqual(row["evidence"], [{"paragraph": 11, "cue": "或有"}])

    def test_no_correction_keeps_direct(self):
        self.change = lambda c: []
        self.assertEqual(self.trial()[0]["english"], self.drafts[0]["english"])

    def test_hold_quote_or_name_loss(self):
        self.change = lambda c: [
            dict(number=1, cue="北塔", replacement="The bell may have rung."),
            dict(number=2, cue="再听", replacement="Listen once more."),
        ]
        row = self.trial()[0]
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(row["withheld"][0]["missing"], ["North Tower"])
        self.assertTrue(row["withheld"][1]["quotation_change"])
        self.assertEqual(row["withheld"][1]["paragraph"], 12)

    def test_neighbor_cue_withheld_without_discarding_supported_change(self):
        self.change = lambda c: self.recast(c) + [dict(number=2, cue="寂然", replacement="“Again.”")]
        row = self.trial()[0]
        self.assertTrue(row["withheld"][0]["unsupported"])
        self.assertEqual(row["english"], ["North Tower's bell may have struck 2 times.", "“Listen again.”"])

    def test_reject_mixed_upstream_before_calls(self):
        self.drafts[-1]["method"] = "finish"
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.prompts)

    def test_incomplete_reply_fails(self):
        self.missing = True
        with self.assertRaises(ValueError):
            self.trial()
