"""Isolated synthetic chapter readings and editing boundaries."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import folio
from edit import render
from protocol import load, save
from test_workshop import example


class FolioTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))
        self.args = folio.parser().parse_args([
            "--cases", str(self.root / "cases"), "--chapters", str(self.root / "chapters"),
            "--draft", str(self.root / "draft"), "--out", str(self.root / "run"), "--upstream", "fourth",
        ])
        self.args.workers = 1
        self.cards = []
        self.corrections = []

    def call(self, prompt, schema, out, **kwargs):
        self.assertNotIn("hidden-", prompt)
        card, = json.loads(prompt.rsplit("\n", 1)[1])
        self.cards.append(card)
        answer = dict(edits=[dict(id=card["id"], corrections=self.corrections)])
        return dict(answer=answer, seconds=1, cached=False,
                    usage=dict(input_tokens=2, cached_input_tokens=0, output_tokens=1, reasoning_output_tokens=0))

    def run_scene(self, scenes, previous=None):
        cases, chapters, drafts = zip(*scenes)
        save(self.args.chapters, [*(previous or []), *chapters])
        save(self.args.draft, [dict(d, method="fourth", score="hidden-score") for d in reversed(drafts)])
        return folio.process(list(cases), self.args, self.call)

    def test_full_chinese_in_order_with_no_english_neighbors(self):
        self.assertEqual((self.args.batch, self.args.effort), (1, "xhigh"))
        self.args.budget = 0
        scenes = [example(3), example(8)]
        for i, (case, chapter, draft) in enumerate(scenes):
            case["zh_start"] += 2
            case["zh_focus"] = [4, 4]
            case["alignment"].update(first=4, last=4, confidence="partial")
            chapter["chinese"] = [f"序{i}", "月上。", *case["chinese"], "天明。", f"终{i}"]
            chapter["english"].append("hidden-future")
            draft.update(render(case, {"english": ["He pushed open the Blue Gate."]}, "fourth"))
        rows = self.run_scene(scenes)
        self.assertEqual(len(self.cards), 2)
        self.assertNotEqual(self.cards[0]["id"], self.cards[1]["id"])
        for card, (case, chapter, draft), row in zip(self.cards, scenes, rows, strict=True):
            self.assertEqual(card["zh_before"] + card["zh_focus"] + card["zh_after"], chapter["chinese"])
            self.assertEqual(card["zh_focus"], ["他推开青门。"])
            self.assertEqual([card[k] for k in ("en_before", "en_after", "prior_terms")], [[], [], []])
            self.assertEqual(card["earlier_english"], case["english"])
            self.assertEqual(card["english"], [[1, draft["english"][0]]])
            self.assertEqual(card["boundary"], "partial")
            self.assertEqual((row["method"], row["english"]), ("folio", draft["english"]))
        self.assertEqual(load(self.args.out / "chapter/usage.json")[0]["calls"], 2)
        self.assertEqual(rows, self.run_scene(scenes))

    def test_tentative_previous_terms_and_local_evidence(self):
        previous = dict(chapter=2, chinese=["青门关闭。", "风起。", "他去了青门。"],
                        english=["Blue Gate stood shut.", "hidden-wind", "He left for Blue Gate."])
        self.corrections = [dict(number=1, cue="推开", replacement="He pushed open the Blue Gate.")]
        row, = self.run_scene([example(3)], [previous])
        self.assertEqual(self.cards[0]["prior_terms"], [["青门", "Blue Gate"]])
        self.assertNotIn("风起。", self.cards[0]["zh_before"])
        self.assertEqual(row["evidence"], [{"paragraph": 2, "cue": "推开"}])

    def test_no_correction_from_later_evidence_or_missing_name(self):
        scene = example()
        scene[1]["chinese"] = scene[1]["chinese"] + ["天明。"]
        for i, (cue, replacement) in enumerate((("天明", "He pushed open the Blue Gate."),
                                                ("推开", "He pushed open the door."))):
            self.args.out = self.root / f"held-{i}"
            self.corrections = [dict(number=1, cue=cue, replacement=replacement)]
            row, = self.run_scene([scene])
            self.assertEqual(row["status"], "unchanged")
            self.assertEqual(row["withheld"][0]["suggestion"], replacement)

    def test_inclusive_character_limit_and_no_partial_calls(self):
        final = example(4)
        zh = final[1]["chinese"]
        final[1]["chinese"] = [*zh, "雪" * (40_001 - sum(map(len, zh)))]
        with self.assertRaisesRegex(ValueError, "40,000"):
            self.run_scene([example(), final])
        self.assertFalse(self.cards)
        self.args.chapters = self.root / "exact"
        self.args.draft = self.root / "one"
        final[1]["chinese"][-1] = final[1]["chinese"][-1][:-1]
        self.run_scene([final])
        self.assertEqual(sum(len(line) for field in ("zh_before", "zh_focus", "zh_after")
                             for line in self.cards[0][field]), 40_000)

    def test_reject_batch_or_chapter_mismatch_before_calls(self):
        for size in (0, 2, True):
            self.args.batch = size
            with self.assertRaisesRegex(ValueError, "one passage"):
                self.run_scene([example()])
        self.args.batch = 1
        self.args.chapters = self.root / "different"
        scene = example()
        scene[1]["chinese"] = ["夜深。", "一扇门。", "雨落。"]
        with self.assertRaises(ValueError):
            self.run_scene([scene])
        self.assertFalse(self.cards)
