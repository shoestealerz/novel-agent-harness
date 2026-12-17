"""Synthetic paragraph histories. No inference or manuscript access."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from edit import render
from protocol import compact, save
from trajectory import trajectory


def passage(i):
    return dict(id=f"private-id-{i}", chapter=i, start=1, english=["Wait.", "Rain\nfalls."],
                chinese=["等。", "雨落。"], zh_focus=[1, 2], zh_start=1)


class TrajectoryTests(unittest.TestCase):
    def setUp(self):
        self.cases = [passage(1), passage(2)]
        self.first = self.stage("Stay.", "Rain\nfalls.", "Wait.", "Snow\nfalls.")

    def stage(self, *lines):
        return [render(case, {"english": list(lines[2*i:2*i+2])}, "private-editor")
                for i, case in enumerate(self.cases)]

    def test_exact_changes_and_overlapping_reversions(self):
        second = self.stage("Stop.", "Rain\nfalls.", "Stay.", "Snow\nfalls.")
        third = self.stage("Stay.", "rain\nfalls.", "Wait.", "Snow\nfalls.")
        fourth = self.stage("Stay.", "rain\nfalls.", "Stay.", "Rain\nfalls.")
        rows = trajectory(self.cases, [self.first, second[::-1], third, fourth, fourth])
        self.assertEqual(rows[0], dict(step=1, passages=2, paragraphs=4, changed=2, unchanged=2,
                                       first_edits=2, re_edits=0, reversions=0, reversions_to_original=0,
                                       retained=0, net_changed=2))
        # The same wording occurred elsewhere. It is still new at this address.
        self.assertEqual((rows[1]["first_edits"], rows[1]["re_edits"], rows[1]["reversions"]), (1, 1, 0))
        self.assertEqual(rows[2], dict(step=3, passages=2, paragraphs=4, changed=3, unchanged=1,
                                       first_edits=1, re_edits=2, reversions=2, reversions_to_original=1,
                                       retained=1, net_changed=3))
        self.assertEqual((rows[3]["first_edits"], rows[3]["re_edits"], rows[3]["reversions"]), (0, 2, 2))
        self.assertEqual((rows[4]["changed"], rows[4]["retained"], rows[4]["net_changed"]), (0, 3, 3))
        for row in rows:
            self.assertTrue(all(type(v) is int for v in row.values()))
            self.assertEqual(row["changed"] + row["unchanged"], row["paragraphs"])
            self.assertEqual(row["first_edits"] + row["re_edits"], row["changed"])
            self.assertEqual(row["retained"] + row["changed"] - row["reversions_to_original"], row["net_changed"])

    def test_unchanged_start_and_first_edit_after_repeated_original(self):
        original = [render(case, case, "original") for case in self.cases]
        rows = trajectory(self.cases, [original, original, self.first, original, self.first])
        self.assertEqual([r["net_changed"] for r in rows], [0, 0, 2, 0, 2])
        self.assertEqual([r["first_edits"] for r in rows], [0, 0, 2, 0, 0])
        self.assertEqual([r["reversions_to_original"] for r in rows], [0, 0, 0, 2, 0])
        self.assertEqual([r["reversions"] for r in rows], [0, 0, 0, 2, 2])

    def test_reject_unavailable_or_mismatched_rows(self):
        for patch in ({"method": "other"}, {"id": "foreign"}, {"input": "stale"}, {"status": "unchanged"},
                      {"status": "review"}, {"changed": True}, {"changed": 2}, {"english": ["Stay."]},
                      {"english": ["Stay.", "Rain falls."]}, {"english": ["Wait.", "Rain\n "]},
                      {"english": ["Wait.", "Rain\n\0falls."]}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                trajectory(self.cases, [self.first, [self.first[0] | patch, self.first[1]]])
        bad = [render(c, {"english": []}, "private-editor") for c in self.cases]
        with self.assertRaises(ValueError):
            trajectory(self.cases, [self.first, bad])
        stale = [self.cases[0] | {"chapter": 3}, self.cases[1]]
        with self.assertRaises(ValueError):
            trajectory(stale, [self.first])

    def test_missing_or_duplicate_coverage(self):
        for steps in ([], [[]], [self.first[:1]], [self.first + self.first[:1]]):
            with self.assertRaises(ValueError):
                trajectory(self.cases, steps)
        with self.assertRaises(ValueError):
            trajectory([], [[]])

    def test_cli_privacy_and_order(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = root / "private-cases"
            first = root / "private-first"
            second = root / "private-second"
            original = [render(c, c, "original") for c in self.cases]
            save(cases, self.cases)
            save(first, self.first)
            save(second, original)
            cmd = [sys.executable, "-B", Path(__file__).with_name("trajectory.py"), "--cases", cases,
                   "--proposals", first, "--proposals", second]
            ok = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(ok.stdout), trajectory(self.cases, [self.first, original]))
            self.assertEqual(ok.stderr, "")
            self.assertNotIn("private", ok.stdout)
            self.assertNotIn("Wait.", ok.stdout)
            second.write_text(compact({"id": "private-id"}) + "\n")
            for extra in ([], ["--private-argument"]):
                bad = subprocess.run(cmd + extra, capture_output=True, text=True)
                self.assertNotEqual(bad.returncode, 0)
                self.assertEqual(bad.stdout, "")
                for secret in ("private", str(root), "Wait."):
                    self.assertNotIn(secret, bad.stderr)
