"""Cross-check two chapter drafts with synthetic evidence."""
import json
from unittest.mock import patch

import duet
from edit import render
from protocol import compact, load, save
from test_evidence import Study, TOKENS
from test_workshop import example


class DuetTest(Study):
    def setUp(self):
        super().setUp()
        args = self.args
        args.batch, args.budget, args.upstream = 1, 100, "folio"
        args.chapters = self.root / "sources"
        args.draft = self.root / "first"
        args.alternative = self.root / "second"
        cases, chapters, _ = map(list, zip(example(), example(3)))
        for c, ch in zip(cases, chapters):
            c["english"] = ch["english"][1:]
            c["after"] = []
            c["zh_focus"] = [2, 3]
            c["alignment"].update(last=3, last_cue="雨落")
            ch["chinese"] = [*ch["chinese"], "门口有人。"]
        self.cases = cases
        self.first = [render(c, c, "folio") for c in cases]
        self.second = [render(cases[0], {"english": ["He pushed open the Blue Gate.", "Rain fell."]}, "temper"),
                       render(cases[1], cases[1], "temper")]
        save(args.chapters, chapters)
        save(args.draft, self.first)
        save(args.alternative, self.second[::-1])
        self.prompts = []
        self.edit = dict(number=1, cue="推开", replacement="He pushed the Blue Gate open.")

    def transcript(self, args, prompt, schema, timeout):
        card, = json.loads(prompt.splitlines()[-1])
        self.prompts.append(card)
        answer = {"edits": [dict(id=card["id"], corrections=[self.edit])]}
        return "\n".join(map(compact, [
            {"type": "thread.started"}, {"type": "turn.started"},
            {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
            {"type": "turn.completed", "usage": TOKENS},
        ])).encode(), 0

    def test_record_third_reading_and_skip(self):
        rows = duet.process(self.cases, self.args)
        self.assertEqual(rows[0]["english"][0], self.edit["replacement"])
        self.assertEqual(rows[1]["english"], self.cases[1]["english"])
        self.assertEqual([r["roles"] for r in load(self.args.out / "choices.jsonl")],
                         [["new", "same"], ["same", "same"]])
        card, = self.prompts
        self.assertEqual(card["second"], [[1, self.second[0]["english"][0]]])
        self.assertEqual(card["zh_after"], ["门口有人。"])
        for field in ("folio", "temper", "hidden-", "earlier_english", "method"):
            self.assertNotIn(field, compact(card))
        with patch("inference._exec", side_effect=AssertionError("model called")):
            self.assertEqual(duet.process(self.cases, self.args), rows)
            self.args.alternative = self.root / "different"
            save(self.args.alternative, [self.second[0], dict(self.second[1], x="altered")])
            with self.assertRaises(ValueError):
                duet.process(self.cases, self.args)

    def test_second_and_unsupported(self):
        self.edit["replacement"] = self.second[0]["english"][0]
        for cue, role in (("推开", "second"), ("门口有人", "working")):
            self.args.out = self.root / ("trial-" + role)
            self.edit["cue"] = cue
            rows = duet.process(self.cases, self.args)
            self.assertEqual(load(self.args.out / "choices.jsonl")[0]["roles"][0], role)
            self.assertEqual(bool(rows[0]["withheld"]), role == "working")

    def test_no_edits_to_undisputed_paragraphs(self):
        self.edit.update(number=2, replacement="It rained.", cue="雨落")
        with self.assertRaises(ValueError):
            duet.process(self.cases, self.args)

    def test_identity_and_incorrect_labels(self):
        self.args.alternative = self.args.draft
        with self.assertRaises(ValueError):
            duet.process(self.cases, self.args)
        self.args.alternative = self.root / "same"
        save(self.args.alternative, [dict(r, method="temper") for r in self.first])
        self.assertEqual(len(duet.process(self.cases, self.args)), 2)
        self.assertEqual(self.prompts, [])
