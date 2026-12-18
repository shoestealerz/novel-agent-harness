"""Validate bilingual context, identity and edit gates without remote inference."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import workshop
from edit import render
from protocol import save
from restore import SCHEMA


def example(n=1):
    row = dict(id=f"hidden-{n}", chapter=n, start=2, before=["It was late."], after=["Rain fell."],
               english=["He opened the Blue Gate."], chinese=["夜深。", "他推开青门。", "雨落。"],
               zh_start=1, zh_focus=[2, 2], terms=[["青门", "Blue Gate"]],
               alignment=dict(confidence="clear", first=2, last=2, first_cue="他推", last_cue="青门",
                              note="hidden-note"))
    chapter = dict(chapter=n, english=row["before"]+row["english"]+row["after"], chinese=row["chinese"])
    draft = render(row, row, "original")
    draft["withheld"] = ["hidden-item"]
    return row, chapter, draft


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        root = Path(self.enterContext(TemporaryDirectory()))
        self.args = SimpleNamespace(chapters=root / "chapters", draft=root / "draft", upstream="original",
                                    out=root / "trial", budget=500, batch=2, workers=1, retry_failed=0,
                                    model="synthetic", effort="high")
        self.cases, chapters, drafts = map(list, zip(example(), example(2), example(3)))
        save(self.args.chapters, chapters)
        save(self.args.draft, reversed(drafts))
        self.drafts, self.cards = workshop.prepare(self.cases, self.args)

    def answer(self, cue="青门", number=1, replacement="He pushed the Blue Gate open."):
        return [dict(id=c["id"], corrections=[dict(number=number, replacement=replacement, cue=cue)])
                for c in self.cards[::-1]]

    def apply(self, answers):
        return workshop.apply(self.cases, self.drafts, self.cards, answers, "new")

    def test_fields_and_input_checks(self):
        self.assertNotIn("hidden-", json.dumps(self.cards))
        self.assertEqual(self.cards[0]["en_before"], ["It was late."])
        self.assertEqual(self.cards[0]["zh_focus"], ["他推开青门。"])
        self.assertEqual(self.cards[0]["english"], [(1, "He opened the Blue Gate.")])
        self.args.upstream = "direct"
        with self.assertRaises(ValueError):
            workshop.prepare(self.cases, self.args)
        self.args.upstream = "original"
        self.cards[0]["zh_focus"] = ["假"]
        with self.assertRaises(ValueError):
            self.apply(self.answer())

    def test_only_verified_replacements(self):
        rows = self.apply(self.answer())
        self.assertEqual(rows[0]["method"], "new")
        self.assertEqual(rows[0]["changed"], 1)
        self.assertEqual(rows[0]["evidence"][0]["paragraph"], 2)
        for opts in [dict(cue="。"), dict(cue="雨落"), dict(replacement="He pushed it open.")]:
            row = self.apply(self.answer(**opts))[0]
            self.assertEqual(row["changed"], 0)
            self.assertEqual(len(row["withheld"]), 1)
            self.assertEqual(row["withheld"][0]["cue"], opts.get("cue", "青门"))
        for val in [self.answer(number=0), self.answer()[:-1], self.answer(replacement=" ")]:
            with self.assertRaises(ValueError):
                self.apply(val)

    def test_batches_and_retry_guards(self):
        def run(prompt, schema, out, **kwargs):
            cards = json.loads(prompt.rsplit("\n", 1)[-1])
            self.assertLessEqual(len(cards), 2)
            self.assertNotIn("hidden-", prompt)
            answer = dict(edits=[dict(id=c["id"], corrections=[]) for c in reversed(cards)])
            return dict(answer=answer, seconds=1, cached=False, usage=dict(input_tokens=2, output_tokens=1,
                        cached_input_tokens=0, reasoning_output_tokens=0))

        def ask(stage="correction", runner=run):
            return workshop.ask(self.cases, self.cards, self.args, stage, "Edit", SCHEMA, "edits", runner)
        responses = ask()
        self.assertEqual([r["id"] for r in responses], [c["id"] for c in self.cards])
        with self.assertRaises(ValueError):
            ask("../escape")
        with self.assertRaises(RuntimeError):
            ask(runner=None)
