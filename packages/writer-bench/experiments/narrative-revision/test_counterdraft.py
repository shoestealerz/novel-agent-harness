"""Exercise both counterdraft stages on invented examples with a local runner."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import counterdraft
from edit import render
from inference import _check
from protocol import load, save


def example(n):
    focus = ["他只推开青门。", "“谁？”" if n == 1 else "“何人？”"]
    chapter = {
        "chapter": n, "english": ["Dusk.", "He opened the Blue Gate.", "“Who?”", "It snowed."],
        "chinese": ["天晚了。", *focus, "下雪了。"],
    }
    case = {
        "chapter": n, "id": f"private-id-{n}", "start": 2, "english": chapter["english"][1:3],
        "before": ["Dusk."], "after": ["It snowed."], "terms": [["青门", "Blue Gate"]],
        "zh_start": 1, "zh_focus": [2, 3], "chinese": chapter["chinese"],
        "alignment": {"confidence": "partial", "note": "private-note"},
    }
    return case, chapter, dict(render(case, case, "original"), withheld=["private-review"])


class CounterdraftTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        root = Path(self.enterContext(TemporaryDirectory()))
        self.args = SimpleNamespace(
            chapters=root / "chapters", draft=root / "original", out=root / "run", upstream="original",
            model="synthetic", effort="high", workers=1, batch=2, budget=500, retry_failed=0,
        )
        self.cases, chapters, drafts = map(list, zip(example(1), example(2)))
        save(self.args.chapters, chapters)
        save(self.args.draft, reversed(drafts))
        self.requests = []
        self.notes = [
            dict(kind="文意", paragraph=1, cue="只推开", note="只写推开，未说走进。"),
            dict(kind="声口", paragraph=2, cue="谁", note="问得极短。"),
            dict(kind="留白", paragraph=1, cue="下雪", note="邻段证据。"),
            dict(kind="文意", paragraph=1, cue="只推开", note="重复证据。"),
            dict(kind="文意", paragraph=2, cue="。", note="标点证据。"),
            dict(kind="留白", paragraph=0, cue="只", note="段号越界。"),
        ]
        self.corrections = [dict(number=1, cue="只推开", replacement="He merely pushed the Blue Gate open.")]
        self.missing = None

    def reply(self, prompt, schema, out, **kwargs):
        stage = out.parent.parent.name
        cards = json.loads(prompt.rsplit("\n", 1)[-1])
        self.requests.append((stage, cards, prompt))
        replies = cards[:1] if stage == self.missing else cards[::-1]
        if stage == "reading":
            answer = {"readings": [dict(id=c["id"], notes=self.notes) for c in replies]}
        else:
            answer = {"edits": [dict(id=c["id"], corrections=self.corrections) for c in replies]}
        _check(schema, answer)
        return dict(answer=answer, cached=False, seconds=1, usage=dict(
            input_tokens=10, cached_input_tokens=0, output_tokens=3, reasoning_output_tokens=1,
        ))

    def process(self):
        return counterdraft.process(self.cases, self.args, self.reply)

    def test_source_isolation_and_note_routing(self):
        rows = self.process()
        first, second = self.requests
        self.assertEqual([first[0], second[0]], ["reading", "draft"])
        self.assertNotIn("private-", first[2] + second[2])
        for card in first[1]:
            self.assertEqual(set(card), {"id", "zh_focus", "zh_before", "zh_after"})
            self.assertEqual(card["zh_before"], ["天晚了。"])
            self.assertEqual(card["zh_after"], ["下雪了。"])
        self.assertNotIn("Blue Gate", first[2])
        self.assertNotIn("Dusk.", first[2])
        self.assertNotIn("证据", json.dumps(second[1], ensure_ascii=False))
        records = load(self.args.out / "notes.jsonl")
        self.assertEqual([r["id"] for r in records], [card["id"] for card in first[1]])
        self.assertEqual([r["accepted"] for r in records], [self.notes[:2], self.notes[:1]])
        self.assertEqual([r["reason"] for r in records[0]["rejected"]],
                         ["cue", "duplicate", "cue", "paragraph"])
        for i, card in enumerate(second[1]):
            self.assertEqual(card["notes"], records[i]["accepted"])
            self.assertEqual(card["english"], [[1, "He opened the Blue Gate."], [2, "“Who?”"]])
            self.assertNotIn("earlier_english", card)
            self.assertEqual(card["names_and_terms"], [["青门", "Blue Gate"]])
            self.assertEqual(card["boundary"], "partial")
            self.assertIn("prior_terms", card)
        self.assertEqual([r["id"] for r in rows], [c["id"] for c in self.cases])
        for row in rows:
            self.assertEqual((row["method"], row["changed"]), ("counterdraft", 1))
            self.assertEqual(row["evidence"], [{"paragraph": 2, "cue": "只推开"}])
            self.assertNotIn("notes", row)
        self.assertEqual(rows, self.process())
        self.notes[-1]["note"] = "更改一条未采用的旁批。"
        with self.assertRaises(ValueError):
            self.process()
        self.assertEqual(self.requests[-1][0], "reading")

    def test_unsafe_notes_and_unchanged_draft(self):
        self.notes = [dict(self.notes[0], **change) for change in (
            {"note": "English gloss"}, {"note": "错" * 81}, {"note": "开\n门"},
            {"cue": "。"}, {"cue": "只推开", "paragraph": 2}, {"cue": "推 开"},
        )]
        self.corrections = []
        rows = self.process()
        for card in self.requests[-1][1]:
            self.assertEqual(card["notes"], [])
        for record in load(self.args.out / "notes.jsonl"):
            self.assertEqual(len(record["rejected"]), 6)
        self.assertTrue(all(row["status"] == "unchanged" for row in rows))

    def test_hold_term_losses_quote_changes_and_adjacent_evidence(self):
        for i, correction in enumerate((
            dict(number=1, cue="只推开", replacement="He pushed open the gate."),
            dict(number=2, cue="谁", replacement="Who?"),
            dict(number=1, cue="下雪", replacement="He pushed the Blue Gate open."),
        )):
            self.args.out = self.args.out.with_name(f"held-{i}")
            self.corrections = [correction]
            with self.subTest(i):
                for row in self.process():
                    self.assertEqual((row["changed"], len(row["withheld"])), (0, 1))

    def test_reject_other_methods_and_edited_original_before_calls(self):
        for upstream in ("direct", "fourth"):
            self.args.upstream = upstream
            with self.assertRaises(ValueError):
                self.process()
        self.args.upstream = "original"
        self.args.draft = self.args.draft.with_name("forged")
        save(self.args.draft, [render(c, {"english": ["A different Blue Gate.", "“Who?”"]}, "original")
                               for c in self.cases])
        with self.assertRaisesRegex(ValueError, "unchanged original"):
            self.process()
        self.assertEqual(self.requests, [])

    def test_incomplete_coverage_and_bad_addresses_stop(self):
        for stage in ("reading", "draft", None):
            self.args.out = self.args.out.with_name(f"failure-{stage}")
            self.missing = stage
            self.corrections = [dict(self.corrections[0], number=0)]
            with self.subTest(stage), self.assertRaises(ValueError):
                self.process()
            self.assertFalse((self.args.out / "proposals.jsonl").exists())
            if stage == "reading":
                self.assertFalse((self.args.out / "draft").exists())
