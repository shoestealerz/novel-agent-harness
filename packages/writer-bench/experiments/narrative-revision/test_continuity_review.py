"""Check the complete private command with synthetic CLI transcripts and no external inference."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import continuity_review as review
from protocol import compact
import reference_audit as audit
import reference_choice as choice
import revise_chapter as chapter
import test_pipeline as stages
import test_revise_chapter as fixture
import test_workflow


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.out, self.report = self.root / "chapter", self.root / "report"
        self.files = ["--method", "proofread", "--audit", "--coverage",
                      "--out", str(self.out), "--report", str(self.report)]
        for name, content in [
            ("input", fixture.RAW), ("source", "\n".join(fixture.SOURCE).encode()),
            ("previous-input", b"The Blue Gate stood ajar."), ("previous-source", "青门半掩。".encode()),
        ]:
            path = self.root / ("hidden-" + name)
            path.write_bytes(content)
            self.files.extend(["--" + name, str(path)])
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(redirect_stderr(self.log))
        self.mode = "confirmed"
        self.calls = []
        self.enterContext(patch("inference._exec", side_effect=self.transcript))

    def transcript(self, args, prompt, schema, timeout):
        self.calls.append(1)
        if not prompt.startswith((audit.SCAN, audit.VERIFY, choice.PROMPT)):
            return test_workflow.transcript(args, prompt, schema, timeout)
        card = json.loads(prompt.rsplit("\n", 1)[1])
        first = dict(previous=True, en=1, zh=1, english="Blue Gate", chinese="青门")
        second = dict(previous=False, en=1, zh=1, english="pushed open", chinese="推开")
        if prompt.startswith(audit.SCAN):
            pairs = [dict(first=first, second=second, suspect="second", reason="Earlier action.")]
            if self.mode == "invalid":
                second["english"] = "invented"
            elif self.mode == "none":
                pairs = []
            response = dict(id=card["id"], complete=True, pairs=pairs)
        elif prompt.startswith(audit.VERIFY):
            response = dict(id=card["id"], first=first, second=second, linked="yes",
                            broken="uncertain" if self.mode == "uncertain" else "yes",
                            fault="second", reason="Read </script><script>alert(1)</script> literally.")
        else:
            wanted = fixture.ORIGINAL if self.mode != "proposal" else stages.SECOND
            target = dict(second, english="opened" if wanted == fixture.ORIGINAL else "pushed open")
            self.assertIn(wanted, (card["A"], card["B"]))
            response = dict(id=card["id"], choice="A" if card["A"] == wanted else "B",
                            finding="repair", meaning_ok=True, english_ok=True, target=target, link=first,
                            reason="A synthetic illustration.")
        events = [{"type": "thread.started"}, {"type": "turn.started"},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": compact(response)}},
                  {"type": "turn.completed", "usage": fixture.USAGE}]
        return "\n".join(map(compact, events)).encode(), 0

    def run_review(self, *extra):
        args = review.parser().parse_args([*self.files, *extra])
        return review.process(args)

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_alternative_preserves_separate_proof_and_stable_replay(self):
        result = self.run_review()
        self.assertEqual(result["scan"]["targets"], 1)
        self.assertEqual(result["alternatives"]["control"], 1)
        self.assertEqual(result["usage"]["calls"], 4)
        self.assertEqual(result["added_flags"], 1)
        proof = self.out / result["chapter"]["proof"]
        self.assertEqual(proof.read_bytes(), fixture.RAW.replace(fixture.ORIGINAL.encode(), stages.SECOND.encode()))
        source = (self.out / result["chapter"]["review"]).read_text()
        page = (self.report / result["review"]).read_text()
        self.assertIn("compare Six-stage", page)
        self.assertNotIn("compare Six-stage", source)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("previous chapter", page)
        self.assertIn(fixture.EXTRA, page)
        self.assertNotIn("hidden-", self.log.getvalue() + page)
        before = self.snapshot()
        self.calls.clear()
        for flags in (["--offline"], []):
            self.assertEqual(self.run_review(*flags)["usage"], result["usage"])
            self.assertFalse(self.calls)
            self.assertEqual(self.snapshot(), before)

    def test_no_candidates_does_not_trigger_extra_calls(self):
        self.mode = "none"
        self.assertEqual(self.run_review()["usage"]["calls"], 1)
        self.assertEqual(self.run_review("--offline")["added_flags"], 0)

    def test_uncertain_reference_is_flagged_without_alternative(self):
        self.mode = "uncertain"
        summary = self.run_review()
        self.assertEqual(summary["alternatives"]["requests"], 0)
        self.assertIn("Unresolved connection", (self.report / summary["review"]).read_text())

    def test_unbound_anchors_cannot_recommend(self):
        self.mode = "invalid"
        result = self.run_review()
        self.assertTrue(result["scan"]["incomplete"])
        self.assertEqual(result["alternatives"]["requests"], 0)
        self.assertIn("scan has gaps", (self.report / result["review"]).read_text())

    def test_preserve_a_proposal_if_both_readers_favor_it(self):
        self.mode = "proposal"
        result = self.run_review()
        self.assertEqual(result["alternatives"]["proposal"], 1)
        page = (self.report / result["review"]).read_text()
        self.assertNotIn("compare Six-stage", page)
        self.assertIn("favored Proposal", page)

    def test_preflight_refuses_links_or_shared_folders_before_calls(self):
        self.report.mkdir(mode=0o700)
        link = self.root / "link"
        link.symlink_to(self.report)
        for target in (self.root, self.out / "sub", self.out, link):
            with self.assertRaises(chapter.WorkflowError):
                self.run_review("--report", str(target))
        self.assertRaises(chapter.WorkflowError, self.run_review, "--offline")
        self.assertFalse(self.calls)

    def test_publication_rejects_tampered_evidence_without_inference(self):
        result = self.run_review()
        self.calls.clear()
        page = self.report / result["review"]
        old = page.read_bytes()
        for p in (self.report / "source.json", self.report / "audit/summary.json",
                  self.report / "alternatives/compare/calls/0000/receipt.json",
                  self.report / "manifest.json", page, self.root / "hidden-previous-input"):
            with self.subTest(name=p.name):
                original = p.read_bytes()
                p.write_bytes(b"incorrect")
                self.assertRaises(chapter.WorkflowError, self.run_review)
                self.assertFalse(self.calls)
                p.write_bytes(original)
        self.assertEqual(page.read_bytes(), old)
