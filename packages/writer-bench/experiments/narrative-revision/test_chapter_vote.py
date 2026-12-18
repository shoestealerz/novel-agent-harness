"""Tests of source coverage, independent presentation and decisions without any model access."""
import json
from unittest.mock import patch

import chapter_vote as vote
import edit
import evaluate
from protocol import load, save
from test_evidence import Study
from test_workshop import example


class ChapterVoteTests(Study):
    def setUp(self):
        super().setUp()
        self.args.rubric = "fidelity"
        self.args.offline = False
        self.args.focus = None
        cases, chapters, left, right = [], [], [], []
        for i in range(1, 5):
            case, chapter, _ = example(i)
            chapter["chinese"] = [*chapter["chinese"], "后来才知道。"]
            chapter["english"] = [*chapter["english"], "Later they learned."]
            a = edit.render(case, dict(english=[f"old {i}"]), "fourth")
            b = edit.render(case, dict(english=[f"new {i}"] if i != 2 else a["english"]), "trial")
            cases.append(case)
            chapters.append(chapter)
            left.append(a)
            right.append(b)
        self.items = cases, chapters, left, right
        for name, rows in zip(("cases", "chapters", "left", "right"), self.items, strict=True):
            path = self.root / name
            save(path, rows)
            setattr(self.args, name, path)

    def test_binding_and_two_orders(self):
        cases, chapters, left, right = self.items
        source = vote.chapters_for(cases, chapters)
        (forward, key), (reverse, opposite) = vote.sessions(cases, left, right, source, "seed")
        self.assertEqual(len(forward), 3)
        self.assertIsNone(key[cases[1]["id"]]["card_id"])
        for card in forward:
            self.assertEqual(set(card), {"id", "a", "b", "zh_before", "zh_focus", "zh_after"})
            self.assertEqual(card["zh_after"], ["雨落。", "后来才知道。"])
            self.assertNotIn("hidden-", json.dumps(card))
            other = next(c for c in reverse if c["b"] == card["a"])
            self.assertEqual(other["a"], card["b"])
            self.assertNotEqual(other["id"], card["id"])
        self.assertEqual(key.keys(), opposite.keys())
        source[cases[0]["id"]]["zh_after"] = ["又来了。"]
        _, changed = next(vote.sessions(cases, left, right, source, "seed"))
        self.assertNotEqual(key[cases[0]["id"]]["digest"], changed[cases[0]["id"]]["digest"])

    def test_replay_matches_focus_with_no_execution(self):
        cases, _, left, right = self.items
        root = self.args.out
        self.args.out = self.root / "focus"
        evaluate.review(self.args, cases, left, right)
        self.args.focus, self.args.out = self.args.out, root
        with patch("inference._exec", wraps=self.transcript) as execute:
            result = vote.run(self.args)
            self.assertEqual(execute.call_count, 6)
        self.assertEqual(result["counts"]["identical"], 1)
        self.assertEqual(result["transitions"]["flips"], 0)
        self.assertEqual(result["transitions"]["matrix"]["left"]["left"], 1)
        self.args.offline = True
        with patch("inference._exec", side_effect=AssertionError("unexpected inference")):
            self.assertEqual(vote.run(self.args), result)
            (root / "calls" / "0001" / "receipt.json").unlink()
            with self.assertRaises((ValueError, FileNotFoundError)):
                vote.run(self.args)

    def test_invalid_batch_and_no_change(self):
        self.invalid = True
        result = vote.run(self.args)
        self.assertEqual(result["counts"]["abstain"], 3)
        self.assertEqual(len(load(self.args.out / "invalid-batches.json")[0]["jobs"]), 6)
        self.args.out = self.root / "same"
        self.args.right = self.root / "identical"
        save(self.args.right, [dict(r, method="same") for r in self.items[2]])
        with patch("inference._exec", side_effect=AssertionError("unexpected inference")):
            self.assertEqual(vote.run(self.args)["counts"]["identical"], 4)
            self.args.offline = True
            self.assertEqual(vote.run(self.args)["counts"]["identical"], 4)

    def test_inconsistent_evidence(self):
        cases, chapters, _, _ = self.items
        with self.assertRaises(ValueError):
            vote.chapters_for(cases, chapters + chapters)
        chapters[0]["chinese"] = ["错。"] * 3
        with self.assertRaises(ValueError):
            vote.chapters_for(cases, chapters)

    def test_transition_axes(self):
        before = dict(a="left", b="right", c="tie", d="identical", e="disagreement")
        after = dict(a="right", b="abstain", c="left", d="identical", e="tie")
        result = vote.transitions(before, after)
        self.assertEqual([result[k] for k in ("flips", "newly_decided", "newly_inconclusive")], [1, 1, 1])
        for invalid in (dict(after, d="left"), dict(after, f="tie"), dict(after, b="unknown")):
            with self.assertRaises(ValueError):
                vote.transitions(before, invalid)
