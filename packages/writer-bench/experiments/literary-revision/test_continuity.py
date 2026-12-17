"""Synthetic continuity checks, including speakers and adjacent edit windows."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from continuity import inspect_versions, summarize
from edit import render
from protocol import load, save


def pair(original, proposed, *, start=1, chapter=1, **extra):
    case = {
        "id": f"private-{chapter}-{start}", "chapter": chapter, "start": start,
        "english": original, "before": [], "after": [], "terms": [],
        "chinese": ["前", "月湖。月湖。", "后"], "zh_start": 3, "zh_focus": [4, 4], **extra,
    }
    return case, render(case, {"english": proposed}, "synthetic")


def check(*pairs):
    cases, proposals = zip(*pairs)
    saved = deepcopy(pairs)
    rows = inspect_versions(list(cases), list(reversed(proposals)))
    if pairs != saved:
        raise AssertionError("Unexpected input mutation")
    return rows


class ContinuityTests(unittest.TestCase):
    def test_dropped_and_extra_marks(self):
        for line in ['“Hurry!', '"Hurry!', 'Hurry!”', 'Hurry!"', '“Hurry!””']:
            with self.subTest(line=line):
                row, = check(pair(["“Hurry!”"], [line], start=8))
                self.assertEqual(row["status"], "review")
                self.assertEqual(row["flags"][0]["kind"], "quote_balance")
                self.assertEqual(row["flags"][0]["paragraph"], 8)

    def test_valid_speech_and_preexisting_issues(self):
        for old, new in [
            (['“Stop,” she said, “please.”'], ['She said, "Please stop."']),
            (["“Don’t stop!”"], ['"Don\'t," she whispered, "stop."']),
            (["“Wait. Go on.”"], ["“Wait,\n“go on.”"]),  # tested separately as a layout change
            (["“Run.\n“Hide.”"], ["“Go.\n“Stay low.”"]),
            (["“Run.", "“Hide.”"], ['"Run now.', '"Hide here."']),
            (["He was 6' 2\" tall."], ["At 6' 2\", he towered over them."]),
            (["“Lost mark."], ["“Still missing."]),
            (["‘You’re early,’ he said."], ["‘Don’t go,’ she said."]),
        ]:
            with self.subTest(old=old):
                row, = check(pair(old, new))
                if old[0].count("\n") != new[0].count("\n"):
                    self.assertEqual(row["status"], "invalid")
                else:
                    self.assertEqual(row["flags"], [])
                    self.assertEqual(row["status"], "clear")

    def test_boundary_partner_and_context(self):
        first = pair(["“Stay"], ["“Stay"], after=["until dawn.”"])
        second = pair(["until dawn.”"], ["until noon."], start=2, before=["“Stay"])
        rows = check(second, first)
        self.assertEqual([r["id"] for r in rows], [second[0]["id"], first[0]["id"]])
        self.assertEqual(rows[0]["flags"], [
            dict(kind="quote_balance", paragraph=2, unpaired=1, side="open", count=1)
        ])
        self.assertEqual(rows[1]["flags"], [])
        continued, = check(pair(["“Look.”"], ["“Look."], after=["“The sun!”"]))
        self.assertEqual(continued["status"], "clear")

    def test_term_counts_use_whole_words_and_source_evidence(self):
        terms = [["月湖", "Moon Lake"], ["月湖", "Moon Lake"], ["前", "Keep"]]
        case = pair(["Keep Moon Lake’s name.", "Moon Lake."],
                    ["Moon Lake's name.", "Moon Lakes."], start=10, terms=terms)
        row, = check(case)
        self.assertEqual(row["flags"], [
            dict(kind="term_count", paragraph=11, term="Moon Lake", zh="月湖", before=2, after=1)
        ])
        row, = check(pair(["Moon Lake."], ["Moon Lake, O moon  lake."], terms=terms))
        self.assertEqual(row["flags"][0]["after"], 2)
        row, = check(pair(["Moon Lake.", "Nothing."], ["Nothing.", "Moon Lake."], terms=terms))
        self.assertEqual(row["flags"], [])

    def test_new_neighbor_overlap_only_once(self):
        repeated = "She watched the white bird disappear across the valley"
        first = pair(["She watched."], [repeated + "."])
        second = pair(["It flew home."], [repeated + " and head home."], start=2)
        rows = check(second, first)
        self.assertEqual(summarize(rows), {
            "passages": 2, "clear": 1, "review": 1, "invalid": 0, "flags": {"duplicate_boundary": 1},
        })
        self.assertEqual(rows[0]["flags"][0]["neighbor"], 1)
        row, = check(pair(["She watched."], [repeated + "."], after=[repeated]))
        self.assertEqual(row["flags"][0]["paragraph"], 1)
        for other in [pair(["It flew home."], [repeated], start=3),
                      pair(["It flew home."], [repeated], start=2, chapter=2)]:
            self.assertEqual(summarize(check(first, other))["flags"], {})
        row, = check(pair([repeated, repeated], [repeated + "!", repeated]))
        self.assertEqual(row["flags"], [])

    def test_digits_ignore_grouping_and_reordering(self):
        row, = check(pair(["Ten years. 1,000 days.", "At 2 or 4.", "By 8."],
                          ["Ten years. 1000 days.", "At 4 or 2.", "By 9."]))
        self.assertEqual(row["flags"], [
            dict(kind="number_change", paragraph=3, before=["8"], after=["9"])
        ])

    def test_invalid_layout_and_pending_edits_stay_visible(self):
        c, p = pair(["Rivers\nMountains."], ["Water\nHills."])
        for lines in [[], ["Water."], ["\nHills."], [" "]]:
            row, = check((c, {**p, "english": lines}))
            self.assertEqual((row["status"], row["flags"][0]["kind"]), ("invalid", "layout"))
        for status in ("invalid", "withheld", "partial", "review"):
            row, = check((c, {**p, "status": status}))
            self.assertEqual(row["status"], "review" if status in ("partial", "review") else "invalid")

    def test_shape_identity_and_inconsistent_neighbors(self):
        c, p = pair(["A."], ["B."], after=["C."])
        for cases, proposals in [
            ([c], []), ([c], [p, p]), ([c], [{**p, "input": "bad"}]),
            ([c], [{**p, "changed": 0}]), ([c], [{**p, "id": "unrelated"}]),
        ]:
            with self.assertRaises(ValueError):
                inspect_versions(cases, proposals)
        with self.assertRaises(ValueError):
            check((c, p), pair(["D."], ["E."], start=2))

    def test_cli_private_records_and_aggregate_console(self):
        c, p = pair(["Moon Lake."], ["A lake."], terms=[["月湖", "Moon Lake"]])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            save(root / "cases", [c])
            save(root / "proposals", [p])
            out = root / "results"
            result = subprocess.run([
                sys.executable, "-B", Path(__file__).with_name("continuity.py"),
                "--cases", root / "cases", "--proposals", root / "proposals", "--out", out,
            ], check=True, capture_output=True, text=True)
            report = out / "continuity.jsonl"
            self.assertEqual(report.stat().st_mode & 0o777, 0o600)
            self.assertEqual(load(report), check((c, p)))
            self.assertEqual(json.loads(result.stdout), load(out / "summary.json")[0])
            self.assertNotIn("private", result.stdout)
            self.assertNotIn("Moon", result.stdout)
            self.assertFalse(result.stderr)


if __name__ == "__main__":
    unittest.main()
