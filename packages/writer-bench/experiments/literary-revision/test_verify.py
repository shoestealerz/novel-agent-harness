"""Synthetic review folders and standalone offline verification."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from edit import render
from evaluate import review
from joint import report
from protocol import compact, digest, load, save
from verify import verify


class VerifyTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.paths = {k: self.root / ("private-" + k) for k in ("cases", "left", "right", "prose", "fidelity")}
        self.cases = [
            dict(id=f"private-id-{i}", chapter=1, english=[f"Dusk {i}."],
                 chinese=["夜里。", f"黄昏{i}。", "天明。"], zh_start=1, zh_focus=[2, 2])
            for i in range(3)
        ]
        self.left = [render(c, c, "private-first") for c in self.cases]
        self.right = [render(c, {"english": [f"Evening {i}."]} if i else c, "private-second")
                      for i, c in enumerate(self.cases)]
        save(self.paths["cases"], self.cases)
        save(self.paths["left"], reversed(self.left))
        save(self.paths["right"], self.right)
        for rubric in ("prose", "fidelity"):
            self.assess(self.paths[rubric], rubric, self.right)

    def assess(self, path, rubric, proposals):
        def runner(prompt, schema, out, **kwargs):
            cards = json.loads(prompt.splitlines()[-1])
            votes = [dict(id=c["id"], choice="A" if c["a"][0].startswith("Evening") else "B",
                          reason="private-reason") for c in cards]
            return dict(answer=dict(votes=votes), seconds=1, cached=False,
                        usage=dict(input_tokens=2, cached_input_tokens=0, output_tokens=1, reasoning_output_tokens=0))

        save(path / "seed.json", [{"seed": "private-seed-" + rubric}])
        args = argparse.Namespace(out=path, rubric=rubric, model="offline", batch=2, effort="high", workers=1)
        with contextlib.redirect_stdout(io.StringIO()):
            review(args, list(reversed(self.cases)), self.left, proposals, runner)

    def test_distinct_seeds_order_and_automatic_ties(self):
        result = verify(**self.paths)
        self.assertEqual(result, report(self.paths["prose"], self.paths["fidelity"]))
        self.assertEqual(result["n"], 3)
        self.assertEqual(result["both_wins"], 2)
        self.assertEqual(result["table"]["other"]["other"], 1)
        self.assertNotIn("private", compact(result))

    def test_same_method_and_counts_different_reading(self):
        other = [self.right[0], dict(self.right[1], english=["Evening fell."]), self.right[2]]
        path = self.root / "substitution"
        self.assess(path, "fidelity", other)
        self.assertEqual(report(self.paths["prose"], path)["both_wins"], 2)
        with self.assertRaises(ValueError):
            verify(**(self.paths | {"fidelity": path}))
        save(self.root / "different", other)
        with self.assertRaises(ValueError):
            verify(**(self.paths | {"right": self.root / "different"}))

    def test_roles_and_coverage(self):
        cases, left, right, prose, source = self.paths.values()
        for args in [(cases, right, left, prose, source), (cases, left, right, source, prose),
                     (cases, left, right, prose, prose), (cases, left, left, prose, source)]:
            with self.assertRaises(ValueError):
                verify(*args)
        for i, rows in enumerate([self.right[:-1], self.right + self.right[:1],
                                  [dict(r, method="other") for r in self.right],
                                  [dict(r, input="stale") for r in self.right],
                                  [dict(r, changed=False) for r in self.right],
                                  [dict(r, status="invalid") for r in self.right]]):
            path = self.root / str(i)
            save(path, rows)
            with self.subTest(i=i), self.assertRaises(ValueError):
                verify(cases, left, path, prose, source)

    def test_changed_case_even_after_rehashing_proposals(self):
        for key, value in (("id", "new"), ("chinese", ["夜里。", "晚上。", "天明。"])):
            cases = [dict(self.cases[0], **{key: value}), *self.cases[1:]]
            inputs = dict(self.paths)
            for side, rows in (("cases", cases), ("left", self.left), ("right", self.right)):
                inputs[side] = self.root / (key + side)
                if side != "cases":
                    rows = [dict(rows[0], input=digest(cases[0]), id=cases[0]["id"]), *rows[1:]]
                save(inputs[side], rows)
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(**inputs)

    def test_matching_summary_tampering(self):
        for field, value in (("right", "private-impostor"), ("right_status", {"edited": 3})):
            for rubric in ("prose", "fidelity"):
                path = self.paths[rubric] / "summary.json"
                summary = load(path)[0]
                summary.update(right="private-second", right_status={"edited": 2, "unchanged": 1})
                path.write_text(compact(summary | {field: value}))
            self.assertEqual(report(self.paths["prose"], self.paths["fidelity"])["n"], 3)
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(**self.paths)

    def test_seed_keys_and_ballots(self):
        for role in ("prose", "fidelity"):
            root = self.paths[role]
            for name in ("seed.json", "private-keys.jsonl", "ballots.jsonl"):
                path = root / name
                raw = path.read_bytes()
                data = load(path) if name == "seed.json" else [json.loads(line) for line in raw.splitlines()]
                if name == "seed.json":
                    data[0]["seed"] = "private-other"
                elif name == "private-keys.jsonl":
                    for key in data:
                        key[self.cases[0]["id"]]["digest"] = "private-other"
                else:
                    data[1][0]["choice"] = "tie"
                path.write_text("".join(compact(row) + "\n" for row in data))
                with self.subTest(role=role, name=name), self.assertRaises(ValueError):
                    verify(**self.paths)
                path.write_bytes(raw)
        seed = self.paths["fidelity"] / "seed.json"
        seed.unlink()
        with self.assertRaises(ValueError):
            verify(**self.paths)
        self.assertFalse(seed.exists())

    def test_cli_keeps_inputs_private(self):
        cmd = [sys.executable, "-B", Path(__file__).with_name("verify.py")]
        for key, path in self.paths.items():
            cmd.extend(["--" + key, path])
        ok = subprocess.run(cmd, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(ok.stdout), verify(**self.paths))
        self.paths["left"].write_text('{"private":1,"private":2}')
        for extra in ([], ["--private-option"]):
            bad = subprocess.run(cmd + extra, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(bad.stdout, "")
            for secret in ("private", str(self.root)):
                self.assertNotIn(secret, bad.stderr + ok.stdout + ok.stderr)
