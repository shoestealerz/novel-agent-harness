"""Exercise the two-draft repair with synthetic complete and partial scenes."""
import json
from unittest.mock import patch

import reprise
from edit import render
from protocol import compact, load, save
from test_evidence import Study, TOKENS
from test_workshop import example


class RepriseTests(Study):
    def setUp(self):
        super().setUp()
        self.args.draft = self.root / "folio"
        self.args.control = self.root / "fourth"
        self.args.chapters = self.root / "chapters"
        self.args.upstream = "folio"
        self.args.budget = 3000
        self.args.batch = 1
        self.packets = []
        self.changes = [dict(number=1, cue="推开", replacement="He pushed the Blue Gate open.")]
        cases, chapters, _ = map(list, zip(example(1), example(3)))
        for case, chapter in zip(cases, chapters):
            chapter["chinese"] = [*chapter["chinese"], "云散。"]
            case["english"] = [*case["english"], "Rain fell."]
            case["after"] = []
            case["zh_focus"][1] = 3
            case["alignment"].update(last=3, last_cue="雨落")
        self.cases = cases
        self.base = [render(c, {"english": ["He pushed open the Blue Gate.", "Rain fell."]}, "fourth")
                     for c in cases]
        self.working = [render(cases[0], {"english": ["He opened the Blue Gate.", "Rain fell."]}, "folio"),
                        dict(self.base[1], method="folio")]
        save(self.args.chapters, chapters)
        save(self.args.draft, self.working)
        save(self.args.control, self.base[::-1])

    def transcript(self, args, prompt, schema, timeout):
        card, = json.loads(prompt.splitlines()[-1])
        self.packets.append(card)
        answer = {"edits": [dict(id=card["id"], corrections=self.changes)]}
        events = [{"type": "thread.started"}, {"type": "turn.started"},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
                  {"type": "turn.completed", "usage": TOKENS}]
        return "\n".join(map(compact, events)).encode(), 0

    def test_confined_repair_and_exact_replay(self):
        rows = reprise.process(self.cases, self.args)
        self.assertEqual(rows[0]["english"], ["He pushed the Blue Gate open.", "Rain fell."])
        self.assertEqual(rows[1]["english"], self.base[1]["english"])
        card, = self.packets
        self.assertEqual(card["previous"], [[1, self.base[0]["english"][0]]])
        self.assertEqual(card["zh_after"], ["云散。"])
        self.assertNotIn("earlier_english", card)
        self.assertNotIn("hidden-", compact(card))
        self.assertEqual([r["changed"] for r in load(self.args.out / "bindings.jsonl")], [[1], []])
        with patch("inference._exec", side_effect=AssertionError("unexpected model call")):
            self.assertEqual(reprise.process(self.cases, self.args), rows)
            self.args.control = self.root / "different"
            save(self.args.control, [self.base[0], dict(self.base[1], note="changed")])
            with self.assertRaises(ValueError):
                reprise.process(self.cases, self.args)

    def test_unsupported_cue(self):
        self.changes[0]["cue"] = "云散"
        first, _ = reprise.process(self.cases, self.args)
        self.assertEqual(first["english"], self.working[0]["english"])
        self.assertTrue(first["withheld"][0]["unsupported"])

    def test_forbid_changes_outside_revision(self):
        self.changes[0].update(number=2, cue="雨落", replacement="It rained.")
        with self.assertRaises(ValueError):
            reprise.process(self.cases, self.args)

    def test_wrong_control_and_upstream(self):
        self.args.upstream = "other"
        with self.assertRaises(ValueError):
            reprise.process(self.cases, self.args)
        self.args.upstream = "folio"
        self.args.control = self.args.draft
        with self.assertRaises(ValueError):
            reprise.process(self.cases, self.args)
        self.assertEqual(self.packets, [])

    def test_all_identical(self):
        self.args.draft = self.root / "unchanged"
        save(self.args.draft, [dict(r, method="folio") for r in self.base])
        rows = reprise.process(self.cases, self.args)
        self.assertEqual(len(rows), 2)
        self.assertEqual(self.packets, [])
        self.assertFalse((self.args.out / "restore").exists())
