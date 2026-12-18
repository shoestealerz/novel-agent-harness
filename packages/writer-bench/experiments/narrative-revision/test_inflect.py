"""Test constrained resolution of alternate readings in synthetic scenes."""
from unittest.mock import patch

import inflect
from edit import render
from protocol import load, save
import test_duet


class Inflection(test_duet.DuetTest):
    def setUp(self):
        super().setUp()
        self.edit["fact"] = "The character pushed."
        self.args.upstream = "witness"
        self.args.draft = self.root / "voice"
        self.args.alternative = self.root / "reading"
        save(self.args.draft, [dict(r, method="witness") for r in self.first])
        save(self.args.alternative, [dict(r, method="reprise") for r in self.second])

    def test_record_third_reading_and_skip(self):
        rows = inflect.process(self.cases, self.args)
        self.assertEqual(rows[0]["english"][0], self.edit["replacement"])
        self.assertEqual(rows[1]["english"], self.first[1]["english"])
        one, = self.prompts
        self.assertEqual(one["other"], [[1, self.second[0]["english"][0]]])
        self.assertNotIn("earlier_english", one)
        self.assertEqual(rows[0]["method"], "inflect")
        with patch("inference._exec", side_effect=AssertionError("model called")):
            self.assertEqual(rows, inflect.process(self.cases, self.args))
            self.args.alternative = self.root / "other"
            save(self.args.alternative, [dict(r, method="reprise", changed_metadata=True) for r in self.second])
            with self.assertRaises(ValueError):
                inflect.process(self.cases, self.args)

    def test_second_and_unsupported(self):
        for i, (cue, fact) in enumerate((("推开", " "), ("云散", "Push"), ("推开", "…"))):
            self.args.out = self.root / f"blocked-{i}"
            self.edit.update(cue=cue, fact=fact)
            row, _ = inflect.process(self.cases, self.args)
            self.assertEqual(row["english"], self.first[0]["english"])
            self.assertEqual(len(row["withheld"]), 1)
            self.assertEqual(load(self.args.out / "facts.json")[0]["findings"][0]["cue"], cue)

    def test_no_edits_to_undisputed_paragraphs(self):
        self.edit.update(number=2, replacement="It rained.", cue="雨落")
        with self.assertRaises(ValueError):
            inflect.process(self.cases, self.args)

    def test_identity_and_incorrect_labels(self):
        self.args.alternative = self.args.draft
        with self.assertRaises(ValueError):
            inflect.process(self.cases, self.args)
        self.args.alternative = self.root / "same"
        save(self.args.alternative, [render(c, c, "reprise") for c in self.cases])
        self.assertEqual(len(inflect.process(self.cases, self.args)), 2)
        self.assertEqual(self.prompts, [])
