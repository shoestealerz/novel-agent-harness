"""Replay synthetic source audits from real receipt formats without a CLI or model."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import audit_proof
import change_audit
import fidelity
from inference import _save
from protocol import compact, digest, load, save
from test_change_audit import example


def transcript(args, prompt, schema, timeout):
    cards = json.loads(prompt.splitlines()[-1])
    reviews = []
    for card in reversed(cards):
        if "revision" in card:
            issues = []
            if "will" in card["revision"][0]:
                issues.append(dict(kind="introduced", severity="material", category="modality",
                                   zh="或归", en="will", note="hidden-first"))
            if "duke" in card["original"][1] and "marquis" in card["revision"][1]:
                issues.append(dict(kind="repaired", severity="critical", category="rank",
                                   zh="侯爵", en="duke", note="hidden-second"))
            uncertain = "may" in card["revision"][0]
            reviews.append(dict(id=card["id"], status="uncertain" if uncertain else "complete",
                                note="hidden-note", issues=issues))
        else:
            word = "will" if card["cue"] == "或归" else "duke"
            side = next(k for k in ("A", "B") if word in " ".join(card[k]))
            reviews.append(dict(id=card["id"], faulty=side, severity="material",
                                zh=card["cue"], en=word, note="hidden-confirmation"))
    events = [{"type": "thread.started"}, {"type": "turn.started"},
              {"type": "item.completed", "item": {"type": "agent_message", "text": compact(dict(reviews=reviews))}},
              {"type": "turn.completed", "usage": dict(input_tokens=8, cached_input_tokens=1,
                                                       output_tokens=4, reasoning_output_tokens=2)}]
    return "\n".join(map(compact, events)).encode(), 0


class AuditProofTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch("inference._exec", side_effect=AssertionError("Unexpected model execution")))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.args = SimpleNamespace(cases=self.root / "cases", chapters=self.root / "chapters",
                                    left=self.root / "left", right=self.root / "right",
                                    model="gpt-6.3-astra", effort="high", workers=1, retry_failed=4)
        for name, rows in zip(("cases", "chapters", "left", "right"),
                              zip(*(example(n) for n in range(1, 8))), strict=True):
            save(getattr(self.args, name), reversed(rows) if name == "left" else rows)

    def create(self, full, execute=transcript):
        args = self.args
        args.batch = 1 if full else 5
        args.out = self.root / ("hidden-change" if full else "hidden-original")
        with patch("inference._exec", execute):
            if full:
                _, summary = change_audit.run(args)
            else:
                rows, summary = fidelity.process(load(args.cases), load(args.right), args)
                save(args.out / "audit.jsonl", rows)
                save(args.out / "summary.json", [summary])
        return summary

    def replay(self, full):
        a = self.args
        if full:
            return audit_proof.delta(a.cases, a.chapters, a.left, a.right, a.out)
        return audit_proof.original(a.cases, a.right, a.out)

    def snapshot(self):
        return {p: (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None) for p in self.root.rglob("*")}

    def test_both_modes_full_reconstruction_is_read_only(self):
        for full in (False, True):
            expected = self.create(full)
            self.assertEqual(expected["confirmed_material_introduced"], 5)
            self.assertEqual(expected["confirmed_material_repaired"], 6 if full else 0)
            self.assertEqual(expected["unresolved"], 1)
            if full:
                self.assertEqual(expected["identical"], 1)
            review = self.args.out
            self.assertEqual(load(review / "screen/usage.json")[0]["calls"], 6 if full else 2)
            self.assertEqual(load(review / "verify/usage.json")[0]["calls"], 11 if full else 1)
            before = self.snapshot()
            self.log.truncate(0)
            self.log.seek(0)
            self.assertEqual(self.replay(full), expected)
            self.assertEqual(self.log.getvalue(), "")
            self.assertEqual(before, self.snapshot())

    def test_mismatched_model_settings_cannot_be_reused(self):
        self.args.model = "gpt-6.2-astra"
        self.create(False)
        with self.assertRaises(ValueError):
            self.replay(False)

    def test_regular_audit_without_checkable_issues_skips_verification(self):
        self.args.right = self.args.left
        expected = self.create(False)
        self.assertEqual(expected["checks"], 0)
        self.assertFalse((self.args.out / "verify").exists())
        self.assertEqual(self.replay(False), expected)

    def test_identical_changes_need_no_receipts(self):
        self.args.right = self.args.left
        expected = self.create(True)
        self.assertEqual(expected["identical"], 7)
        self.assertEqual(expected["changed_paragraphs"], 0)
        self.assertFalse((self.args.out / "screen").exists())
        self.assertEqual(self.replay(True), expected)
        (self.args.out / "verify").mkdir(mode=0o700)
        with self.assertRaises(ValueError):
            self.replay(True)

    def test_recorded_failed_attempts_with_and_without_usage(self):
        for execute in (lambda *args: (b"", 1), lambda *args: (transcript(*args)[0], 1)):
            with self.assertRaises(RuntimeError):
                self.create(False, execute)
        expected = self.create(False)
        stage = self.args.out / "screen"
        usage, = load(stage / "usage.json")
        self.assertGreaterEqual(usage["unknown_usage"], 1)
        self.assertGreater(usage["failed_attempts"], usage["unknown_usage"])
        self.assertEqual(self.replay(False), expected)
        prior = stage / "calls/0000/receipt.json"
        row, = load(prior)
        row.pop("sha256")
        _save(prior, row | dict(request_sha256=digest("substitution")))
        with self.assertRaises(ValueError):
            self.replay(False)

    def reject(self, full, path, mutate):
        original = path.read_bytes()
        try:
            rows = load(path)
            mutate(rows)
            path.write_text("".join(compact(row) + "\n" for row in rows))
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "^Invalid or incomplete private audit"):
                self.replay(full)
        finally:
            path.write_bytes(original)

    def test_reject_false_reports_order_and_mismatched_sources(self):
        for full in (False, True):
            self.create(full)
            a = self.args
            self.reject(full, a.out / "summary.json", lambda rows: rows[0].update(unresolved=True))
            self.reject(full, a.out / "audit.jsonl", lambda rows: rows[0]["issues"][0].update(verdict="disputed"))
            self.reject(full, a.out / "audit.jsonl", lambda rows: rows.reverse())
            self.reject(full, a.out / "screen/plan.json", lambda rows: rows[0]["requests"].reverse())
            self.reject(full, a.out / "verify/usage.json", lambda rows: rows[0].update(input_tokens=0))
            self.reject(full, a.cases, lambda rows: rows.reverse())
            self.reject(full, a.right, lambda rows: rows[0].update(method="other"))
            self.reject(full, a.right, lambda rows: rows[0].update(changed=False))
            if full:
                self.reject(full, a.out / "bindings.jsonl", lambda rows: rows[0].update(identical=True))
                self.reject(full, a.out / "cases.jsonl", lambda rows: rows[0].update(zh_start=2))
                self.reject(full, a.out / "proposals.jsonl", lambda rows: rows[0].update(status="unchanged"))
                self.reject(full, a.chapters, lambda rows: rows[0]["chinese"].append("更晚。"))
                with self.assertRaises(ValueError):
                    audit_proof.delta(a.cases, a.chapters, a.right, a.left, a.out)

    def test_request_and_answer_tampering_even_with_valid_checksum(self):
        self.create(False)
        path = self.args.out / "screen/calls/0000/receipt.json"
        record, = load(path)
        record.pop("sha256")
        _save(path, record | dict(request_sha256=digest("foreign")))
        with self.assertRaises(ValueError):
            self.replay(False)
        record["answer"]["reviews"][0]["note"] = "unrecorded"
        _save(path, record)
        with self.assertRaises(ValueError):
            self.replay(False)

    def test_missing_or_linked_receipts_fail_without_execution(self):
        self.create(True)
        path = self.args.out / "verify/calls/0000/receipt.json"
        moved = path.rename(self.root / "elsewhere")
        with self.assertRaises(ValueError):
            self.replay(True)
        self.assertFalse(path.exists())
        path.symlink_to(moved)
        with self.assertRaises(ValueError):
            self.replay(True)

    def test_cli_redacts_failures_and_emits_only_the_summary(self):
        base = [sys.executable, "-B", Path(__file__).with_name("audit_proof.py")]
        env = dict(os.environ, LITERARY_CODEX_BIN=str(self.root / "unavailable"))
        for full in (False, True):
            summary = self.create(full)
            a = self.args
            cmd = base + ["delta" if full else "original", "--cases", a.cases, "--review", a.out]
            cmd += ["--chapters", a.chapters, "--left", a.left, "--right", a.right] if full else ["--proposals", a.right]
            ok = subprocess.run(cmd, capture_output=True, text=True, env=env, check=True)
            self.assertEqual(json.loads(ok.stdout), summary)
            self.assertEqual(ok.stderr, "")
            (a.out / "summary.json").unlink()
            for bad in (cmd, cmd + ["--hidden-option"], base + [str(self.root / "hidden-mode")]):
                failed = subprocess.run(bad, capture_output=True, text=True, env=env)
                self.assertNotEqual(failed.returncode, 0)
                self.assertEqual(failed.stdout, "")
                for secret in (str(self.root), "hidden-", "Lin", "Traceback"):
                    self.assertNotIn(secret, ok.stdout + failed.stderr)
