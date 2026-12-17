"""Offline coverage checks on small, synthetic aligned passages."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from coverage_report import coverage
from edit import render
from protocol import save


def example(chapter, key, cue="响了"):
    case = {
        "id": key, "chapter": chapter, "start": 8, "zh_start": 3, "zh_focus": [4, 5],
        "english": ["At dusk.", "One bell.", "Rain\nagain.", "Wait."],
        "chinese": ["入夜。", "日暮，钟响了1声。", "雨又落。且慢。", "明天。"],
    }
    draft = render(case, {"english": ["Dusk.", "Bell.", "Rain\nreturns.", "Wait."]}, "direct")
    final = render(case, {"english": ["Dusk.", "A bell rang.", "Rain\nagain.", "Hold on."]}, "line")
    draft["evidence"] = [dict(paragraph=8, cue="日暮")]
    final["evidence"] = [dict(paragraph=9, cue=cue), dict(paragraph=10, cue="雨")]
    final["withheld"] = [dict(paragraph=11, cue="且慢", suggestion="private-suggestion")]
    return case, draft, final


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.case, self.direct, self.line = example(2, "private-case")

    def report(self, *changes):
        return coverage(*[[row] for row in (changes or (self.case, self.direct, self.line))])

    def test_two_partitions_exclude_reverted_text_and_withheld_suggestions(self):
        self.line["evidence"].append(dict(paragraph=9, cue="钟"))
        self.assertEqual(self.report(), {
            "paragraphs": 4, "changed": 3, "inherited": 1, "line_edited": 2,
            "with_evidence": 1, "without_evidence": 2,
        })
        del self.line["evidence"]
        self.assertEqual(self.report()["without_evidence"], 3)
        reverted = render(self.case, self.case, "line")
        result = self.report(self.case, self.direct, reverted)
        self.assertEqual(result["changed"], 0)
        self.assertEqual(result["without_evidence"], 0)

    def test_exact_nontrivial_cue_within_a_single_focus_paragraph(self):
        for cue in ("", " ", "，", "。", "明天", "日暮钟", "1声。雨", "雨 ", "1", "日暮，钟"):
            with self.subTest(cue=cue):
                result = self.report(*example(1, "private", cue))
                self.assertEqual(result["with_evidence"], int(cue in ("1", "日暮，钟")))

    def test_chapter_local_positions_and_overlapping_windows(self):
        other, draft, final = example(3, "other", "。")
        result = coverage([self.case, other], [draft, self.direct], [self.line, final])
        self.assertEqual((result["paragraphs"], result["changed"], result["with_evidence"]), (8, 6, 1))
        same, draft, final = example(2, "overlap")
        self.assertEqual(coverage([self.case, same], [draft, self.direct], [final, self.line]), self.report())
        final["english"][1] = "A bell tolled."
        with self.assertRaises(ValueError):
            coverage([self.case, same], [draft, self.direct], [final, self.line])

    def test_roles_identity_status_counts_and_layout(self):
        for patch in ({"method": "other"}, {"id": "unknown"}, {"status": "invalid"}, {"status": "unchanged"},
                      {"input": "foreign"}, {"changed": True}, {"changed": 0}, {"english": []},
                      {"english": ["Dusk.", "Bell.", "Rain\n ", "Wait."]}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.report(self.case, self.direct | patch, self.line)
        with self.assertRaises(ValueError):
            self.report(self.case, self.line, self.direct)
        with self.assertRaises(ValueError):
            self.report(self.case | {"zh_focus": [3, 5]}, self.direct, self.line)
        with self.assertRaises(ValueError):
            coverage([self.case], [self.direct], [self.line, self.line])

    def test_reject_malformed_or_foreign_evidence(self):
        for bad in (None, [{}], [{"paragraph": 9, "cue": 1}], [{"paragraph": 12, "cue": "钟"}],
                    [{"paragraph": 7, "cue": "钟"}], [{"paragraph": 9.0, "cue": "钟"}]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.report(self.case, self.direct, self.line | {"evidence": bad})

    def test_safe_cli(self):
        with TemporaryDirectory() as tmp:
            cmd = [sys.executable, "-B", Path(__file__).with_name("coverage_report.py")]
            for name, row in (("cases", self.case), ("direct", self.direct), ("line", self.line)):
                path = Path(tmp) / ("private-" + name)
                save(path, [row])
                cmd.extend(["--" + name, path])
            ok = subprocess.run(cmd, text=True, capture_output=True, check=True)
            self.assertEqual(json.loads(ok.stdout), self.report())
            self.assertTrue(all(type(v) is int for v in json.loads(ok.stdout).values()))
            self.assertEqual(ok.stderr, "")
            path.write_text('{"private":"x","private":"y"}')
            for extra in ([], ["--private-arg"]):
                failed = subprocess.run(cmd + extra, text=True, capture_output=True)
                self.assertNotEqual(failed.returncode, 0)
                self.assertEqual(failed.stdout, "")
                for secret in ("private", tmp, "钟", "bell"):
                    self.assertNotIn(secret, ok.stdout + failed.stderr)
