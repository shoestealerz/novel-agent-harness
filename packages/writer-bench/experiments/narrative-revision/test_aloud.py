"""Synthetic read-throughs and bilingual repairs with no external execution."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import aloud
from edit import publish, render
from inference import _check
from protocol import DATA_RULE, compact, digest, load, save
from test_workshop import example


MOVE = dict(number=1, quote="proceeded to push",
            problem="Proceeded puts a bureaucratic pause before a sudden physical effort.")
BELL = dict(number=2, quote="The bell rang. The bell rang.",
            problem="The second rang makes two separate strikes sound like a stutter.")
PUSH = dict(action="repair", cue="推开", replacement="pushed")
KEEP = dict(action="keep", cue="", replacement="")
USAGE = dict(input_tokens=4, cached_input_tokens=2, output_tokens=3, reasoning_output_tokens=1)


class AloudTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.args = aloud.parser().parse_args([
            "--cases", str(self.root / "cases"), "--chapters", str(self.root / "chapters"),
            "--draft", str(self.root / "draft"), "--upstream", "temper", "--out", str(self.root / "run"),
            "--workers", "1", "--budget", "160",
        ])
        self.calls = []
        self.concerns = [MOVE, BELL]
        self.decisions = {1: PUSH, 2: KEEP}
        self.mutate = lambda stage, replies: None

    def prepare(self, count=1, masked=False):
        self.cases, self.chapters, self.drafts = [], [], []
        for n in range(1, count + 1):
            case, chapter, _ = example(n)
            case.update(english=["hidden-early.", "An earlier bell.", "Quiet."],
                        chinese=["夜深。", "他推开青门。", "钟又响了。", "静。", "雨落。"], zh_focus=[2, 4])
            case["alignment"].update(last=4, last_cue="静")
            chapter.update(english=["At dusk. 密", *case["english"], "Rain. 字"],
                           chinese=[*case["chinese"], "晚" * 200 + "。"])
            lines = ["At last he proceeded to push the Blue Gate open.", "The bell rang. The bell rang.", "A pause. 密"]
            draft = render(case, dict(english=["密"] * 3 if masked else lines), "temper")
            draft.update(score="hidden-score", withheld=["hidden-suggestion"], evidence=["hidden-annotation"])
            if not masked:
                draft["protected"] = [dict(number=1, expressions=["At last"])]
            self.cases.append(case)
            self.chapters.append(chapter)
            self.drafts.append(draft)
        save(self.args.chapters, self.chapters)
        save(self.args.draft, reversed(self.drafts))

    def answer(self, prompt):
        card, = json.loads(prompt.rsplit("\n", 1)[1])
        stage = "repair" if "concerns" in card else "read"
        self.calls.append((stage, prompt, card))
        if stage == "read":
            replies = [dict(id=card["id"], concerns=list(self.concerns))]
        else:
            replies = [dict(id=card["id"], decisions=[
                dict(self.decisions[item["number"]], id=item["id"], number=item["number"])
                for item in reversed(card["concerns"])
            ])]
        self.mutate(stage, replies)
        return {"passages": replies}

    def trial(self):
        def runner(prompt, schema, out, **kwargs):
            _check(schema)
            self.assertEqual(kwargs["effort"], "xhigh")
            return dict(answer=self.answer(prompt), usage=USAGE, seconds=1, cached=False)

        self.args.out = self.root / f"run-{len(self.calls)}"
        return aloud.process(self.cases, self.args, runner)

    def test_english_only_then_full_chapter_and_exact_local_change(self):
        self.prepare(2)
        self.assertEqual((self.args.batch, self.args.effort), (1, "xhigh"))
        self.mutate = lambda stage, rows: rows[0].update(concerns=[]) if len(self.calls) == 2 else None
        first, second = self.trial()
        self.assertEqual([x[0] for x in self.calls], ["read", "read", "repair"])
        for stage, prompt, card in self.calls:
            self.assertIn(DATA_RULE, prompt)
            self.assertNotIn("hidden-", prompt)
            self.assertNotIn("temper", prompt)
            if stage == "read":
                self.assertEqual(set(card), {"id", "english", "en_before", "en_after"})
                self.assertFalse(aloud.HAN.search(prompt))
                self.assertEqual(card["english"][2], [3, "A pause. […]"])
            else:
                self.assertNotEqual(card["id"], self.calls[0][2]["id"])
                self.assertEqual(card["zh_before"] + card["zh_focus"] + card["zh_after"], self.chapters[0]["chinese"])
                self.assertEqual([item["number"] for item in card["concerns"]], [1, 2])
                self.assertIn("At last", card["preserve"][0]["expressions"])
                self.assertNotIn("earlier_english", card)
        self.assertEqual(first["english"], ["At last he pushed the Blue Gate open.", *self.drafts[0]["english"][1:]])
        self.assertEqual(first["evidence"], [dict(paragraph=2, cue="推开")])
        self.assertEqual(first["method"], "aloud")
        self.assertEqual(second["english"], self.drafts[1]["english"])
        decisions = load(self.args.out / "decisions.jsonl")
        self.assertEqual(decisions[0]["proposal"], digest(first))
        self.assertEqual([d["action"] for d in decisions[0]["decisions"]], ["repair", "keep"])
        self.assertEqual([d["applied"] for d in decisions[0]["decisions"]], [True, False])
        self.assertEqual(decisions[1]["decisions"], [])
        self.assertNotRegex(self.log.getvalue(), "hidden|Gate|推开")

    def test_unsupported_or_unspecific_reports_do_not_trigger_repairs(self):
        self.prepare()
        for bad, reason in [
            (dict(number=8), "paragraph"), (dict(number=3), "quote"), (dict(quote="roceeded to push"), "partial_word"),
            (dict(number=2, quote="The bell"), "quote"), (dict(quote=" proceeded to push"), "quote"),
            (dict(quote=".."), "quote"), (dict(number=3, quote="pause. […]"), "quote"),
            (dict(problem="Proceeded feels wrong."), "nonspecific"),
            (dict(problem="Proceeded sounds a little awkward here."), "nonspecific"),
            (dict(problem="This is awkward and should sound more natural."), "nonspecific"),
            (dict(problem="Proceeded to push proceeded to push."), "nonspecific"),
        ]:
            self.concerns = [MOVE | bad]
            with self.subTest(bad):
                row, = self.trial()
                self.assertEqual(row["english"], self.drafts[0]["english"])
                self.assertFalse((self.args.out / "repair").exists())
                self.assertEqual(load(self.args.out / "concerns.jsonl")[0]["discarded"][0]["reason"], reason)
        self.concerns = [MOVE, MOVE, MOVE | dict(problem="hidden-rejected")]
        self.trial()
        record, = load(self.args.out / "concerns.jsonl")
        self.assertEqual([r["reason"] for r in record["discarded"]], ["duplicate", "nonspecific"])
        self.assertNotIn("hidden-rejected", self.calls[-1][1])

    def test_empty_or_uncertain_cases_stay_intact(self):
        self.prepare()
        self.concerns = []
        row, = self.trial()
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(len(self.calls), 1)
        self.concerns = [MOVE]
        self.decisions[1] = KEEP | dict(action="uncertain")
        row, = self.trial()
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(row["evidence"], [])

    def test_no_english_spans_skips_both_sessions(self):
        self.prepare(masked=True)
        row, = self.trial()
        self.assertFalse(self.calls)
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(load(self.args.out / "decisions.jsonl")[0]["decisions"], [])

    def test_focus_and_structural_vetoes(self):
        self.prepare()
        for patch_, issue in [(dict(cue="雨落"), "unsupported"), (dict(cue="。"), "unsupported"),
                              (dict(cue=""), "unsupported"), (dict(replacement='"pushed"'), "quotation_change")]:
            self.decisions[1] = PUSH | patch_
            with self.subTest(patch_):
                row, = self.trial()
                self.assertEqual(row["english"], self.drafts[0]["english"])
                self.assertTrue(row["withheld"][0][issue])
                self.assertFalse(load(self.args.out / "decisions.jsonl")[0]["decisions"][0]["applied"])
        self.decisions[1] = PUSH
        self.concerns = [dict(MOVE, quote="proceeded to push the Blue Gate")]
        row, = self.trial()
        self.assertIn("Blue Gate", row["withheld"][0]["missing"])
        self.assertEqual(row["english"], self.drafts[0]["english"])

    def test_malformed_coverage_or_replacement_stops_publication(self):
        self.prepare()
        for phase, change in [
            ("read", lambda rows: rows.clear()),
            ("read", lambda rows: rows[0].update(id="foreign")),
            ("read", lambda rows: rows[0].update(concerns=[MOVE] * 4)),
            ("read", lambda rows: rows[0].update(concerns=[MOVE | dict(number=True)])),
            ("read", lambda rows: rows[0].update(concerns=[MOVE | dict(replacement="other")])),
            ("repair", lambda rows: rows.append(rows[0])),
            ("repair", lambda rows: rows[0]["decisions"].pop()),
            ("repair", lambda rows: rows[0]["decisions"].append(rows[0]["decisions"][0])),
            ("repair", lambda rows: rows[0]["decisions"][1].update(id="foreign")),
            ("repair", lambda rows: rows[0]["decisions"][1].update(number=3)),
            ("repair", lambda rows: rows[0]["decisions"][1].update(replacement="bad\nlayout")),
            ("repair", lambda rows: rows[0]["decisions"][1].update(replacement="")),
            ("repair", lambda rows: rows[0]["decisions"][1].update(action="keep")),
        ]:
            self.mutate = lambda stage, rows: change(rows) if phase == stage else None
            with self.subTest(phase=phase), self.assertRaises(ValueError):
                self.trial()
            self.assertFalse((self.args.out / "decisions.jsonl").exists())

    def test_require_complete_chapter_and_registered_settings(self):
        self.prepare()
        for attr, value in [("batch", 2), ("upstream", "fourth"), ("effort", "high")]:
            with patch.object(self.args, attr, value), self.assertRaises(ValueError):
                self.trial()
        self.args.chapters = self.root / "oversized"
        self.chapters[0]["chinese"].append("雪" * 40_000)
        save(self.args.chapters, self.chapters)
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.calls)

    def test_offline_replay_and_coverage_markers(self):
        self.prepare()

        def transcript(args, prompt, schema, timeout):
            events = [{"type": "thread.started"}, {"type": "turn.started"},
                      {"type": "item.completed", "item": {"type": "agent_message", "text": compact(self.answer(prompt))}},
                      {"type": "turn.completed", "usage": USAGE}]
            return "\n".join(map(compact, events)).encode(), 0

        with patch("inference._exec", transcript):
            rows = aloud.process(self.cases, self.args)
            publish(self.args, rows)
        with patch("inference._exec", side_effect=AssertionError("No new calls")) as execute:
            self.assertEqual(aloud.process(self.cases, self.args), rows)
            for name in ("inputs.jsonl", "concerns.jsonl", "decisions.jsonl"):
                path = self.args.out / name
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                saved = path.rename(self.root / name)
                with self.assertRaises(ValueError):
                    aloud.process(self.cases, self.args)
                saved.rename(path)
            altered = self.root / "altered"
            self.chapters[0]["chinese"][-1] = "后文。"
            save(altered, self.chapters)
            with patch.object(self.args, "chapters", altered), self.assertRaises(ValueError):
                aloud.process(self.cases, self.args)
            (self.args.out / "repair/calls/0000/receipt.json").unlink()
            with self.assertRaises(RuntimeError):
                aloud.process(self.cases, self.args)
            execute.assert_not_called()
