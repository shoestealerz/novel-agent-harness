"""Offline ablation using synthetic proofread transcripts and the real pipeline verifier."""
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

import bypass
import pipeline
from inference import run_model
from protocol import compact, digest, load, save
from test_pipeline import SECOND, USAGE, reply
from test_workshop import example


OPEN = dict(number=1, before="pushed open", after="opened")
WAIT = dict(number=2, before="Wait. Wait.", after="Wait here.")
RAIN = dict(number=3, before="Rain fell.", after="Rain was falling.")
NORMAL = ([OPEN, WAIT, RAIN], {1: (True, "推开"), 2: (False, ""), 3: (True, "")})
BLOCKED = (
    [dict(OPEN, before="Blue Gate", after="Blue Gates"), dict(WAIT, before="“Wait. Wait.”"),
     dict(RAIN, after="Rain\nfell.")],
    {1: (False, ""), 2: (True, "等")},
)


def snapshot(folder):
    return {p.relative_to(folder): (p.stat().st_mtime_ns, p.read_bytes())
            for p in folder.rglob("*") if p.is_file()}


class BypassTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.cli = []
        for key in ("cases", "chapters", "run", "out"):
            self.cli.extend(["--" + key, str(self.tmp / ("hidden-" + key))])
        self.args = bypass.parser().parse_args(self.cli)
        self.root = self.args.run
        self.out = self.args.out
        self.execute = self.enterContext(patch("inference._exec", side_effect=AssertionError("Unexpected inference")))

    def prepare(self, *specs):
        cases, chapters = [], []
        self.edits, self.decisions = {}, {}
        for n, (spans, choices) in enumerate(specs, 1):
            case, book, _ = example(n)
            case["english"] += ["“Wait. Wait.”", "Rain fell."]
            case.update(chinese=["夜深。", "他推开青门。", "“等。等。”", "雨落。", "天黑了。"], zh_focus=[2, 4])
            case["alignment"].update(last=4, last_cue="雨落")
            book.update(english=case["before"] + case["english"] + case["after"], chinese=case["chinese"])
            cases.append(case)
            chapters.append(book)
            key = digest(["narrative-1", case["id"]])[:20]
            self.edits[digest(["proofread-1", key])[:20]] = spans
            self.decisions[key] = choices
        save(self.args.cases, cases)
        save(self.args.chapters, chapters)
        options = pipeline.parser().parse_args([
            "--cases", str(self.args.cases), "--chapters", str(self.args.chapters),
            "--out", str(self.root), "--method", "proofread", "--workers", "1",
        ])
        with patch("inference._exec", self.transcript):
            self.proofs = pipeline.run(options, self.runner)
        self.log.truncate(0)
        self.log.seek(0)
        self.cases = cases
        self.drafts = load(self.root / "reprise/proposals.jsonl")
        self.assertEqual(self.drafts[0]["english"][0], SECOND)

    def runner(self, prompt, schema, out, **kwargs):
        self.phase = str(out.parent.parent.relative_to(self.root.resolve()))
        return run_model(prompt, schema, out, **kwargs)

    def transcript(self, args, prompt, schema, timeout):
        field, = json.loads(schema)["properties"]
        answers = []
        for card in json.loads(prompt.rsplit("\n", 1)[1]):
            key = card["id"]
            if self.phase == "proofread/edit":
                answers.append(dict(id=key, spans=self.edits[key]))
            elif self.phase == "proofread/check":
                decisions = []
                for item in reversed(card["proposals"]):
                    accept, cue = self.decisions[key][item["number"]]
                    decisions.append(dict(id=item["id"], number=item["number"], accept=accept, cue=cue))
                answers.append(dict(id=key, decisions=decisions))
            else:
                answers.append(reply(self.phase, card))
        events = [dict(type="thread.started"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=compact({field: answers}))),
                  dict(type="turn.completed", usage=USAGE)]
        return "\n".join(map(compact, events)).encode(), 0

    def tearDown(self):
        self.execute.assert_not_called()

    def rejected(self):
        with self.assertRaises(ValueError) as exc:
            bypass.run(self.args)
        self.assertNotIn("hidden-", self.log.getvalue() + str(exc.exception))

    def test_applied_plus_veto_and_unsupported_changes_without_source_claims(self):
        self.prepare(NORMAL, BLOCKED, ([], {}))
        result = bypass.run(self.args)
        self.assertEqual(result, dict(n=3, proposed=5, discarded=1, blocked=2, mechanical=3, applied=1,
                                      bypass_only=2, veto=1, missing_evidence=1, mechanical_passages=1,
                                      applied_passages=1, bypass_only_passages=1))
        rows = load(self.out / "proposals.jsonl")
        bindings = load(self.out / "bindings.jsonl")
        inputs = load(self.root / "proofread/inputs.jsonl")
        self.assertEqual(rows[0]["english"], ["He opened the Blue Gate.", "“Wait here.”", "Rain was falling."])
        self.assertEqual(rows[0]["changed"], 2)
        for i, (case, row, binding) in enumerate(zip(self.cases, rows, bindings, strict=True)):
            self.assertEqual(set(row), {"id", "input", "english", "status", "changed", "method"})
            self.assertEqual((row["id"], row["input"], row["method"]), (case["id"], digest(case), "bypass"))
            self.assertEqual(binding["source"], inputs[i]["source"])
            self.assertEqual(binding["proposal"], digest(row))
            self.assertEqual(binding["proofread"], digest(self.proofs[i]))
            self.assertEqual(binding["reprise"], digest(self.drafts[i]))
            for m, line in enumerate(self.proofs[i]["english"]):
                if line != self.drafts[i]["english"][m]:
                    self.assertEqual(line, row["english"][m])
        self.assertEqual(bindings[0]["bypass_only"], 2)
        self.assertEqual(bindings[1]["blocked"], 2)
        self.assertEqual(rows[1]["english"], self.drafts[1]["english"])
        self.assertEqual(rows[2]["english"], self.drafts[2]["english"])
        self.assertNotIn("cue", compact(bindings))
        self.assertNotIn("bypass", pipeline.METHODS)
        self.assertEqual(self.log.getvalue(), "")

    def test_skipped_source_and_unchanged_english(self):
        conflicts = [WAIT, dict(WAIT, after="Wait."), dict(RAIN, before="in")]
        self.prepare(([], {}), (conflicts, {}))
        self.assertFalse((self.root / "proofread/check").exists())
        result = bypass.run(self.args)
        self.assertEqual(result["mechanical"], 0)
        self.assertEqual(result["discarded"], 3)
        self.assertEqual([r["english"] for r in load(self.out / "proposals.jsonl")],
                         [r["english"] for r in self.drafts])

    def test_recheck_locks_and_quotation_boundaries_before_classifying(self):
        self.prepare(BLOCKED, (BLOCKED[0], {1: (True, "青门"), 2: (False, "")}))
        result = bypass.run(self.args)
        self.assertEqual((result["blocked"], result["mechanical"], result["veto"]), (4, 0, 0))
        self.assertEqual(result["missing_evidence"], 0)
        rows = load(self.out / "proposals.jsonl")
        for row in rows:
            self.assertEqual(row["english"], [SECOND, "“Wait. Wait.”", "Rain fell."])

    def test_inherited_single_word_lock_precedes_source_evidence(self):
        self.prepare(([dict(RAIN, after="Down came the rain.")], {3: (True, "")}))
        result = bypass.run(self.args)
        self.assertEqual((result["blocked"], result["missing_evidence"], result["bypass_only"]), (1, 0, 0))
        row, = load(self.out / "proposals.jsonl")
        self.assertEqual(row["english"], self.drafts[0]["english"])

    def test_nonlexical_and_out_of_focus_cues_are_missing_evidence(self):
        self.prepare(([OPEN, RAIN], {1: (True, "。"), 3: (True, "夜深")}))
        result = bypass.run(self.args)
        self.assertEqual((result["applied"], result["missing_evidence"], result["veto"]), (0, 2, 0))
        self.assertEqual(result["bypass_only_passages"], 1)

    def test_standalone_and_manifest_replays_are_immutable(self):
        self.prepare(NORMAL)
        before = snapshot(self.root)
        expected = bypass.run(self.args)
        first = snapshot(self.out)
        self.assertEqual(bypass.run(self.args), expected)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(snapshot(self.out), first)
        self.assertTrue(all(p.stat().st_mode & 0o077 == 0 for p in (self.out, *self.out.iterdir())))
        (self.root / "pipeline").rename(self.tmp / "saved")
        prior = snapshot(self.root)
        with patch.object(pipeline, "run", wraps=pipeline.run) as replay:
            self.assertEqual(bypass.run(self.args), expected)
            options, = replay.call_args.args
            self.assertTrue(options.offline)
            self.assertNotEqual(options.out, self.root)
            self.assertFalse(options.out.exists())
        self.assertFalse((self.root / "pipeline").exists())
        self.assertEqual(snapshot(self.root), prior)
        self.assertEqual(snapshot(self.out), first)

    def test_tampered_suggestions_decisions_and_receipts_without_manifest(self):
        self.prepare(NORMAL)
        (self.root / "pipeline").rename(self.tmp / "saved")
        for name, change in (
            ("proofread/spans.jsonl", lambda row: row["proposed"][1].update(text="Invented.")),
            ("proofread/decisions.jsonl", lambda row: row["decisions"][0].update(applied=False)),
            ("proofread/proposals.jsonl", lambda row: row["english"].__setitem__(1, "Corrupt.")),
            ("proofread/check/calls/0000/receipt.json", lambda row: row.update(request_sha256="0" * 64)),
            ("reprise/proposals.jsonl", lambda row: row.update(protected=[])),
        ):
            path = self.root / name
            original = path.read_bytes()
            record, = load(path)
            change(record)
            if "sha256" in record:
                record.pop("sha256")
                record["sha256"] = digest(record)
            path.write_text(compact(record) + "\n")
            before = snapshot(self.root)
            with self.subTest(name=name):
                self.rejected()
                self.assertFalse(self.out.exists())
                self.assertEqual(snapshot(self.root), before)
            path.write_bytes(original)
        (self.root / "proofread/edit/calls/0000/receipt.json").unlink()
        self.rejected()
        self.assertFalse(self.out.exists())

    def test_mismatched_edition_missing_stage_and_foreign_manifest(self):
        self.prepare(NORMAL)
        other = self.tmp / "other"
        book, = load(self.args.chapters)
        book["chinese"].append("后来。")
        save(other, [book])
        with patch.object(self.args, "chapters", other):
            self.rejected()
        receipt = self.root / "pipeline/proofread.json"
        original = receipt.read_bytes()
        receipt.write_text("{}\n")
        self.rejected()
        receipt.write_bytes(original)
        (self.root / "direct").rename(self.tmp / "saved")
        self.rejected()
        self.assertFalse(self.out.exists())

    def test_no_overwrite_on_altered_or_unsafe_output(self):
        self.prepare(NORMAL)
        for path in (self.tmp, self.root, self.root / "variant", self.root / "reprise"):
            with self.subTest(path=path), patch.object(self.args, "out", path):
                self.rejected()
        self.out.symlink_to(self.root)
        self.rejected()
        self.out.unlink()
        original = self.root / "proofread/spans.jsonl"
        stored = original.rename(self.tmp / "saved")
        original.symlink_to(stored)
        self.rejected()
        original.unlink()
        stored.rename(original)
        bypass.run(self.args)
        (self.out / "proposals.jsonl").write_bytes(b"hidden-altered")
        before = snapshot(self.out)
        self.rejected()
        self.assertEqual(snapshot(self.out), before)

    def test_matching_interrupted_output_resumes_without_replacing_existing_file(self):
        self.prepare(NORMAL)
        bypass.run(self.args)
        before = snapshot(self.out)
        path = self.out / "proposals.jsonl"
        path.unlink()
        bypass.run(self.args)
        self.assertEqual(path.read_bytes(), before[Path("proposals.jsonl")][1])
        self.assertEqual(snapshot(self.out)[Path("bindings.jsonl")], before[Path("bindings.jsonl")])
        path.unlink()
        (self.out / "bindings.jsonl").write_bytes(b"hidden-foreign")
        self.rejected()
        self.assertFalse(path.exists())

    def test_cli_only_reports_aggregates(self):
        self.prepare(NORMAL)
        cmd = [sys.executable, "-B", str(Path(__file__).with_name("bypass.py")), *self.cli]
        env = dict(os.environ, LITERARY_CODEX_BIN=str(self.tmp / "unavailable"))
        for extra in ([], ["--hidden-argument"], ["--run", str(self.tmp / "hidden-missing")]):
            completed = subprocess.run(cmd + extra, text=True, capture_output=True, env=env, timeout=30)
            self.assertEqual(completed.returncode == 0, not extra)
            for secret in ("hidden-", str(self.root), "Blue Gate", "Traceback", "推开"):
                self.assertNotIn(secret, completed.stderr + completed.stdout)
            if not extra:
                self.assertTrue(all(type(n) is int for n in json.loads(completed.stdout).values()))
