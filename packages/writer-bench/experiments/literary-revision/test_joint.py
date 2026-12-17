"""Independent synthetic presentation orders and malformed comparison folders."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from blind import packet, score
from joint import report
from protocol import compact, save


def comparison(root, rubric, outcomes, *, offset=0, chapter=1):
    selections = {
        "split": ("right", "tie"), "opposed": ("right", "left"), "one": ("tie", "abstain"),
        "both": ("abstain", "abstain"),
    }
    cases = {f"private-case-{n}": v for n, v in enumerate(outcomes, offset)}
    pairs = [dict(id=k, chapter=chapter, left=["A"], right=["A" if v == "identical" else "B"],
                  chinese=["乙"] if rubric == "fidelity" else []) for k, v in cases.items()]
    if rubric == "fidelity":
        pairs.reverse()
    keys, ballots = [], []
    for reverse in (False, True):
        _, key = packet(pairs, "private-seed-" + rubric, reverse)
        keys.append(key)
        votes = []
        for case, info in key.items():
            if info["card_id"] is None:
                continue
            value = cases[case]
            side = selections.get(value, (value, value))[reverse]
            if side in ("left", "right"):
                side = "A" if info["a"] == side else "B"
            votes.append(dict(id=info["card_id"], choice=side, reason="private reason"))
        ballots.append(votes)
    summary = score(keys[0], ballots[0], keys[1], ballots[1])
    summary.update(rubric=rubric, left="private-first", right="private-second",
                   left_status={"unchanged": len(pairs)}, right_status={"edited": len(pairs)},
                   positions=Counter(v["choice"] for batch in ballots for v in batch))
    save(root / "private-keys.jsonl", keys)
    save(root / "ballots.jsonl", ballots)
    save(root / "decisions.json", [summary.pop("outcomes")])
    save(root / "summary.json", [summary])


class JointTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.prose = self.root / "private-p"
        self.source = self.root / "private-f"

    def test_entire_table_and_nondecisions(self):
        comparison(self.prose, "prose", ["right"] * 3 + ["left"] * 3 + ["one", "opposed", "split", "identical"])
        comparison(self.source, "fidelity", ["right", "left", "both", "right", "left", "tie",
                                             "right", "left", "split", "identical"])
        result = report(self.prose, self.source, 10)
        self.assertEqual(result["table"], {
            "win": {"win": 1, "loss": 1, "other": 1},
            "loss": {"win": 1, "loss": 1, "other": 1},
            "other": {"win": 1, "loss": 1, "other": 2},
        })
        self.assertEqual(result["both_wins"], 1)
        self.assertEqual(result["prose_wins_fidelity_losses"], 1)
        self.assertEqual(result["prose"]["failures"], dict(opposed=1, split_tie=1, one_abstain=1, both_abstain=0))
        self.assertEqual(result["fidelity"]["failures"]["both_abstain"], 1)
        self.assertEqual(result["n"], 10)
        self.assertNotIn("private", compact(result))
        with self.assertRaises(ValueError):
            report(self.prose, self.source, 9)

    def test_direction_rubric_and_counts(self):
        comparison(self.prose, "prose", ["right"])
        comparison(self.source, "fidelity", ["left"])
        path = self.source / "summary.json"
        base = json.loads(path.read_bytes())
        for patch in [
            {"left": base["right"], "right": base["left"]}, {"right": "different"}, {"rubric": "prose"},
            {"n": True}, {"n": 2}, {"counts": {**base["counts"], "left": True}},
            {"counts": {**base["counts"], "left": 0, "right": 1}}, {"net": 1}, {"positions": {}},
            {"failures": {**base["failures"], "one_abstain": -1}}, {"right_status": {"edited": 2}},
        ]:
            path.write_text(compact(base | patch))
            with self.subTest(patch), self.assertRaises(ValueError):
                report(self.prose, self.source)

    def test_same_counts_different_cases_chapters_or_identicals(self):
        comparison(self.prose, "prose", ["identical", "right"])
        for i, changes in enumerate([{"offset": 1}, {"chapter": 2}, {}]):
            path = self.root / str(i)
            outcomes = ["identical", "left"] if changes else ["left", "identical"]
            comparison(path, "fidelity", outcomes, **changes)
            with self.subTest(changes), self.assertRaises(ValueError):
                report(self.prose, path)

    def test_reversed_presentation_and_decision_integrity(self):
        comparison(self.prose, "prose", ["right", "left"])
        comparison(self.source, "fidelity", ["right", "left"])
        for name in ("ballots.jsonl", "private-keys.jsonl", "decisions.json"):
            path = self.source / name
            raw = path.read_bytes()
            path.write_bytes(raw.splitlines()[0] if name.endswith("jsonl") else b'{"x":"left","x":"right"}')
            with self.subTest(name), self.assertRaises(ValueError):
                report(self.prose, self.source)
            path.write_bytes(raw)

    def test_cli_safe_on_success_and_failure(self):
        for root, rubric in [(self.prose, "prose"), (self.source, "fidelity")]:
            comparison(root, rubric, ["identical"])
        cmd = [sys.executable, "-B", Path(__file__).with_name("joint.py"), "--prose", self.prose,
               "--fidelity", self.source]
        ok = subprocess.run(cmd, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(ok.stdout)["table"]["other"]["other"], 1)
        bad = subprocess.run(cmd + ["--denominator", "private-arg"], capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        for secret in ("private", str(self.root)):
            self.assertNotIn(secret, ok.stdout + ok.stderr + bad.stdout + bad.stderr)

    def test_join_ignores_case_order_and_seeds(self):
        comparison(self.prose, "prose", ["right", "right", "left", "left"])
        comparison(self.source, "fidelity", ["left", "left", "right", "right"])
        result = report(self.prose, self.source)
        self.assertEqual(result["both_wins"], 0)
        self.assertEqual(result["prose_wins_fidelity_losses"], 2)
        self.assertEqual(result["table"]["loss"]["win"], 2)
