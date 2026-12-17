import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from edit import render
from proof import prepare, process
from protocol import load, save


def passage(i):
    case = {
        "id": f"private-case-{i}", "chapter": i, "start": 7,
        "english": ["At Jade Hall his uncle waited.", "“She will return.”", "Rain\nat noon."],
        "chinese": ["城南。", "舅父候于玉堂。", "“她或许会回来。”", "午雨。", "天晴。"],
        "zh_start": 3, "zh_focus": [4, 6], "terms": [["玉堂", "Jade Hall"]],
        "before": ["South of town."], "after": ["The sky cleared."],
        "alignment": {"verdict": "private-alignment"},
    }
    lines = ["His uncle waited at Jade Hall.", *case["english"][1:]]
    draft = render(case, {"english": lines}, "finish")
    draft.update(protected=[{"number": 1, "expressions": ["waited"]}],
                 withheld=[{"suggestion": "private-rejection"}], evidence=[{"cue": "private-cue"}])
    return case, draft


REPAIR = dict(number=2, cue="或许", replacement="“She may return.”")


class ProofTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name)
        self.args = argparse.Namespace(out=path / "trial", finish=path / "finish.jsonl",
                                       workers=1, batch=4, model="fake", effort="high")
        self.cases, self.drafts = map(list, zip(*(passage(i) for i in range(1, 6))))
        self.prompts = []
        self.corrections = [REPAIR]
        self.incomplete = False

    def runner(self, prompt, schema, out, **kwargs):
        self.prompts.append(prompt)
        cards = json.loads(prompt.splitlines()[-1])
        edits = [dict(id=card["id"], corrections=self.corrections) for card in reversed(cards)]
        if self.incomplete:
            edits.pop()
        return dict(answer=dict(edits=edits), seconds=1, cached=False,
                    usage=dict(input_tokens=2, cached_input_tokens=0, output_tokens=1, reasoning_output_tokens=0))

    def trial(self):
        save(self.args.finish, reversed(self.drafts))
        with contextlib.redirect_stdout(io.StringIO()):
            return process(self.cases, self.args, self.runner)

    def test_anonymous_single_stage_and_local_repair(self):
        rows = self.trial()
        self.assertEqual(load(self.args.out / "usage.json")[0]["calls"], 2)
        self.assertNotIn("private-", str(self.prompts))
        card = json.loads(self.prompts[0].splitlines()[-1])[0]
        self.assertEqual(card["earlier_english"], self.cases[0]["english"])
        self.assertEqual(card["zh_focus"], self.cases[0]["chinese"][1:4])
        self.assertEqual(card["english"][0], [1, self.drafts[0]["english"][0]])
        self.assertEqual([r["id"] for r in rows], [c["id"] for c in self.cases])
        for row, draft in zip(rows, self.drafts, strict=True):
            self.assertEqual(row["method"], "proof")
            self.assertEqual(row["input"], draft["input"])
            self.assertEqual(row["english"], [draft["english"][0], REPAIR["replacement"], "Rain\nat noon."])
            self.assertEqual(row["evidence"], [{"paragraph": 8, "cue": "或许"}])

    def test_earlier_prose_is_not_a_default_replacement(self):
        self.corrections = []
        row = self.trial()[0]
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(row["changed"], 1)
        self.assertEqual(row["evidence"], [])

    def test_unsupported_and_unlocked_changes_held(self):
        self.corrections += [
            dict(number=1, cue="舅父", replacement="His uncle tarried at Emerald Hall."),
            dict(number=3, cue="天晴", replacement="Clear\nat noon."),
        ]
        row = self.trial()[0]
        self.assertEqual(row["withheld"][0]["missing"], ["Jade Hall", "waited"])
        self.assertTrue(row["withheld"][1]["unsupported"])
        self.assertEqual(row["english"][1], REPAIR["replacement"])
        self.assertEqual(row["english"][2], self.drafts[0]["english"][2])

    def test_quotations_and_layout(self):
        self.corrections = [dict(REPAIR, replacement="She may return.")]
        row = self.trial()[0]
        self.assertTrue(row["withheld"][0]["quotation_change"])
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.args.out = self.args.out.parent / "bad-layout"
        self.corrections = [dict(number=3, cue="午雨", replacement="Noon rain.")]
        invalid = self.trial()[0]
        self.assertEqual(invalid["method"], "proof")
        self.assertEqual(invalid["status"], "invalid")

    def test_method_and_input_validation(self):
        case, draft = passage(1)
        for change in ({"method": "anchored"}, {"status": "invalid"}, {"changed": True},
                       {"input": "stale"}, {"english": []}, {"protected": [{"number": 8, "expressions": []}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                prepare(case, draft | change)
        self.drafts.pop()
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.prompts)

    def test_missing_answer_fails_closed(self):
        self.incomplete = True
        with self.assertRaises(ValueError):
            self.trial()
