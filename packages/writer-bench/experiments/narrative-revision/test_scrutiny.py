"""Exercise both scrutiny stages and immutable replay on invented passages."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import scrutiny
import workshop
from edit import render
from inference import _check
from protocol import DATA_RULE, digest, load, save
from test_workshop import example

RISK = dict(number=1, category="agency", zh="他", en="She", contrast="private-reader-inference")
FIX = dict(number=1, cue="他", replacement="He opened the Blue Gate.")
YES = dict(risk=1, verdict="confirmed")
USAGE = dict(input_tokens=3, output_tokens=2, cached_input_tokens=0, reasoning_output_tokens=1)


def scene(n):
    case, chapter, _ = example(n)
    case["chinese"].insert(2, "灯灭了。")
    case.update(english=["She almost opened the Blue Gate.", "The lamp went out."], zh_focus=[2, 3])
    case["alignment"].update(first_cue="他", last=3, last_cue="灯灭")
    chapter["english"] = case["before"] + case["english"] + case["after"]
    working = ["She had opened the Blue Gate.", "The lamp went out."]
    draft = render(case, dict(english=working), "fourth")
    draft.update(protected=[dict(number=1, expressions=["opened"])], withheld=["private-suggestion"])
    return case, chapter, draft


class ScrutinyTests(unittest.TestCase):
    def setUp(self):
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.args = workshop.parser("test").parse_args([
            "--out", str(self.root / "out"), "--draft", str(self.root / "draft"),
            "--cases", str(self.root / "cases"), "--chapters", str(self.root / "chapters"),
            "--upstream", "fourth", "--workers", "1", "--model", "synthetic",
        ])
        self.calls = []

    def prepare(self, count=1):
        self.cases, chapters, self.drafts = map(list, zip(*(scene(i + 1) for i in range(count))))
        save(self.args.chapters, chapters)
        save(self.args.draft, reversed(self.drafts))
        _, self.cards = workshop.prepare(self.cases, self.args)

    def run_stage(self, risks, decisions=(YES,), corrections=(FIX,), omit=None):
        self.args.out = self.root / f"run{len(self.calls)}"
        by_id = {c["id"]: row for c, row in zip(self.cards, risks, strict=True)}

        def call(prompt, schema, out, **kwargs):
            stage = out.parent.parent.name
            cards = json.loads(prompt.rsplit("\n", 1)[1])
            self.calls.append((stage, prompt, cards))
            if stage == "challenge":
                field = "challenges"
                rows = [dict(id=c["id"], risks=by_id[c["id"]]) for c in cards]
            else:
                field = "edits"
                rows = [dict(id=c["id"], decisions=list(decisions), corrections=list(corrections)) for c in cards]
            answer = {field: [] if stage == omit else rows[::-1]}
            _check(schema)
            _check(schema, answer)
            return dict(answer=answer, seconds=1, cached=False, usage=USAGE)

        return scrutiny.process(self.cases, self.args, call)

    def test_exact_local_evidence_only_and_no_cross_case_changes(self):
        self.prepare(3)
        rows = self.run_stage([
            [RISK, dict(RISK, category="speaker"), dict(RISK, zh="雨落"), dict(RISK, en="almost")],
            [dict(RISK, number=0), dict(RISK, zh="。"), dict(RISK, en="he"), dict(RISK, en="lamp")],
            [dict(RISK, contrast=" "), RISK],
        ])
        self.assertEqual([stage for stage, _, cards in self.calls], ["challenge", "challenge", "resolve"])
        for _, prompt, _ in self.calls:
            self.assertIn(DATA_RULE, prompt)
            self.assertNotIn("hidden-", prompt)
            self.assertNotIn("private-", prompt)
        questions = self.calls[-1][2]
        expected = dict(risk=1, number=1, category="agency", zh="他", en="She")
        cards = [dict(self.cards[i], risks=[expected]) for i in (0, 2)]
        self.assertEqual(questions, json.loads(json.dumps(cards)))
        self.assertEqual([r["id"] for r in rows], [c["id"] for c in self.cases])
        self.assertEqual([r["english"][0] for r in rows], [FIX["replacement"], self.drafts[1]["english"][0],
                                                          FIX["replacement"]])
        self.assertEqual(rows[0]["evidence"], [dict(paragraph=2, cue="他")])
        self.assertEqual(rows[1]["evidence"], [])
        self.assertEqual(rows[1]["changed"], 1)
        self.assertEqual(rows[0]["protected"], self.cards[0]["preserve"])
        path = self.args.out / "challenge/risks.jsonl"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        records = load(path)
        self.assertEqual(records[0]["draft"], digest(self.drafts[0]))
        self.assertEqual(records[0]["accepted"], [dict(RISK, risk=1)])
        self.assertEqual([[r["reason"] for r in v["discarded"]] for v in records],
                         [["duplicate", "source", "working"], ["paragraph", "source", "working", "working"],
                          ["empty_contrast"]])
        self.assertNotIn("private-", self.log.getvalue())

    def test_skip_empty_and_unverified(self):
        self.prepare(2)
        rows = self.run_stage([[], [dict(RISK, zh="门。灯"), dict(RISK, en=".")]])
        self.assertEqual(len(self.calls), 1)
        self.assertFalse((self.args.out / "resolve").exists())
        for draft, row in zip(self.drafts, rows, strict=True):
            self.assertEqual(row["english"], draft["english"])
            self.assertEqual(row["method"], "scrutiny")
            self.assertEqual(row["withheld"], [])

    def test_separate_concerns_in_one_paragraph(self):
        self.prepare()
        other = dict(RISK, category="state", en="had opened", zh="推开")
        decisions = [dict(risk=2, verdict="uncertain"), YES]
        row, = self.run_stage([[RISK, other]], decisions)
        self.assertEqual(row["evidence"], [dict(paragraph=2, cue="他")])
        row, = self.run_stage([[RISK, other]], decisions, [dict(FIX, cue="推开")])
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(row["withheld"][0]["reason"], "no_confirmed_cue")

    def test_confirmed_pair_required_and_locks_retained(self):
        self.prepare()
        extra = dict(number=2, cue="灯灭", replacement="The lamp flickered.")
        for verdict, change in [
            ("dismissed", FIX), ("uncertain", FIX), ("confirmed", extra), ("confirmed", dict(FIX, cue="青门")),
            ("confirmed", dict(FIX, cue="雨落")),
        ]:
            with self.subTest(verdict=verdict, change=change):
                row, = self.run_stage([[RISK]], [dict(YES, verdict=verdict)], [change])
                self.assertEqual(row["english"], self.drafts[0]["english"])
                held, = row["withheld"]
                self.assertEqual(held["reason"], "no_confirmed_cue")
                self.assertEqual(held["cue"], change["cue"])
                self.assertEqual(held["unsupported"], change["cue"] == "雨落")
        for text, key in [("He pushed the Blue Gate.", "missing"), ('"He opened the Blue Gate."', "quotation_change")]:
            row, = self.run_stage([[RISK]], corrections=[dict(FIX, replacement=text)])
            self.assertTrue(row["withheld"][0][key])
            self.assertEqual(row["english"], self.drafts[0]["english"])
        row, = self.run_stage([[RISK]], corrections=[extra, FIX])
        self.assertEqual(row["english"], [FIX["replacement"], self.drafts[0]["english"][1]])
        self.assertEqual(row["withheld"][0]["paragraph"], 3)

    def test_malformed_responses_cannot_publish(self):
        self.prepare()
        for stage in ("challenge", "resolve"):
            with self.assertRaises(ValueError):
                self.run_stage([[RISK]], omit=stage)
        for decisions in [[], [YES, YES], [dict(YES, risk=2)]]:
            with self.assertRaises(ValueError):
                self.run_stage([[RISK]], decisions)
        for corrections in [[FIX, FIX], [dict(FIX, number=9)], [dict(FIX, number=2, replacement="")]]:
            with self.assertRaises(ValueError):
                self.run_stage([[RISK]], corrections=corrections)
        with self.assertRaises(RuntimeError):
            self.run_stage([[RISK] * 5])
        self.assertFalse((self.args.out / "proposals.jsonl").exists())

    def test_independent_receipts_and_offline_replay(self):
        self.prepare()
        cli = self.root / "synthetic"
        cli.write_text(f"""#!{sys.executable}
import json, sys
c, = json.loads(sys.stdin.read().rsplit("\\n", 1)[1])
if "risks" in c:
    answer = dict(edits=[dict(id=c["id"], decisions=[{YES!r}], corrections=[{FIX!r}])])
else:
    answer = dict(challenges=[dict(id=c["id"], risks=[{RISK!r}])])
print(json.dumps(dict(type="thread.started")))
print(json.dumps(dict(type="turn.started")))
print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(answer)))))
print(json.dumps(dict(type="turn.completed", usage={USAGE!r})))
""")
        cli.chmod(0o700)
        with patch.dict(os.environ, LITERARY_CODEX_BIN=str(cli)):
            rows = scrutiny.process(self.cases, self.args)
            cli.unlink()
            self.assertEqual(rows, scrutiny.process(self.cases, self.args))
            for stage in ("challenge", "resolve"):
                receipt = self.args.out / stage / "calls/0000/receipt.json"
                self.assertEqual(load(receipt)[0]["status"], "complete")
                self.assertEqual(load(self.args.out / stage / "usage.json")[0]["calls"], 1)
            (self.args.out / "resolve/calls/0000/receipt.json").unlink()
            with self.assertRaises(RuntimeError):
                scrutiny.process(self.cases, self.args)
