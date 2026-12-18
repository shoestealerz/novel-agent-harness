"""End-to-end verification of separate private review and optional repair exports."""
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import repair_chapter as repair
from protocol import compact
import test_continuity_review as integration
from test_desk import Scripts


def payload(path):
    scripts = Scripts()
    scripts.feed(path.read_text())
    return json.loads(scripts.data["data"])


class ChapterRepairs(unittest.TestCase):
    def setUp(self):
        self.fixture = integration.ReviewTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.folder = self.fixture.root / "optional"
        self.files = [*self.fixture.files, "--repairs", str(self.folder)]

    def process(self, *extra):
        return repair.process(repair.parser().parse_args([*self.files, *extra]))

    def test_companion_uses_the_right_identity(self):
        self.fixture.run_review()
        first = self.fixture.snapshot()
        self.fixture.calls.clear()
        results = self.process()
        self.assertEqual(results["repairs"]["initial_control"], 1)
        self.assertEqual(results["usage"]["calls"], 0)
        report = payload(self.fixture.report / "review.html")
        copy = payload(self.folder / "review.html")
        self.assertEqual(copy["identity"], report["identity"])
        self.assertEqual(copy["chapter"], report["chapter"])
        self.assertEqual(copy["fixes"][0]["text"], report["chapter"]["control"][0])
        self.assertFalse(self.fixture.calls)
        self.assertEqual({k: k.read_bytes() for k in first}, first)
        self.assertNotIn("hidden-", compact(results))
        self.assertNotIn("hidden-", (self.folder / "review.html").read_text())
        self.assertNotIn("<script>alert(1)</script>", (self.folder / "review.html").read_text())

    def test_run_and_replay_offline_in_separate_process(self):
        self.process()
        before = self.fixture.snapshot()
        cli = [sys.executable, "-B", str(repair.repairs_page.ROOT / "repair_chapter.py"), *self.files, "--offline"]
        call = subprocess.run(cli, capture_output=True)
        self.assertEqual(call.returncode, 0)
        result = json.loads(call.stdout.splitlines()[-1])
        self.assertEqual(result["repairs"]["offered"], 1)
        self.assertEqual(result["continuity"]["chapter"]["new_calls"], 0)
        self.assertEqual(before, self.fixture.snapshot())
        (self.folder / "links/seal.json").unlink()
        bad = subprocess.run(cli, capture_output=True)
        self.assertNotEqual(bad.returncode, 0)
        for word in ("hidden-", str(self.fixture.root), "Gate"):
            self.assertNotIn(word.encode(), bad.stderr + bad.stdout + call.stdout + call.stderr)

    def test_empty_case_and_interrupted_publish(self):
        self.fixture.mode = "none"
        result = self.process()
        self.assertEqual(result["repairs"]["pairs"], 0)
        self.assertEqual(result["usage"]["calls"], 0)
        self.fixture.calls.clear()
        page = self.folder / "review.html"
        original = page.read_bytes()
        self.assertFalse(payload(page)["fixes"])
        page.unlink()
        self.assertRaises(repair.chapter.WorkflowError, self.process, "--offline")
        self.process()
        self.assertEqual(page.read_bytes(), original)
        self.assertFalse(self.fixture.calls)

    def test_reject_overlapping_folders_and_changed_assets(self):
        for location in (self.fixture.out, self.fixture.report, self.fixture.root, self.fixture.report / "sub"):
            with self.assertRaises(repair.chapter.WorkflowError):
                self.process("--repairs", str(location))
        with patch.object(repair.repairs_page, "_asset", return_value="extra markup"):
            self.assertRaises(repair.chapter.WorkflowError, self.process)
        self.assertFalse(self.fixture.calls)

    def test_unusable_after_report_or_decision_corruption(self):
        self.process()
        self.fixture.calls.clear()
        for path in (self.fixture.report / "review.html", self.folder / "links/decisions.jsonl",
                     self.folder / "review.html", self.folder / "binding.json", self.folder / "manifest.json"):
            before = path.read_bytes()
            path.write_bytes(b"junk")
            self.assertRaises(repair.chapter.WorkflowError, self.process)
            path.write_bytes(before)
        self.assertFalse(self.fixture.calls)
