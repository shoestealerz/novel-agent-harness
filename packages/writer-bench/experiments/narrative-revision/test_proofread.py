"""Exercise exact-span substitutions and independent vetoes with synthetic CLI events."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import proofread
from edit import publish, render
from protocol import DATA_RULE, compact, digest, load, save
from test_workshop import example


MOVE = dict(number=1, before="proceeded to push", after="pushed")
WAIT = dict(number=2, before="Wait. Wait.", after="Wait here.")
RAIN = dict(number=3, before="Rain fell.", after="Down came the rain.")


class ProofreadTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch("inference._exec", self.transcript))
        self.args = proofread.parser().parse_args([
            "--cases", str(self.root / "cases"), "--chapters", str(self.root / "chapters"),
            "--draft", str(self.root / "draft"), "--upstream", "reprise",
            "--out", str(self.root / "trial"), "--workers", "1",
        ])
        self.spans = [MOVE, WAIT, RAIN]
        self.choices = {1: (True, "推开"), 2: (False, ""), 3: (True, "雨落")}
        self.calls = []
        self.mutate = lambda stage, replies: None

    def prepare(self, count=1, masked=False):
        self.cases, self.chapters, self.drafts = [], [], []
        for n in range(1, count + 1):
            case, chapter, _ = example(n)
            case.update(english=["hidden-early", "hidden-second", "hidden-third"],
                        chinese=["夜深。", "他推开青门。", "“等。等。”", "他转身。", "雨落。"], zh_focus=[2, 4])
            case["alignment"].update(last=4, last_cue="转身")
            chapter.update(english=["Dusk. 字", *case["english"], "Darkness. 密"],
                           chinese=[*case["chinese"], "远" * 3100])
            lines = ["At last he proceeded to push the Blue Gate open.", "“Wait. Wait.”", "Rain fell. 密"]
            draft = render(case, {"english": ["密"] * 3 if masked else lines}, "reprise")
            draft.update(score="hidden-score", evidence=["hidden-evidence"], withheld=["hidden-suggestion"])
            if not masked:
                draft["protected"] = [dict(number=1, expressions=["At last"])]
            self.cases.append(case)
            self.chapters.append(chapter)
            self.drafts.append(draft)
        save(self.args.draft, reversed(self.drafts))
        save(self.args.chapters, self.chapters)

    def transcript(self, args, prompt, schema, timeout):
        card, = json.loads(prompt.rsplit("\n", 1)[1])
        stage = "check" if "proposals" in card else "edit"
        self.calls.append((stage, prompt, card))
        if stage == "edit":
            replies = [dict(id=card["id"], spans=self.spans)]
        else:
            decisions = []
            for item in reversed(card["proposals"]):
                accept, cue = self.choices[item["number"]]
                decisions.append(dict(id=item["id"], number=item["number"], accept=accept, cue=cue))
            replies = [dict(id=card["id"], decisions=decisions)]
        self.mutate(stage, replies)
        events = [dict(type="thread.started"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=compact(dict(passages=replies)))),
                  dict(type="turn.completed", usage=dict(input_tokens=10, output_tokens=2,
                                                         cached_input_tokens=0, reasoning_output_tokens=1))]
        return "\n".join(map(compact, events)).encode(), 0

    def test_isolated_edit_veto_and_unsupported_evidence(self):
        self.prepare(2)
        self.assertEqual((self.args.batch, self.args.effort), (1, "xhigh"))
        self.mutate = lambda stage, replies: replies[0].update(spans=[]) if len(self.calls) == 2 else None
        first, second = proofread.process(self.cases, self.args)
        self.assertEqual([stage for stage, _, _ in self.calls], ["edit", "edit", "check"])
        for stage, prompt, card in self.calls:
            self.assertIn(DATA_RULE, prompt)
            self.assertNotIn("hidden-", prompt)
            self.assertNotIn("reprise", prompt)
            if stage == "edit":
                self.assertEqual(set(card), {"id", "english", "en_before", "en_after"})
                self.assertIsNone(proofread.HAN.search(prompt))
                self.assertEqual(card["english"][-1][1], "Rain fell. […]")
            else:
                self.assertEqual(card["zh_before"] + card["zh_focus"] + card["zh_after"],
                                 self.chapters[0]["chinese"])
                self.assertEqual(card["proposals"][0]["text"], "At last he pushed the Blue Gate open.")
                self.assertNotEqual(card["id"], self.calls[0][2]["id"])
        self.assertEqual(first["english"], ["At last he pushed the Blue Gate open.", *self.drafts[0]["english"][1:]])
        self.assertTrue(first["withheld"][0]["unsupported"])
        self.assertEqual(first["method"], "proofread")
        self.assertEqual(second["english"], self.drafts[1]["english"])
        records = load(self.args.out / "decisions.jsonl")
        self.assertEqual([item["applied"] for item in records[0]["decisions"]], [True, False, False])
        self.assertFalse(records[0]["decisions"][1]["accept"])
        self.assertEqual(records[0]["proposal"], digest(first))
        self.assertEqual(records[1]["skipped"], "no_edits")

    def test_conflict_ambiguous_locator_and_invalid_spans(self):
        self.prepare()
        self.spans = [MOVE, dict(MOVE, before="push"), dict(WAIT, before="Wait")]
        proofread.process(self.cases, self.args)
        row, = load(self.args.out / "spans.jsonl")
        self.assertEqual([s["reason"] for s in row["discarded"]], ["conflict", "conflict", "ambiguous_or_absent"])
        self.assertFalse((self.args.out / "check").exists())
        card = dict(english=list(enumerate(self.drafts[0]["english"], 1)))
        for patch_ in (dict(number=0), dict(before="wrong"), dict(before="roceeded"), dict(before="[…]"),
                       dict(after=""), dict(after="a\nb"), dict(after="a\u202eb"), dict(after="a\tb"),
                       dict(after=" inserted"), dict(after="changed字"), dict(after=MOVE["before"])):
            with self.subTest(patch_):
                proposed, rejected = proofread.screen(card, [MOVE | patch_])
                self.assertFalse(proposed)
                self.assertEqual(len(rejected), 1)

    def test_protected_expression_and_quotation_checks_after_composition(self):
        self.prepare()
        self.spans = [dict(MOVE, before="At last", after="Finally"),
                      dict(WAIT, before="“Wait. Wait.”", after="Wait here.")]
        self.choices[2] = (True, "等")
        row, = proofread.process(self.cases, self.args)
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(row["withheld"][0]["missing"], ["At last"])
        self.assertTrue(row["withheld"][1]["quotation_change"])

    def test_no_english_skips_both_requests(self):
        self.prepare(masked=True)
        row, = proofread.process(self.cases, self.args)
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertFalse(self.calls)
        self.assertEqual(load(self.args.out / "decisions.jsonl")[0]["skipped"], "no_english")

    def test_incomplete_or_misaddressed_responses_stop(self):
        self.prepare()
        for i, (stage, change) in enumerate([
            ("edit", lambda rows: rows.clear()), ("check", lambda rows: rows[0]["decisions"].pop()),
            ("check", lambda rows: rows[0]["decisions"][0].update(number=1)),
            ("check", lambda rows: rows[0]["decisions"][0].update(id="foreign")),
            ("check", lambda rows: rows[0]["decisions"][0].update(after="invented")),
        ]):
            self.args.out = self.root / f"invalid-{i}"
            self.mutate = lambda current, replies: change(replies) if current == stage else None
            with self.subTest(i), self.assertRaises((RuntimeError, ValueError)):
                proofread.process(self.cases, self.args)
            self.assertFalse((self.args.out / "decisions.jsonl").exists())

    def test_bindings_and_exact_replay(self):
        self.prepare()
        original = proofread.process(self.cases, self.args)
        publish(self.args, original)
        self.assertEqual(proofread.process(self.cases, self.args), original)
        self.args.upstream = "fourth"
        with self.assertRaises(ValueError):
            proofread.process(self.cases, self.args)
        self.args.upstream = "reprise"
        prior = self.args.chapters
        self.args.chapters = self.root / "changed"
        self.chapters[0]["chinese"][-1] = "changed"
        save(self.args.chapters, self.chapters)
        with self.assertRaises(ValueError):
            proofread.process(self.cases, self.args)
        self.args.chapters = prior
        (self.args.out / "check/calls/0000/receipt.json").unlink()
        with self.assertRaises(RuntimeError):
            proofread.process(self.cases, self.args)
        self.assertEqual(len(self.calls), 2)
