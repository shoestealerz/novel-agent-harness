"""Offline chapter workflow tests using synthetic, schema-checked model transcripts."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import revise_chapter
import desk
import fidelity
import folio
import intake
from inference import InferenceError
from protocol import compact, load
import supplement


ORIGINAL = "He opened the Blue Gate."
EDITED = "He pushed the Blue Gate open."
RAW = ("\ufeff\t" + ORIGINAL + "  \r\n\r\n  Rain fell. \r").encode()
SOURCE = ["他推开青门。", "有人来了。", "下雨了。"]
EXTRA = "Someone was coming."
USAGE = dict(input_tokens=12, cached_input_tokens=1, output_tokens=4, reasoning_output_tokens=2)


def reply(prompt, schema):
    packet = json.loads(prompt.rsplit("\n", 1)[1])
    fields = schema["properties"]
    if "matches" in fields:
        one, = packet["focuses"]
        return dict(matches=[dict(id=one["id"], first=1, last=3, first_cue=SOURCE[0], last_cue=SOURCE[2],
                                  confidence="partial", note="hidden-alignment")])
    if prompt.startswith(fidelity.SCREEN):
        return dict(reviews=[dict(id=c["id"], status="uncertain", note="hidden-review", issues=[]) for c in packet])
    if "readings" in fields:
        contents = dict(packet["english"])
        return dict(id=packet["id"], readings=[
            dict(number=n, zh=SOURCE[n - 1], en=contents.get(i, ""), first=i, last=i,
                 after=1 if not i else -1, status="present" if i else "omitted", reason="hidden-reading")
            for n, i in enumerate((1, 0, 2), 1)
        ])
    if prompt.startswith(supplement.TRANSLATE):
        return dict(id=packet["id"], translation=[dict(number=2, text=EXTRA)])
    if prompt.startswith(supplement.VERIFY):
        return dict(id=packet["id"], status="omitted", after=1, complete=True, faithful=True,
                    left=packet["english"][0][1], right=packet["english"][1][1],
                    evidence=[dict(number=2, zh=SOURCE[1])], reason="The arrival is missing.")
    field, = fields
    keys = fields[field]["items"]["properties"]
    edits = []
    for c in packet:
        item = {"id": c["id"]}
        if "english" in keys:
            item["english"] = c["english"]
        elif "corrections" in keys:
            item["corrections"] = []
            if prompt.startswith(folio.PROMPT):
                item["corrections"].append(dict(number=1, cue="推开", replacement=EDITED))
        elif "spans" in keys:
            item["spans"] = []
        else:
            raise AssertionError("Unrecognized editing request")
        edits.append(item)
    return {field: edits}


class ChapterTests(unittest.TestCase):
    def setUp(self):
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.directory / "hidden-run"
        self.en = self.directory / "hidden-english"
        self.zh = self.directory / "hidden-chinese"
        self.en.write_bytes(RAW)
        self.zh.write_text("\n".join(SOURCE))
        self.argv = ["--input", str(self.en), "--source", str(self.zh), "--method", "folio",
                     "--out", str(self.out), "--workers", "1", "--audit", "--coverage"]
        self.args = revise_chapter.parser().parse_args(self.argv)
        self.calls = []
        self.fail = None
        self.enterContext(patch("inference._exec", self.transcript))

    def transcript(self, args, prompt, schema, timeout):
        self.calls.append(prompt)
        self.assertEqual(args[args.index("-m") + 1], "gpt-6.3-astra")
        effort = "xhigh" if prompt.startswith(folio.PROMPT) else "high"
        self.assertIn(f'model_reasoning_effort="{effort}"', args)
        if self.fail and prompt.startswith(self.fail):
            raise InferenceError("hidden-provider-failure")
        answer = reply(prompt, json.loads(schema))
        events = [{"type": "thread.started"}, {"type": "turn.started"},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
                  {"type": "turn.completed", "usage": USAGE}]
        return "\n".join(map(compact, events)).encode(), 0

    def pair(self):
        self.args.previous_input = self.directory / "hidden-previous"
        self.args.previous_input.write_text("A day earlier.")
        self.args.previous_source = self.directory / "hidden-previous-source"
        self.args.previous_source.write_text("前一天。")

    def process(self):
        return revise_chapter.process(self.args)

    def rejected(self):
        before = len(self.calls)
        with self.assertRaises(revise_chapter.WorkflowError) as exc:
            self.process()
        self.assertEqual(len(self.calls), before)
        for fragment in ("hidden-", str(self.directory), "Traceback", ORIGINAL, SOURCE[0]):
            self.assertNotIn(fragment, str(exc.exception) + self.log.getvalue())

    def test_full_chapter_and_offline_replay(self):
        self.pair()
        first = self.process()
        self.assertEqual(first["review"], "exports/folio-audit-coverage/review.html")
        self.assertEqual(first["proof"], "exports/folio-audit-coverage/proposed.txt")
        self.assertEqual(first["calls"], 14)
        self.assertEqual(first["new_calls"], len(self.calls))
        self.assertEqual(first["input_tokens"], 14 * USAGE["input_tokens"])
        self.assertEqual(first["output_tokens"], 14 * USAGE["output_tokens"])
        for name in ("partial_alignments", "changed", "omitted", "proposed", "audit", "change", "coverage"):
            self.assertEqual(first[name], 1, name)
        self.assertEqual(first["unresolved"], 2)
        self.assertEqual(first["withheld_supplements"], 0)
        self.assertEqual(self.en.read_bytes(), RAW)
        self.assertEqual((self.out / first["proof"]).read_bytes(), RAW.replace(ORIGINAL.encode(), EDITED.encode()))
        page = (self.out / first["review"]).read_text()
        for expected in (EXTRA, ORIGINAL, EDITED, SOURCE[1]):
            self.assertIn(expected, page)
        for hidden in ("hidden-", str(self.directory)):
            self.assertNotIn(hidden, page + self.log.getvalue())
        before = {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.out.rglob("*") if p.is_file()}
        self.assertTrue(all(p.stat().st_mode & 0o077 == 0 for p in self.out.rglob("*")))
        self.args.offline = True
        with patch("inference._exec") as execute, patch("intake.run_model") as align:
            second = self.process()
            align.assert_not_called()
            execute.assert_not_called()
        self.assertEqual(second, first | dict(prior_calls=14, new_calls=0))
        self.assertEqual(before, {p: (p.stat().st_mtime_ns, p.read_bytes())
                                  for p in self.out.rglob("*") if p.is_file()})

    def test_prior_intake_and_different_checks_share_exact_stages(self):
        self.args.model, self.args.effort = "gpt-6.3-astra", "high"
        intake.prepare(self.args)
        self.args.method, self.args.coverage = "fourth", False
        initial = self.process()
        self.assertEqual((initial["prior_calls"], initial["new_calls"]), (1, 7))
        self.assertEqual(initial["change"], 0)
        self.assertFalse((self.out / "checks/fourth/change").exists())
        self.assertEqual((self.out / initial["proof"]).read_bytes(), RAW)
        self.args.coverage, self.args.offline = True, True
        self.rejected()
        self.assertFalse((self.out / "checks/fourth/coverage").exists())
        self.args.offline = False
        more = self.process()
        self.assertEqual(more["new_calls"], 4)
        self.args.audit, self.args.coverage = False, False
        plain = self.process()
        self.assertEqual(plain["new_calls"], 0)
        self.assertEqual(len({x["review"] for x in (initial, more, plain)}), 3)
        self.args.method = "folio"
        self.assertEqual(self.process()["new_calls"], 1)

    def test_failed_check_resumes_only_by_explicit_retry(self):
        self.fail = supplement.VERIFY
        with self.assertRaises(revise_chapter.WorkflowError):
            self.process()
        self.fail = None
        self.assertFalse((self.out / "exports").exists())
        self.rejected()
        self.args.offline, self.args.retry_failed = True, 1
        self.rejected()
        self.args.offline = False
        summary = self.process()
        self.assertEqual(summary["new_calls"], 1)
        for name in ("retries", "failed_attempts", "unknown_usage"):
            self.assertEqual(summary[name], 1)
        self.args.retry_failed, self.args.offline = 0, True
        self.assertEqual(self.process()["new_calls"], 0)
        self.assertEqual(len(self.calls), 15)

    def test_missing_and_altered_records_do_not_trigger_new_calls(self):
        summary = self.process()
        for name in ("alignment/calls/0000/receipt.json", "alignment/review.html",
                     "checks/folio/change/audit.jsonl", "checks/folio/audit/screen/usage.json",
                     "checks/folio/coverage", "checks/folio/supplement/verify/calls/0000/receipt.json",
                     "pipeline/folio.json", "fourth/proposals.jsonl", "cases.jsonl"):
            original = self.out / name
            moved = original.rename(self.directory / "saved")
            with self.subTest(name=name):
                self.rejected()
                self.assertFalse(original.exists())
            moved.rename(original)
        for name in (summary["proof"], summary["review"], "intake.json", "checks/folio/coverage/summary.json"):
            path = self.out / name
            original = path.read_bytes()
            path.write_bytes(b"hidden-extra")
            self.rejected()
            self.assertEqual(path.read_bytes(), b"hidden-extra")
            path.write_bytes(original)

    def test_changed_inputs_and_unsafe_roots(self):
        self.args.offline = True
        self.rejected()
        self.assertFalse(self.out.exists())
        self.args.offline = False
        self.pair()
        self.process()
        for name in ("input", "source", "previous_input", "previous_source"):
            path = getattr(self.args, name)
            raw = path.read_bytes()
            path.write_bytes(raw + b"\n")
            self.rejected()
            path.write_bytes(raw)
        link = self.out / "exports/hidden-link"
        link.symlink_to(self.en)
        self.rejected()
        link.unlink()
        self.args.method = "../hidden"
        self.rejected()

    def test_preflight_before_any_call(self):
        self.pair()
        link = self.directory / "hidden-link"
        link.symlink_to(self.zh)
        for key, value in (("source", link), ("previous_input", None), ("previous_source", self.en),
                           ("workers", 0), ("retry_failed", 5), ("audit", 1), ("out", link)):
            with self.subTest(key=key), patch.object(self.args, key, value):
                self.rejected()
        unsafe = self.directory / "assets"
        unsafe.mkdir()
        with patch.object(desk, "ROOT", unsafe):
            (unsafe / "desk.html").write_text("hidden-invalid")
            self.rejected()
        self.out.mkdir(exist_ok=True, mode=0o700)
        (self.out / "hidden-link").symlink_to(self.en)
        self.rejected()
        self.assertFalse(self.calls)

    def test_missing_stages_identified_without_new_execution(self):
        self.args.method = "fourth"
        self.args.coverage = self.args.audit = False
        self.process()
        self.args.offline = True
        with patch("inference._exec") as run:
            for method, audit, coverage, stage in (("folio", False, False, "folio"),
                                                   ("fourth", True, False, "audit"),
                                                   ("fourth", False, True, "coverage")):
                self.args.method, self.args.audit, self.args.coverage = method, audit, coverage
                with self.assertRaisesRegex(revise_chapter.WorkflowError, stage):
                    self.process()
            run.assert_not_called()
        self.assertFalse((self.out / "checks").exists())

    def test_interrupted_publication_reuses_results_and_refuses_foreign_output(self):
        self.args.audit = self.args.coverage = False
        first = self.process()
        page = self.out / first["review"]
        data = page.read_bytes()
        page.unlink()
        self.args.offline = True
        self.assertEqual(self.process()["new_calls"], 0)
        self.assertEqual(page.read_bytes(), data)
        page.unlink()
        page.symlink_to(self.en)
        self.rejected()
        self.assertEqual(self.en.read_bytes(), RAW)

    def test_changed_source_during_checks_prevents_publication(self):
        def mutate(*args):
            response = self.transcript(*args)
            if args[1].startswith(supplement.VERIFY):
                self.zh.write_text("Different.")
            return response

        with patch("inference._exec", mutate), self.assertRaises(revise_chapter.WorkflowError):
            self.process()
        self.assertFalse(list(self.out.rglob("proposed.txt")))
        self.assertFalse((self.out / "exports/folio-audit-coverage/review.html").exists())
        self.assertEqual(self.en.read_bytes(), RAW)

    def test_private_cli_diagnostics(self):
        self.process()
        cmd = [sys.executable, "-B", str(Path(__file__).with_name("revise_chapter.py")), *self.argv, "--offline"]
        env = dict(os.environ, LITERARY_CODEX_BIN=str(self.directory / "unavailable"))
        for extra in ([], ["--unknown-hidden"], ["--method", "hidden-other"], ["--out", str(self.en)]):
            result = subprocess.run(cmd + extra, env=env, text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode == 0, not extra)
            for hidden in ("hidden-", str(self.directory), "Traceback", ORIGINAL, SOURCE[0]):
                self.assertNotIn(hidden, result.stdout + result.stderr)
            if not extra:
                self.assertEqual(json.loads(result.stdout.splitlines()[-1])["new_calls"], 0)
