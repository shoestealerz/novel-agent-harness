"""Synthetic checks for anonymous selection, source vetoes and exact replay."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import audition
from edit import publish, render
from inference import _check
from protocol import DATA_RULE, compact, digest, load, save
from test_workshop import example


USAGE = dict(input_tokens=4, cached_input_tokens=0, output_tokens=2, reasoning_output_tokens=1)


class AuditionTests(unittest.TestCase):
    def setUp(self):
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.args = SimpleNamespace(out=self.root / "out", chapters=self.root / "chapters",
                                    draft=self.root / "draft", alternative=self.root / "alternative",
                                    upstream="fourth", budget=500, batch=2, workers=1,
                                    retry_failed=0, model="offline", effort="high")
        self.requests = []
        self.choose = lambda stage, item: "a" if item["a"].startswith("new") else "b"
        self.check = lambda n: (True, "青门")
        self.mutate = lambda stage, replies: None

    def prepare(self, changed=(3,), variants=None):
        self.cases, chapters, self.drafts, self.others = [], [], [], []
        for chapter, count in enumerate(changed, 1):
            case, source, _ = example(chapter)
            numbers = range(1, count + 2)
            case["english"] = [f"early {chapter}.{i}" for i in numbers]
            source["english"] = case["before"] + case["english"] + case["after"]
            working = [f"work {chapter}.{i} opened the Blue Gate." for i in numbers]
            other = [line.replace("work", "new") if i != 2 and count else line
                     for i, line in enumerate(working, 1)]
            for number, text in (variants or {}).items():
                other[number - 1] = text
            draft = render(case, {"english": working}, "fourth")
            draft.update(protected=[dict(number=1, expressions=["opened"])], reason="hidden-reason")
            alternative = render(case, {"english": other}, "cadence")
            alternative.update(verdict="hidden-verdict", withheld=["hidden-proposal"], evidence=["hidden-note"])
            self.cases.append(case)
            chapters.append(source)
            self.drafts.append(draft)
            self.others.append(alternative)
        save(self.args.chapters, chapters)
        save(self.args.draft, reversed(self.drafts))
        save(self.args.alternative, reversed(self.others))

    def answer(self, stage, prompt):
        questions = json.loads(prompt.rsplit("\n", 1)[1])
        self.requests.append((stage, prompt, questions))
        replies = []
        for card in questions:
            items = []
            if stage == "check":
                for p in card["substitutions"]:
                    accept, cue = self.check(p["number"])
                    items.append(dict(id=p["id"], number=p["number"], cue=cue, accept=accept))
            else:
                for p in card["passage"]:
                    if "a" in p:
                        items.append(dict(id=p["id"], number=p["number"], take=self.choose(stage, p)))
            replies.append(dict(id=card["id"], selections=items[::-1]))
        self.mutate(stage, replies)
        return {"passages": replies[::-1]}

    def run_mock(self):
        def runner(prompt, schema, out, **kwargs):
            answer = self.answer(out.parent.parent.name, prompt)
            _check(schema)
            return dict(answer=answer, cached=False, usage=USAGE, seconds=1)

        return audition.process(self.cases, self.args, runner)

    def test_original_transcript_and_private_files_match_before_factoring(self):
        # Frozen against 997ac5819 with three active passages, one skip and a source veto.
        self.prepare((3, 4, 1, 0))
        self.check = lambda n: (False, "") if n == 3 else (True, "青门")

        def transcript(args, prompt, schema, timeout):
            stage = ("forward", "reverse", "check")[len(self.requests) // 2]
            answer = self.answer(stage, prompt)
            events = [{"type": "thread.started"}, {"type": "turn.started"},
                      {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
                      {"type": "turn.completed", "usage": USAGE}]
            return "\n".join(map(compact, events)).encode(), 0

        with patch("audition.secrets.token_hex", return_value="0123456789abcdef" * 4), \
                patch("inference.time", SimpleNamespace(monotonic=lambda: 0.0)), \
                patch("inference._exec", transcript):
            publish(self.args, audition.process(self.cases, self.args))
        root = self.args.out
        files = [(str(p.relative_to(root)), sha256(p.read_bytes()).hexdigest())
                 for p in sorted(root.rglob("*")) if p.is_file()]
        self.assertEqual(len(files), 15)
        self.assertEqual(digest(files), "beb41993279346a4d35120d44917ea5bdd26728c3a04d8068657a808e21fd8ce")
        self.assertEqual(digest(self.requests), "89d4e53e9c13344f7ad291c1bff25d87527a4fab3f3a7c726c4d3a301b5c8fa4")

    def test_balanced_anonymous_passages_and_distinct_sessions(self):
        self.prepare((3, 4, 1, 0))
        rows = self.run_mock()
        self.assertEqual([row["english"] for row in rows], [other["english"] for other in self.others])
        self.assertTrue(all(row["method"] == "audition" for row in rows))
        pairs = {"forward": {}, "reverse": {}}
        ids = set()
        for stage, prompt, questions in self.requests:
            self.assertIn(DATA_RULE, prompt)
            for hidden in ("hidden-", "early ", "fourth", "cadence", "verdict", "reason"):
                self.assertNotIn(hidden, prompt)
            for card in questions:
                self.assertEqual(card["en_before"], ["It was late."])
                self.assertEqual(card["en_after"], ["Rain fell."])
                self.assertNotIn("work 4.", compact(card))
                self.assertNotIn(card["id"], ids)
                ids.add(card["id"])
                if stage == "check":
                    self.assertEqual(set(card), {"id", "zh_before", "zh_focus", "zh_after", "english",
                                                 "en_before", "en_after", "substitutions"})
                    continue
                self.assertNotIn("青门", prompt)
                self.assertEqual(set(card), {"id", "en_before", "passage", "en_after"})
                self.assertEqual([p["number"] for p in card["passage"]], list(range(1, len(card["passage"]) + 1)))
                self.assertIn("text", card["passage"][1])
                sides = []
                for p in card["passage"]:
                    if "a" not in p:
                        continue
                    self.assertNotIn(p["id"], ids)
                    ids.add(p["id"])
                    sides.append(p["a"].startswith("new"))
                    pairs[stage][p["a"].split()[1]] = p["a"], p["b"]
                self.assertLessEqual(abs(sides.count(True) - sides.count(False)), 1)
        self.assertEqual(len(pairs["forward"]), 8)
        self.assertEqual(sum(a.startswith("new") for a, _ in pairs["forward"].values()), 4)
        self.assertEqual(pairs["reverse"], {key: (b, a) for key, (a, b) in pairs["forward"].items()})
        self.assertNotIn("hidden-", self.log.getvalue())

    def test_only_double_selections_reach_the_source_editor(self):
        self.prepare((4, 1, 0))
        choose = self.choose

        def partial(stage, p):
            if "2.1" in p["a"] or p["number"] == 3:
                return "tie"
            if p["number"] == 4:
                return "a"
            if p["number"] == 5:
                return "b" if choose(stage, p) == "a" else "a"
            return choose(stage, p)

        self.choose = partial
        rows = self.run_mock()
        editor, = [card for stage, _, cards in self.requests if stage == "check" for card in cards]
        self.assertEqual(editor["english"], [[n, text] for n, text in enumerate(self.drafts[0]["english"], 1)])
        swap, = editor["substitutions"]
        self.assertEqual(swap["number"], 1)
        self.assertEqual(swap["text"], self.others[0]["english"][0])
        self.assertEqual(compact(editor).count("new "), 1)
        self.assertEqual(rows[0]["english"], [swap["text"], *self.drafts[0]["english"][1:]])
        self.assertEqual(rows[0]["evidence"], [dict(paragraph=2, cue="青门")])
        self.assertEqual(rows[1]["english"], self.drafts[1]["english"])
        records = load(self.args.out / "decisions.jsonl")
        self.assertEqual([len(row["choices"]) for row in records], [4, 1, 0])
        self.assertEqual([item["applied"] for item in records[0]["choices"]], [True, False, False, False])
        self.assertNotIn("accept", records[0]["choices"][1])

    def test_vetoes_locks_quotes_and_focus_evidence(self):
        self.prepare((5,), {1: "new visitor passed the Blue Gate.", 3: 'new “He opened the Blue Gate.”'})
        self.check = lambda n: {4: (True, "雨落"), 5: (True, "。"), 6: (False, "")}.get(n, (True, "青门"))
        row, = self.run_mock()
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(row["withheld"][0]["missing"], ["opened"])
        self.assertTrue(row["withheld"][1]["quotation_change"])
        self.assertEqual([held["unsupported"] for held in row["withheld"][2:]], [True, True])
        self.assertFalse(load(self.args.out / "decisions.jsonl")[0]["choices"][-1]["accept"])

    def test_skip_empty_stages_and_inactive_cases(self):
        self.prepare((0, 0))
        self.assertEqual(len(self.run_mock()), 2)
        self.assertEqual(self.requests, [])
        self.assertFalse((self.args.out / "forward").exists())
        self.args.out = self.root / "all-ties"
        self.args.alternative = self.root / "other"
        save(self.args.alternative, [render(case, case, "cadence") for case in self.cases])
        self.choose = lambda stage, item: "tie"
        self.run_mock()
        self.assertEqual([stage for stage, _, _ in self.requests], ["forward", "reverse"])
        self.assertFalse((self.args.out / "check").exists())

    def test_invalid_ids_and_numbers_stop_before_publication(self):
        self.prepare()
        invalid = [
            lambda replies: replies.clear(),
            lambda replies: replies.append(replies[0]),
            lambda replies: replies[0].update(id="other"),
            lambda replies: replies[0]["selections"].pop(),
            lambda replies: replies[0]["selections"].append(replies[0]["selections"][0]),
            lambda replies: replies[0]["selections"][0].update(id="other"),
            lambda replies: replies[0]["selections"][0].update(number=True),
            lambda replies: replies[0]["selections"][0].update(number=1),
            lambda replies: replies[0]["selections"][0].update(number=777),
            lambda replies: replies[0]["selections"][0].update(replacement="invented"),
        ]
        for stage in ("forward", "reverse", "check"):
            for j, bad in enumerate(invalid):
                self.args.out = self.root / f"{stage}-{j}"
                self.mutate = lambda current, rows: bad(rows) if stage == current else None
                with self.subTest(stage=stage, j=j), self.assertRaises(ValueError):
                    self.run_mock()
                self.assertFalse((self.args.out / "decisions.jsonl").exists())

    def test_reject_wrong_or_stale_proposals(self):
        self.prepare()
        self.args.upstream = "original"
        with self.assertRaises(ValueError):
            self.run_mock()
        self.args.upstream = "fourth"
        for i, patch_ in enumerate([dict(input="other"), dict(method="fourth"), dict(english=["one"]),
                                    dict(changed=False), dict(id="foreign")]):
            self.args.alternative = self.root / f"bad-{i}"
            save(self.args.alternative, [self.others[0] | patch_])
            with self.subTest(i=i), self.assertRaises(ValueError):
                self.run_mock()
        self.assertEqual(self.requests, [])

    def test_exact_replay_never_replaces_a_missing_receipt_or_redraws_sides(self):
        self.prepare()

        def transcript(args, prompt, schema, timeout):
            stage = ("forward", "reverse", "check")[len(self.requests)]
            answer = self.answer(stage, prompt)
            events = [{"type": "thread.started"}, {"type": "turn.started"},
                      {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
                      {"type": "turn.completed", "usage": USAGE}]
            return "\n".join(map(compact, events)).encode(), 0

        with patch("inference._exec", transcript):
            rows = audition.process(self.cases, self.args)
            publish(self.args, rows)
        draw = self.args.out / "draw.json"
        self.assertEqual(draw.stat().st_mode & 0o777, 0o600)
        with patch("inference._exec", side_effect=AssertionError("Unexpected execution")) as execute:
            self.assertEqual(rows, audition.process(self.cases, self.args))
            original = self.args.alternative
            self.args.alternative = self.root / "altered"
            save(self.args.alternative, [render(case, case, "cadence") for case in self.cases])
            with self.assertRaises(ValueError):
                audition.process(self.cases, self.args)
            self.args.alternative = original
            decisions = self.args.out / "decisions.jsonl"
            saved = decisions.rename(self.args.out / "saved")
            with self.assertRaises(ValueError):
                audition.process(self.cases, self.args)
            saved.rename(decisions)
            (self.args.out / "reverse/calls/0000/receipt.json").unlink()
            with self.assertRaises(RuntimeError):
                audition.process(self.cases, self.args)
            draw.unlink()
            with self.assertRaises(ValueError):
                audition.process(self.cases, self.args)
            self.assertFalse(draw.exists())
            execute.assert_not_called()
