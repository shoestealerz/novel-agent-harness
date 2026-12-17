import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from edit import render
from protocol import load, save
from texture import process


def sample(i):
    case = {
        "id": f"private-{i}", "chapter": i, "start": 5, "terms": [["东门", "East Gate"]],
        "zh_start": 2, "zh_focus": [3, 4], "chinese": ["入夜。", "月牙钩住东门。", "“钩住了？”", "他笑了。"],
        "english": ["The moon was above East Gate.", "“Above it?”"],
        "before": ["Night fell."], "after": ["He smiled."], "alignment": {"note": "private-alignment"},
    }
    draft = render(case, {"english": ["The crescent hung over East Gate.", "“Above it?”"]}, "finish")
    draft.update(protected=[{"number": 1, "expressions": ["crescent"]}],
                 evidence=[{"cue": "private-evidence"}], withheld=[{"suggestion": "private-alternative"}])
    return case, draft


HOOK = dict(number=1, cue="月牙钩住东门", replacement="The crescent hooked East Gate.")
ECHO = dict(number=2, cue="钩住了", replacement="“Hooked it?”")


class TextureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.args = argparse.Namespace(out=Path(tmp.name) / "run", finish=Path(tmp.name) / "drafts",
                                       workers=1, batch=4, model="fake", effort="high")
        self.cases, self.drafts = map(list, zip(*(sample(i) for i in range(1, 6))))
        self.prompts = []
        self.changes = [HOOK, ECHO]
        self.missing = False

    def runner(self, prompt, schema, out, **kwargs):
        self.prompts.append(prompt)
        cards = json.loads(prompt.splitlines()[-1])
        edits = [dict(id=c["id"], corrections=self.changes) for c in reversed(cards)]
        if self.missing:
            edits.pop()
        return dict(answer=dict(edits=edits), seconds=1, cached=False,
                    usage=dict(input_tokens=2, cached_input_tokens=0, output_tokens=1, reasoning_output_tokens=0))

    def trial(self):
        save(self.args.finish, reversed(self.drafts))
        with contextlib.redirect_stdout(io.StringIO()):
            return process(self.cases, self.args, self.runner)

    def test_one_pass_uses_anonymous_text_and_preserves_mapping(self):
        rows = self.trial()
        self.assertEqual(load(self.args.out / "usage.json")[0]["calls"], 2)
        self.assertNotIn("private-", str(self.prompts))
        card = json.loads(self.prompts[0].splitlines()[-1])[0]
        self.assertEqual(card["earlier_english"], self.cases[0]["english"])
        self.assertEqual(card["english"][0], [1, self.drafts[0]["english"][0]])
        self.assertEqual(card["zh_focus"], self.cases[0]["chinese"][1:3])
        self.assertEqual([r["id"] for r in rows], [c["id"] for c in self.cases])
        for row, draft in zip(rows, self.drafts, strict=True):
            self.assertEqual(row["method"], "texture")
            self.assertEqual(row["input"], draft["input"])
            self.assertEqual(row["english"], [HOOK["replacement"], ECHO["replacement"]])
            self.assertEqual([entry["paragraph"] for entry in row["evidence"]], [5, 6])

    def test_empty_corrections_keep_working_copy(self):
        self.changes = []
        row = self.trial()[0]
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(row["evidence"], [])

    def test_withhold_lost_expression_and_changed_quotation(self):
        self.changes = [dict(HOOK, replacement="The moon snagged the gate."), dict(ECHO, replacement="Hooked it?")]
        row = self.trial()[0]
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(row["withheld"][0]["missing"], ["East Gate", "crescent"])
        self.assertTrue(row["withheld"][1]["quotation_change"])

    def test_neighbor_cannot_support_change(self):
        self.changes = [HOOK, dict(ECHO, cue="他笑了")]
        row = self.trial()[0]
        self.assertEqual(row["english"], [HOOK["replacement"], self.drafts[0]["english"][1]])
        self.assertTrue(row["withheld"][0]["unsupported"])

    def test_invalid_upstream_rejected_before_calls(self):
        self.drafts[-1]["method"] = "direct"
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.prompts)

    def test_incomplete_answer_fails(self):
        self.missing = True
        with self.assertRaises(ValueError):
            self.trial()
