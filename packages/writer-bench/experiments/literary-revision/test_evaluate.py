import argparse
import json
import tempfile
import unittest
from pathlib import Path

from edit import render
from evaluate import compare, review
from test_edit import fixture


class Comparison(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.args = argparse.Namespace(out=Path(self.temp.name), batch=3, workers=1, rubric="prose",
                                       model="test", effort="high")
        self.cases = [fixture(i) for i in range(2, 9)]
        self.left = [render(c, c, "original") for c in self.cases]
        self.right = [render(c, {"english": ["Evening fell.", "Two\nlines."]}, "editor") for c in self.cases]

    def test_corrupt_input(self):
        bad = [*self.right]
        bad[1] = {**bad[1], "input": "missing"}
        with self.assertRaises(ValueError):
            compare(self.cases, self.left, bad, "prose")
        with self.assertRaises(ValueError):
            compare(self.cases, self.left, self.left, "prose")

    def test_no_source_or_label_in_fluency(self):
        observed = []
        def synthetic(prompt, schema, path, **kwargs):
            cards = json.loads(prompt.splitlines()[-1])
            for card in cards:
                self.assertEqual(set(card), {"a", "b", "id", "chinese"})
                self.assertFalse(card["chinese"])
                self.assertNotIn(card["id"], [x["id"] for x in self.cases])
            observed.extend(cards)
            return {"answer": {"votes": [{"id": c["id"], "reason": "cadence",
                                         "choice": "A" if c["a"][0].startswith("Evening") else "B"}
                                         for c in cards]}, "cached": False, "seconds": 1,
                    "usage": dict(input_tokens=12, output_tokens=3, cached_input_tokens=1, reasoning_output_tokens=1)}
        result = review(self.args, self.cases, self.left, self.right[::-1], synthetic)
        self.assertEqual(len(observed), 14)
        self.assertEqual(result["net"], 1)
        self.assertNotIn("outcomes", result)
        self.assertEqual(result["positions"], {"A": 7, "B": 7})
        self.assertEqual(compare(self.cases, self.left, self.right, "fidelity")[0]["chinese"], ["黄昏", "两行"])

    def test_no_calls_for_identical(self):
        same = [{**r, "method": "copy"} for r in self.left]
        result = review(self.args, self.cases, self.left, same)
        self.assertEqual(result["counts"]["identical"], 7)
        self.assertEqual(result["net"], 0)
        self.assertFalse((self.args.out / "calls").exists())

    def synthetic(self, prompt, schema, path, **kwargs):
        cards = json.loads(prompt.splitlines()[-1])
        votes = [{"id": c["id"], "choice": "tie", "reason": "Same cadence."} for c in cards]
        if path.name == "0000":
            votes[-1]["id"] = votes[0]["id"]
        elif path.name == "0005":
            votes[0]["reason"] = " \t "
        return {
            "answer": {"votes": votes}, "cached": False, "seconds": 2,
            "usage": dict(input_tokens=12, output_tokens=3, cached_input_tokens=1, reasoning_output_tokens=1),
        }

    def test_opt_in_replays_exact_jobs_and_discards_whole_batch(self):
        calls = {}

        def cached(prompt, schema, path, **kwargs):
            request = (prompt, schema, kwargs)
            if path in calls:
                self.assertEqual(calls[path][0], request)
                return {**calls[path][1], "cached": True}
            answer = self.synthetic(prompt, schema, path, **kwargs)
            calls[path] = (request, answer)
            return answer

        with self.assertRaisesRegex(ValueError, "Duplicate ID"):
            review(self.args, self.cases, self.left, self.right, cached)
        root = self.args.out.resolve()
        self.assertFalse((root / "invalid-batches.json").exists())
        self.assertFalse((root / "ballots.jsonl").exists())
        prior = {f: (root / f).read_bytes() for f in ("plan.json", "seed.json", "private-keys.jsonl", "usage.json")}
        self.args.abstain_invalid_batch = True
        result = review(self.args, self.cases, self.left, self.right, cached)
        self.assertEqual(len(calls), 6)
        for f, data in prior.items():
            self.assertEqual((root / f).read_bytes(), data)
        self.assertEqual(result["positions"], {"tie": 10, "abstain": 4})
        self.assertEqual(result["n"], 7)
        self.assertEqual(result["counts"]["abstain"] + result["counts"]["tie"], 7)
        ballots = [json.loads(line) for line in (root / "ballots.jsonl").read_text().splitlines()]
        expected = json.loads(calls[root / "calls/0000"][0][0].splitlines()[-1])
        self.assertEqual([v["id"] for v in ballots[0][:3]], [card["id"] for card in expected])
        self.assertTrue(all(v["invalid_batch"] == "card_coverage" for v in ballots[0][:3]))
        self.assertEqual(ballots[1][-1]["invalid_batch"], "blank_rationale")
        self.assertNotIn("invalid_batch", ballots[1][0])
        path = root / "invalid-batches.json"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(path.read_text()), {
            "batches": 2, "ballots": 4, "details": [
                {"job": 0, "reverse": False, "flag": "card_coverage", "ballots": 3},
                {"job": 5, "reverse": True, "flag": "blank_rationale", "ballots": 1},
            ],
        })

    def test_missing_foreign_and_empty_reasons_default_to_error(self):
        for mode in ("missing", "foreign", "blank"):
            def respond(prompt, schema, path, **kwargs):
                result = self.synthetic(prompt, schema, path, **kwargs)
                votes = result["answer"]["votes"]
                if mode == "missing":
                    votes.clear()
                elif mode == "foreign":
                    votes[0]["id"] = "foreign"
                else:
                    for vote in votes:
                        vote["reason"] = " "
                return result

            with self.subTest(mode):
                args = argparse.Namespace(**vars(self.args))
                args.out = self.args.out / mode
                # A singleton in each presentation avoids any duplicate IDs.
                with self.assertRaises(ValueError):
                    review(args, self.cases[:1], self.left[:1], self.right[:1], respond)
                args.abstain_invalid_batch = True
                result = review(args, self.cases[:1], self.left[:1], self.right[:1], respond)
                self.assertEqual(result["failures"]["both_abstain"], 1)
                self.assertEqual(result["counts"]["abstain"], 1)
                self.assertEqual(result["net"], 0)

    def test_no_abstention_on_transport_or_schema_failure(self):
        self.args.abstain_invalid_batch = True

        def broken(*args, **kwargs):
            raise RuntimeError("Synthetic transport error")

        def malformed(*args, **kwargs):
            result = self.synthetic(*args, **kwargs)
            result["answer"]["votes"][0]["choice"] = "invalid"
            return result

        for runner in (broken, malformed):
            with self.subTest(runner), self.assertRaises(RuntimeError):
                review(self.args, self.cases, self.left, self.right, runner)
        self.assertFalse((self.args.out / "invalid-batches.json").exists())
        self.assertFalse((self.args.out / "summary.json").exists())

    def test_reviewer_abstentions_are_not_invalid_batches(self):
        self.args.abstain_invalid_batch = True

        def respond(prompt, schema, path, **kwargs):
            result = self.synthetic(prompt, schema, path, **kwargs)
            result["answer"]["votes"][0]["choice"] = "abstain"
            return result

        result = review(self.args, self.cases[:1], self.left[:1], self.right[:1], respond)
        self.assertEqual(result["failures"]["both_abstain"], 1)
        audit = self.args.out / "invalid-batches.json"
        self.assertEqual(json.loads(audit.read_text()), {"batches": 0, "ballots": 0, "details": []})
        self.assertNotIn("invalid_batch", (self.args.out / "ballots.jsonl").read_text())
