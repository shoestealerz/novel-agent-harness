import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import detail
import finish
import texture
from edit import publish
from protocol import load, save
from test_finish import change, pair


class DetailTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.args = argparse.Namespace(out=self.root / "detail", anchored=self.root / "working.jsonl",
                                       workers=1, batch=4, model="fake", effort=None)
        self.cases, self.drafts = map(list, zip(*(pair(i) for i in range(1, 6))))
        self.calls = []
        self.changes = [change()]
        self.missing = False

    def runner(self, prompt, schema, out, **kwargs):
        prefix, data = prompt.rsplit("\n", 1)
        cards = json.loads(data)
        self.calls.append((prefix + "\n", cards, kwargs["effort"]))
        edits = [dict(id=c["id"], corrections=self.changes) for c in reversed(cards)]
        if self.missing:
            edits.pop()
        return dict(answer=dict(edits=edits), seconds=1, cached=False,
                    usage=dict(input_tokens=2, cached_input_tokens=0, output_tokens=1, reasoning_output_tokens=0))

    def first(self):
        save(self.args.anchored, reversed(self.drafts))
        with contextlib.redirect_stdout(io.StringIO()):
            rows = detail.process(self.cases, self.args, self.runner)
            publish(self.args, rows)
        self.args.detail = self.args.out / "proposals.jsonl"
        self.args.out = self.root / "refinish"
        return rows

    def second(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return detail.refinish(self.cases, self.args, self.runner)

    def test_two_independent_passes(self):
        recovered = self.first()
        self.assertEqual([r["id"] for r in recovered], [c["id"] for c in self.cases])
        self.assertTrue(all(r["method"] == "detail" and r["changed"] == 2 for r in recovered))
        self.changes = []
        result = self.second()
        self.assertEqual([r["english"] for r in result], [r["english"] for r in recovered])
        self.assertTrue(all(r["method"] == "refinish" and not r["evidence"] for r in result))
        self.assertEqual([c[0] for c in self.calls], [texture.PROMPT] * 2 + [finish.PROMPT] * 2)
        self.assertEqual([c[2] for c in self.calls], ["high", "high", "xhigh", "xhigh"])
        self.assertEqual([len(c[1]) for c in self.calls], [4, 1, 4, 1])
        self.assertNotIn("private-", str(self.calls))
        self.assertEqual(self.calls[2][1][0]["english"][2], [3, "One\nbell."])
        self.assertEqual(self.calls[2][1][0]["earlier_english"], self.cases[0]["english"])
        for stage in ("detail", "refinish"):
            self.assertEqual(load(self.root / stage / "usage.json")[0]["calls"], 2)
        self.assertIsNone(self.args.effort)

    def test_overrides_locks_quotes_and_cues(self):
        self.args.effort = "medium"
        self.changes = [change(1, "灯灭", "At West Hall the lamp died."), change()]
        first = self.first()
        self.assertEqual(first[0]["withheld"][0]["missing"], ["went out"])
        self.args.effort = "high"
        self.changes = [change(1, "灯灭", "At West Hall the lamp died."),
                        change(2, "且慢", "Stop."), change(cue="天亮", replacement="Just\none bell.")]
        result = self.second()
        self.assertEqual([c[2] for c in self.calls], ["medium", "medium", "high", "high"])
        self.assertEqual(result[0]["english"], first[0]["english"])
        reasons = result[0]["withheld"]
        self.assertEqual(reasons[0]["missing"], ["went out"])
        self.assertTrue(reasons[1]["quotation_change"])
        self.assertTrue(reasons[2]["unsupported"])

    def test_validate_real_method_before_adapting(self):
        self.drafts[-1]["method"] = "detail"
        with self.assertRaises(ValueError):
            self.first()
        self.assertFalse(self.calls)
        self.args.detail = self.args.anchored
        with self.assertRaises(ValueError):
            self.second()
        self.assertFalse(self.calls)

    def test_mismatched_input_and_layout(self):
        for i, patch in enumerate(({"input": "foreign"}, {"status": "invalid"}, {"english": ["broken"]},
                                   {"changed": True}, {"protected": [{"number": 1, "expressions": ["lost"]}]})):
            self.args.detail = self.root / f"bad-{i}"
            rows = [dict(d, method="detail") for d in self.drafts]
            rows[-1].update(patch)
            save(self.args.detail, rows)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.second()
        self.assertFalse(self.calls)

    def test_bad_reply_coverage_fails(self):
        self.missing = True
        with self.assertRaises(ValueError):
            self.first()
        self.assertFalse((self.args.out / "proposals.jsonl").exists())

    def test_invalid_first_pass_cannot_feed_second(self):
        self.changes = [change(replacement="Missing line break.")]
        self.assertEqual(self.first()[0]["status"], "invalid")
        with self.assertRaises(ValueError):
            self.second()
        self.assertEqual(len(self.calls), 2)
