"""Offline chapter alignment, restart and privacy checks with synthetic CLI transcripts."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import intake
from inference import InferenceError
from protocol import load


class IntakeTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.args = SimpleNamespace(input=root / "hidden-en", source=root / "hidden-zh",
                                    previous_input=None, previous_source=None, out=root / "run",
                                    model="synthetic", effort="high", workers=1, retry_failed=0)
        self.lines = [f"Private <script>{n}</script>" + " word" * 145 for n in range(3)]
        self.raw = ("\ufeff\t " + " \r\n\r\n\t".join(self.lines) + " \r\n").encode()
        self.args.input.write_bytes(self.raw)
        self.source = ["甲。", "乙。", "丙。", "丁。", "戊。", "己。"]
        self.args.source.write_text("\n".join(self.source))
        self.ranges = [(1, 2), (2, 3), (5, 5)]
        self.change = {}
        self.calls = []
        self.fail = False
        self.omit = False
        self.enterContext(patch("inference._exec", self.transcript))

    def previous(self):
        self.args.previous_input = self.args.input.with_name("hidden-pre-en")
        self.args.previous_source = self.args.input.with_name("hidden-pre-zh")
        self.args.previous_input.write_text("Earlier.")
        self.args.previous_source.write_text("先前。")

    def answer(self, prompt):
        self.calls.append(prompt)
        questions = json.loads(prompt.rsplit("\n", 1)[-1])["focuses"]
        self.assertEqual([q["english"][0] for q in questions], self.lines)
        records = []
        for i, (item, (first, last)) in enumerate(zip(questions, self.ranges, strict=True)):
            records.append(dict(id=item["id"], first=first, last=last,
                                first_cue=self.source[first - 1], last_cue=self.source[last - 1],
                                confidence="partial" if i == 1 else "clear", note="Private <script>note</script>"))
        records[1].update(self.change)
        if self.omit:
            records.pop()
        return dict(matches=records[::-1])

    def transcript(self, args, prompt, schema, timeout):
        if self.fail:
            self.calls.append(prompt)
            raise InferenceError("Synthetic execution failure")
        events = [
            dict(type="thread.started"), dict(type="turn.started"),
            dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(self.answer(prompt)))),
            dict(type="turn.completed", usage=dict(input_tokens=10, output_tokens=2,
                                                    cached_input_tokens=1, reasoning_output_tokens=0)),
        ]
        return "\n".join(map(json.dumps, events)).encode(), 0

    def test_prior_context_coverage_and_replay_among_workflow_siblings(self):
        self.previous()
        chapters, cases = intake.prepare(self.args)
        self.assertEqual(chapters, [dict(chapter=1, english=["Earlier."], chinese=["先前。"]),
                                    dict(chapter=2, english=self.lines, chinese=self.source)])
        self.assertEqual([c["chapter"] for c in cases], [2, 2, 2])
        self.assertEqual([c["start"] for c in cases], [1, 2, 3])
        self.assertEqual([c["zh_focus"] for c in cases], [[1, 2], [2, 3], [5, 5]])
        self.assertNotIn("Earlier.", self.calls[0])
        self.assertNotIn("先前", self.calls[0])
        root = self.args.out
        self.assertEqual(chapters, load(root / "chapters.jsonl"))
        self.assertEqual(cases, load(root / "cases.jsonl"))
        manifest, = load(root / "intake.json")
        for name in ("input", "source", "previous_input", "previous_source"):
            self.assertEqual(manifest[name], sha256(getattr(self.args, name).read_bytes()).hexdigest())
        report, = load(root / "alignment/coverage.json")
        self.assertEqual(report["duplicated"], [2])
        self.assertEqual(report["uncovered"], [4, 6])
        self.assertEqual(report["counts"]["partial_alignments"], 1)
        page = (root / "alignment/review.html").read_text()
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>", page)
        for path in root.rglob("*"):
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        (root / "editor").mkdir()
        (root / "editor/other.json").write_text("{}")
        self.assertEqual(intake.prepare(self.args), (chapters, cases))
        self.assertEqual(len(self.calls), 1)
        self.assertNotIn("Private", self.log.getvalue())
        self.assertNotIn("hidden-", self.log.getvalue())
        self.assertEqual(self.args.input.read_bytes(), self.raw)

    def test_report_after_interrupted_rejection_is_not_a_new_judgment(self):
        self.change = {"confidence": "uncertain"}
        with patch("revise._publish", side_effect=OSError("private failure")), self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.change = {}
        with self.assertRaisesRegex(intake.IntakeError, "review.html"):
            intake.prepare(self.args)
        self.assertEqual(len(self.calls), 1)
        root = self.args.out
        self.assertIn("Uncertain source correspondence", (root / "alignment/review.html").read_text())
        self.assertFalse((root / "cases.jsonl").exists())
        (root / "alignment/calls/0000/receipt.json").unlink()
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.assertEqual(len(self.calls), 1)

    def test_unsupported_endpoints_wrong_order_and_incomplete_ids(self):
        for i, (change, reason) in enumerate((
            ({"first_cue": "unseen"}, "endpoint"), ({"last": 0}, "Invalid Chinese"),
            ({"first": 2, "last": 1}, "Invalid Chinese"), ({"last": 1, "first": 1}, "backwards"),
            ({"first": 1}, "backwards"), ({"id": "foreign"}, "malformed"), ({}, "malformed"),
        )):
            self.args.out = self.args.out.with_name(f"test-{i}")
            self.change = change
            self.ranges[0] = (2, 2) if i == 4 else (1, 2)
            self.omit = not change
            with self.subTest(i), self.assertRaisesRegex(intake.IntakeError, "review.html"):
                intake.prepare(self.args)
            self.assertIn(reason, (self.args.out / "alignment/review.html").read_text())
            self.assertFalse((self.args.out / "cases.jsonl").exists())

    def test_one_chapter_and_injected_runner_replay(self):
        def local(prompt, schema, out, **kwargs):
            return dict(answer=self.answer(prompt), cached=False, seconds=1,
                        usage=dict(input_tokens=2, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=0))
        chapters, cases = intake.prepare(self.args, local)
        self.assertEqual([c["chapter"] for c in chapters], [1])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(intake.prepare(self.args, local), (chapters, cases))
        self.assertEqual(len(self.calls), 1)
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.assertEqual(len(self.calls), 1)

    def test_recorded_failure_needs_explicit_retry(self):
        self.fail = True
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.fail = False
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.args.retry_failed = 1
        intake.prepare(self.args)
        intake.prepare(self.args)
        self.assertEqual(len(self.calls), 2)
        usage, = load(self.args.out / "alignment/usage.json")
        self.assertEqual((usage["calls"], usage["failed_attempts"]), (2, 1))

    def test_concurrent_intake_shares_one_receipt(self):
        with ThreadPoolExecutor(max_workers=2) as workers:
            first, second = list(workers.map(intake.prepare, [self.args, self.args]))
        self.assertEqual(first, second)
        self.assertEqual(len(self.calls), 1)

    def test_changed_input_during_call_requires_restoration(self):
        def changed(*args, **kwargs):
            self.args.input.write_bytes(self.raw + b" ")
            return self.transcript(*args, **kwargs)

        with patch("inference._exec", changed), self.assertRaisesRegex(intake.IntakeError, "during alignment"):
            intake.prepare(self.args)
        self.assertFalse((self.args.out / "cases.jsonl").exists())
        self.args.input.write_bytes(self.raw)
        intake.prepare(self.args)
        self.assertEqual(len(self.calls), 1)

    def test_reject_changed_bytes_settings_and_report_tampering(self):
        self.previous()
        intake.prepare(self.args)
        for name in ("input", "source", "previous_input", "previous_source"):
            path = getattr(self.args, name)
            old = path.read_bytes()
            path.write_bytes(old + b" ")
            with self.subTest(name), self.assertRaisesRegex(intake.IntakeError, "settings changed"):
                intake.prepare(self.args)
            path.write_bytes(old)
        self.args.effort = "max"
        with self.assertRaisesRegex(intake.IntakeError, "settings changed"):
            intake.prepare(self.args)
        self.args.effort = "high"
        page = self.args.out / "alignment/review.html"
        page.write_text("Manual copy")
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.assertEqual(page.read_text(), "Manual copy")
        self.assertEqual(len(self.calls), 1)

    def test_reject_unsafe_output_and_input_before_generation(self):
        self.args.previous_input = self.args.input
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.previous()
        alias = self.args.input.with_name("alias")
        os.link(self.args.input, alias)
        self.args.previous_source = alias
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.args.previous_source = self.args.input.with_name("hidden-pre-zh")
        self.args.previous_source.write_text("雪" * 40_001)
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.args.previous_source.write_text("先前。")
        self.args.out.mkdir(mode=0o700, exist_ok=True)
        (self.args.out / "foreign").touch()
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        (self.args.out / "foreign").unlink()
        self.args.out.chmod(0o755)
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.assertFalse(self.calls)

    def test_links_in_siblings_are_rejected(self):
        intake.prepare(self.args)
        sibling = self.args.out / "later"
        sibling.mkdir()
        path = sibling / "alias"
        path.symlink_to("missing")
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        path.unlink()
        os.link(self.args.input, path)
        with self.assertRaises(intake.IntakeError):
            intake.prepare(self.args)
        self.assertEqual(len(self.calls), 1)
