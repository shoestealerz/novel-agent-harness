"""Exercise both input conditions with isolated synthetic prose and fixed draws."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import audition
import sift
import workshop
from edit import publish, render
from protocol import compact, digest, load, save
from test_workshop import example


class SiftTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch("audition.secrets.token_hex", return_value="a8" * 32))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.args = SimpleNamespace(
            out=self.root / "sift", chapters=self.root / "chapters", draft=self.root / "working",
            alternative=self.root / "reprise", upstream="fourth", budget=3000, batch=2,
            model="gpt-6.3-astra", effort="high", workers=1, retry_failed=0,
        )
        self.cases, chapters, _ = map(list, zip(example(1), example(2), example(3)))
        self.drafts = [render(c, c, "fourth") for c in self.cases]
        self.others = []
        for i, (case, chapter) in enumerate(zip(self.cases, chapters, strict=True)):
            chapter["chinese"] = [*chapter["chinese"], "远" * 3001]
            text = case["english"] if i == 1 else [f"He pushed open the Blue Gate {i}."]
            self.others.append(dict(render(case, dict(english=text), "reprise"), note="hidden-note"))
        save(self.args.chapters, chapters)
        save(self.args.draft, reversed(self.drafts))
        save(self.args.alternative, reversed(self.others))
        save(self.root / "cadence", [dict(row, method="cadence") for row in self.others])
        self.calls = []

    def answer(self, stage, prompt, schema):
        cards = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append((stage, prompt, schema))
        replies = []
        for card in cards:
            choices = []
            if stage == "check":
                for item in card["substitutions"]:
                    cue = "青门" if item["text"].endswith("0.") else "雨落"
                    choices.append(dict(id=item["id"], number=item["number"], accept=True, cue=cue))
            else:
                for item in card["passage"]:
                    side = "a" if "pushed" in item["a"] else "b"
                    choices.append(dict(id=item["id"], number=item["number"], take=side))
            replies.append(dict(id=card["id"], selections=choices))
        return dict(passages=replies[::-1])

    def reply(self, prompt, schema, out, **kwargs):
        answer = self.answer(out.parent.parent.name, prompt, schema)
        return dict(answer=answer, seconds=1, cached=False,
                    usage=dict(input_tokens=2, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=0))

    def test_same_readers_distinct_binding_and_proposal_digests(self):
        rows = sift.process(self.cases, self.args, self.reply)
        publish(self.args, rows)
        self.assertEqual([stage for stage, _, _ in self.calls], ["forward", "reverse", "check"])
        for _, prompt, _ in self.calls:
            for hidden in ("hidden-", "远", "reprise", "cadence", "fourth", "sift", "audition"):
                self.assertNotIn(hidden, prompt)
        self.assertEqual(rows[0]["english"], self.others[0]["english"])
        self.assertEqual(rows[1]["english"], self.drafts[1]["english"])
        self.assertEqual(rows[2]["english"], self.drafts[2]["english"])
        self.assertTrue(rows[2]["withheld"][0]["unsupported"])
        decisions = load(self.args.out / "decisions.jsonl")
        self.assertEqual([len(d["choices"]) for d in decisions], [1, 0, 1])
        for i, row in enumerate(rows):
            self.assertEqual(row["method"], "sift")
            self.assertEqual(decisions[i]["alternative"], digest(self.others[i]))
            self.assertEqual(decisions[i]["proposal"], digest(row))
        _, cards = workshop.prepare(self.cases, self.args)
        draw, = load(self.args.out / "draw.json")
        self.assertEqual(draw["input"], digest(["sift-1", self.drafts, self.others, cards,
                                               self.args.model, self.args.effort, self.args.batch]))
        requests, self.calls = self.calls, []
        self.args.alternative = self.root / "cadence"
        self.args.out = self.root / "audition"
        baseline = audition.process(self.cases, self.args, self.reply)
        self.assertEqual(self.calls, requests)
        self.assertEqual(baseline, [dict(row, method="audition") for row in rows])
        self.assertNotEqual(draw["input"], load(self.args.out / "draw.json")[0]["input"])

    def test_reject_cross_condition_inputs_and_replay(self):
        self.args.alternative = self.root / "cadence"
        with self.assertRaises(ValueError):
            sift.process(self.cases, self.args, self.reply)
        self.assertFalse(self.calls)
        audition.process(self.cases, self.args, self.reply)
        self.calls.clear()
        self.args.alternative = self.root / "reprise"
        with self.assertRaises(ValueError):
            sift.process(self.cases, self.args, self.reply)
        self.assertFalse(self.calls)

    def test_single_command_and_exact_replay(self):
        def transcript(args, prompt, schema, timeout):
            stage = ("forward", "reverse", "check")[len(self.calls)]
            answer = self.answer(stage, prompt, json.loads(schema))
            events = [{"type": "thread.started"}, {"type": "turn.started"},
                      {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
                      {"type": "turn.completed", "usage": dict(input_tokens=4, output_tokens=2,
                                                              cached_input_tokens=0, reasoning_output_tokens=1)}]
            return "\n".join(map(compact, events)).encode(), 0

        save(self.root / "cases", self.cases)
        command = ["sift.py", "--cases", str(self.root / "cases"), "--chapters", str(self.args.chapters),
                   "--draft", str(self.args.draft), "--upstream", "fourth", "--alternative",
                   str(self.args.alternative), "--out", str(self.args.out)]
        with patch("sys.argv", command), patch("inference._exec", transcript):
            audition._main(sift.__doc__, sift.process)
        self.assertEqual(len(self.calls), 3)
        rows = load(self.args.out / "proposals.jsonl")
        with patch("inference._exec", side_effect=AssertionError("Unexpected execution")) as execute:
            self.assertEqual(sift.process(self.cases, self.args), rows)
            (self.args.out / "check/calls/0000/receipt.json").unlink()
            with self.assertRaises(RuntimeError):
                sift.process(self.cases, self.args)
            execute.assert_not_called()
