"""Exercise the single-pass editor against synthetic fourth-stage proposals."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import temper
from edit import render
from inference import _check
from protocol import digest, load, save
from test_workshop import example


class TemperTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))
        self.args = temper.parser().parse_args([
            "--cases", str(self.root / "cases"), "--chapters", str(self.root / "chapters"),
            "--draft", str(self.root / "draft"), "--upstream", "fourth", "--out", str(self.root / "out"),
            "--workers", "1", "--budget", "0",
        ])
        self.cases, self.chapters, drafts = map(list, zip(example(3), example(7)))
        for i, chapter in enumerate(self.chapters):
            chapter["chinese"] = [*chapter["chinese"], f"末段{i}。"]
            chapter["english"].append("hidden-future")
        self.drafts = [dict(draft, method="fourth", score="hidden-score") for draft in drafts]
        self.drafts[1].update(render(self.cases[1], {"english": ["He pushed the Blue Gate open."]}, "fourth"))
        save(self.args.chapters, self.chapters)
        save(self.args.draft, self.drafts[::-1])
        self.change = dict(number=1, cue="推开", replacement="He pushed open the Blue Gate.")
        self.calls = []
        self.omit = False

    def reply(self, prompt, schema, out, **kwargs):
        path = out / "synthetic.json"
        request = digest([prompt, schema, kwargs])
        if path.exists():
            item, = load(path)
            self.assertEqual(item["request"], request)
            return dict(item["reply"], cached=True)
        self.assertNotIn("hidden-", prompt)
        card, = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append(card)
        changes = [self.change] if card["zh_after"][-1] == "末段0。" else []
        answer = {"edits": [] if self.omit else [dict(id=card["id"], corrections=changes)]}
        _check(schema, answer)
        result = dict(answer=answer, seconds=1,
                      usage=dict(input_tokens=10, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=0))
        save(path, [dict(request=request, reply=result)])
        return dict(result, cached=False)

    def process(self):
        return temper.process(self.cases, self.args, self.reply)

    def test_isolated_chapter_readings_and_immutable_replay(self):
        self.assertEqual((self.args.batch, self.args.model, self.args.effort), (1, "gpt-6.3-astra", "max"))
        rows = self.process()
        self.assertEqual(len(self.calls), 2)
        for card, chapter, row, draft in zip(self.calls, self.chapters, rows, self.drafts, strict=True):
            self.assertEqual(card["zh_before"] + card["zh_focus"] + card["zh_after"], chapter["chinese"])
            self.assertEqual(card["zh_focus"], ["他推开青门。"])
            self.assertEqual((card["en_before"], card["en_after"]), ([], []))
            self.assertEqual(card["english"], [[1, draft["english"][0]]])
            self.assertEqual(row["method"], "temper")
        self.assertEqual(rows[0]["evidence"], [{"paragraph": 2, "cue": "推开"}])
        self.assertEqual(rows[1]["english"], self.drafts[1]["english"])
        self.assertEqual(load(self.args.out / "chapter/usage.json")[0]["calls"], 2)
        self.calls.clear()
        self.assertEqual(self.process(), rows)
        self.assertFalse(self.calls)
        self.args.chapters = self.root / "changed"
        self.chapters[1]["chinese"][-1] = "另一个结尾。"
        save(self.args.chapters, self.chapters)
        with self.assertRaises(ValueError):
            self.process()
        self.assertFalse(self.calls)

    def test_hold_context_only_cues_and_lost_expressions(self):
        original = self.change
        for i, patch in enumerate((dict(cue="末段"), dict(cue="。"), dict(replacement="He pushed open the door."))):
            self.args.out = self.root / f"held-{i}"
            self.change = original | patch
            with self.subTest(i):
                row = self.process()[0]
                self.assertEqual(row["english"], self.drafts[0]["english"])
                self.assertEqual(len(row["withheld"]), 1)

    def test_wrong_upstream_batch_and_oversized_chapter_stop_before_requests(self):
        self.args.upstream = "folio"
        with self.assertRaises(ValueError):
            self.process()
        self.args.upstream = "fourth"
        self.args.batch = 2
        with self.assertRaises(ValueError):
            self.process()
        self.args.batch = 1
        self.args.chapters = self.root / "oversized"
        self.chapters[1]["chinese"].append("雪" * 40_000)
        save(self.args.chapters, self.chapters)
        with self.assertRaises(ValueError):
            self.process()
        self.assertFalse(self.calls)

    def test_missing_id_and_out_of_range_correction(self):
        self.omit = True
        with self.assertRaises(ValueError):
            self.process()
        self.omit = False
        self.args.out = self.root / "bad-number"
        self.change["number"] = 2
        with self.assertRaises(ValueError):
            self.process()
