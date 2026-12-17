"""Offline end-to-end checks using synthetic CLI transcripts with real receipts."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import finish
import line
import precision
from inference import InferenceError
from protocol import load
import revise


class ChapterWorkflow(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.english = self.root / "english"
        self.chinese = self.root / "chinese"
        self.original = "\ufeff  Private dusk. \r\n\r\n\tLights.\n"
        self.english.write_bytes(self.original.encode())
        self.chinese.write_bytes("私密黄昏。\n灯火。".encode())
        self.out = self.root / "proposal"
        self.args = ["--input", str(self.english), "--source", str(self.chinese), "--out", str(self.out)]
        self.confidence = "clear"
        self.cue = "灯火"
        self.edits = ["Private evening.", "Lights."]
        self.calls = []
        self.fail_stage = None
        self.omit = False
        self.evidence = "灯火"
        self.polish = [{"number": 2, "replacement": "Lamps shone.", "cue": "灯火"}]
        self.repairs = [{"number": 2, "replacement": "The lamps burned.", "cue": "灯火"}]
        self.readings = []
        self.line_edits = [{"number": 2, "cue": "灯火", "replacement": "Lamplight."}]
        self.spans = [{"number": 1, "before": "evening", "after": "nightfall", "cue": "黄昏"}]
        self.repeat_spans = [{"number": 1, "before": "nightfall", "after": "twilight", "cue": "黄昏"}]
        self.third_spans = [{"number": 1, "before": "twilight", "after": "sunset", "cue": "黄昏"}]
        self.fourth_spans = [{"number": 1, "before": "sunset", "after": "dusk", "cue": "黄昏"}]
        self.choice = "take"
        self.enterContext(patch("inference._exec", self.transcript))

    def transcript(self, args, prompt, schema, timeout):
        data = json.loads(prompt.rsplit("\n", 1)[-1])
        fields = json.loads(schema)["properties"]
        stage = "finish" if prompt.startswith(finish.PROMPT) else next(iter(fields))
        if stage == "edits" and "other_reading" in data[0]:
            stage = "reconcile"
        if prompt.startswith(line.PROMPT):
            stage = "line"
        elif prompt.startswith(precision.PROMPT):
            stage = "precision"
        elif stage == "edits" and "spans" in fields["edits"]["items"]["properties"]:
            # Repeated passes share a prompt. Distinguish their immediate inputs.
            stage = {"Private nightfall.": "repeat", "Private twilight.": "third",
                     "Private sunset.": "fourth"}.get(data[0]["english"][0][1], "splice")
        elif stage == "edits" and "decisions" in fields["edits"]["items"]["properties"]:
            stage = "selective"
        self.calls.append(stage)
        if stage == self.fail_stage:
            raise InferenceError("Synthetic failure")
        if stage == "matches":
            answer = {"matches": [dict(
                id=card["id"], first=1, last=2, first_cue="私密", last_cue=self.cue,
                confidence=self.confidence, note="Private <script>boundary</script>",
            ) for card in data["focuses"]]}
        elif stage == "readings":
            answer = {"readings": [
                dict(id=card["id"], notes=[dict(cue=self.evidence, reading="灯光。")]) for card in data
            ]}
        elif stage == "line":
            answer = {"edits": [dict(id=card["id"], corrections=self.line_edits) for card in data]}
        elif stage in ("splice", "repeat", "third", "fourth", "precision"):
            spans = {"repeat": self.repeat_spans, "third": self.third_spans,
                     "fourth": self.fourth_spans}.get(stage, self.spans)
            answer = {"edits": [dict(id=card["id"], spans=spans) for card in data]}
        elif stage == "selective":
            self.readings.extend(data)
            answer = {"edits": [dict(id=card["id"], decisions=[
                dict(number=n, choice=self.choice, cue="灯火" if self.choice == "take" else "")
                for n, _ in card["alternatives"]]) for card in data]}
        elif stage == "reconcile":
            self.readings.extend(data)
            answer = {"edits": [dict(id=card["id"], corrections=self.repairs) for card in data]}
        elif stage == "finish":
            answer = {"edits": [dict(id=card["id"], corrections=self.polish) for card in data]}
        elif stage == "edits":
            properties = fields[stage]["items"]["properties"]
            if "changes" in properties:
                edit = {"changes": [{"number": 1, "replacement": self.edits[0]}]}
            elif "corrections" in properties:
                edit = {"corrections": [{"number": 2, "replacement": "Lamplight.", "cue": self.evidence}]}
            else:
                edit = {"english": self.edits}
            answer = {"edits": [] if self.omit else [dict(id=card["id"], **edit) for card in data]}
        elif stage == "reviews":
            answer = {"reviews": [dict(id=card["id"], status="complete", issues=[], note="Private") for card in data]}
        else:
            raise AssertionError("Unexpected stage")
        events = [
            dict(type="thread.started"), dict(type="turn.started"),
            dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(answer))),
            dict(type="turn.completed", usage=dict(input_tokens=10, cached_input_tokens=2,
                                                   output_tokens=4, reasoning_output_tokens=1)),
        ]
        return "\n".join(map(json.dumps, events)).encode(), 0

    def invoke(self, method="direct", *args, error=None):
        stream = io.StringIO()
        with patch.object(sys, "argv", ["revise.py", *self.args, "--method", method, *args]), \
                redirect_stdout(stream), redirect_stderr(stream):
            if error:
                with self.assertRaises(SystemExit) as exit:
                    revise.main()
                self.assertEqual(exit.exception.code, 2)
            else:
                revise.main()
        console = stream.getvalue()
        self.assertIn("remotely", console)
        self.assertNotIn("Private", console)
        self.assertNotIn("私密", console)
        if error:
            self.assertIn(error, console)
        return console

    def test_methods_and_later_audit_reuse_receipts(self):
        for method in ("direct", "voice", "source", "economy", "synthesis"):
            with self.subTest(method=method):
                folder = self.out / method
                self.args[-1] = str(folder)
                self.calls.clear()
                self.invoke(method)
                requested = ["matches"] + ["edits"] * (3 if method == "synthesis" else 1)
                self.assertEqual(self.calls, requested)
                proposed = folder / "proposed.txt"
                self.assertEqual(proposed.read_bytes(), self.original.replace("dusk", "evening").encode())
                self.assertEqual(self.english.read_bytes(), self.original.encode())
                self.assertIn("Private <mark>evening</mark>.", (folder / "comparison.html").read_text())
                self.assertEqual(load(folder / "continuity/summary.json")[0]["clear"], 1)
                self.assertEqual(load(folder / "summary.json")[0]["method"], method)
                self.assertFalse((folder / "audit").exists())
                self.invoke(method, "--audit", "--workers", "1")
                self.assertEqual(self.calls, requested + ["reviews"])
                self.assertEqual(load(folder / "audit/summary.json")[0]["complete"], 1)
                self.assertTrue(all(not p.stat().st_mode & 0o077 for p in folder.rglob("*")))

    def test_restore_uses_validated_economy_draft_and_replays_both_stages(self):
        self.invoke("restore")
        draft, = load(self.out / "economy/proposals.jsonl")
        restored, = load(self.out / "restore/proposals.jsonl")
        self.assertEqual(draft["english"], self.edits)
        self.assertEqual(restored["english"], [draft["english"][0], "Lamplight."])
        self.assertEqual(restored["evidence"], [{"paragraph": 2, "cue": "灯火"}])
        self.assertIn(b"Lamplight.", (self.out / "proposed.txt").read_bytes())
        self.invoke("restore", "--audit")
        self.assertEqual(self.calls, ["matches", "edits", "edits", "reviews"])

    def test_anchored_unverified_cue_retains_economy(self):
        self.evidence = "不相关"
        self.invoke("anchored")
        self.assertEqual(self.calls, ["matches", "edits", "edits"])
        self.assertEqual(load(self.out / "review.json")[0]["withheld"], 1)
        withheld, = load(self.out / "withheld.jsonl")
        self.assertEqual(withheld["reason"], "unsupported_cue")
        self.assertNotIn("stage", withheld)
        self.assertNotIn("withheld_by_stage", load(self.out / "review.json")[0])
        self.assertEqual((self.out / "proposed.txt").read_bytes(), self.original.replace("dusk", "evening").encode())
        self.assertEqual(load(self.out / "terminology/summary.json")[0]["passages"], 1)
        self.invoke("anchored", "--audit")
        self.assertEqual(self.calls, ["matches", "edits", "edits", "reviews"])

    def test_anchored_valid_cue_applies(self):
        self.invoke("anchored")
        self.assertIn(b"Lamplight.", (self.out / "proposed.txt").read_bytes())
        self.assertEqual(load(self.out / "review.json")[0]["withheld"], 0)

    def test_finish_preserves_each_withheld_suggestion_for_the_same_paragraph(self):
        self.evidence = "无据"
        self.polish[0]["replacement"] = "“Lights!”"
        self.invoke("finish")
        self.assertEqual(self.calls, ["matches", "edits", "edits", "finish"])
        queue = load(self.out / "withheld.jsonl")
        self.assertEqual([r["stage"] for r in queue], ["anchored", "finish"])
        self.assertEqual([r["paragraph"] for r in queue], [2, 2])
        self.assertEqual(queue[0]["reason"], "unsupported_cue")
        self.assertTrue(queue[1]["quotation_change"])
        for row in queue:
            stage = row["stage"]
            proposal, = load(self.out / stage / "proposals.jsonl")
            self.assertEqual(row, dict(proposal["withheld"][0], stage=stage))
        report, = load(self.out / "review.json")
        self.assertEqual(report["withheld"], 2)
        self.assertEqual(report["withheld_by_stage"], {"economy": 0, "anchored": 1, "finish": 1})
        self.assertEqual((self.out / "proposed.txt").read_bytes(), self.original.replace("dusk", "evening").encode())
        self.invoke("finish", "--audit")
        self.assertEqual(self.calls, ["matches", "edits", "edits", "finish", "reviews"])
        self.assertEqual(load(self.out / "withheld.jsonl"), queue)

    def test_finish_retries_only_the_final_stage(self):
        self.fail_stage = "finish"
        self.invoke("finish", error="--retry-failed")
        self.assertFalse((self.out / "proposed.txt").exists())
        self.fail_stage = None
        self.invoke("finish", "--retry-failed", "1")
        self.invoke("finish", "--retry-failed", "1")
        self.assertEqual(self.calls, ["matches", "edits", "edits", "finish", "finish"])
        self.assertEqual(load(self.out / "anchored/proposals.jsonl")[0]["english"][1], "Lamplight.")
        self.assertEqual(load(self.out / "finish/usage.json")[0]["failed_attempts"], 1)
        self.assertIn(b"Lamps shone.", (self.out / "proposed.txt").read_bytes())
        self.assertEqual((self.out / "withheld.jsonl").read_bytes(), b"")

    def test_finish_can_keep_an_earlier_change_and_apply_a_sibling(self):
        self.polish = [
            {"number": 1, "replacement": "Evening fell.", "cue": "黄昏"},
            {"number": 2, "replacement": "Darkness.", "cue": "无据"},
        ]
        self.invoke("finish")
        final, = load(self.out / "finish/proposals.jsonl")
        self.assertEqual(final["english"], ["Evening fell.", "Lamplight."])
        withheld, = load(self.out / "withheld.jsonl")
        self.assertEqual(withheld["stage"], "finish")
        self.assertTrue(withheld["unsupported"])

    def test_reconcile_routes_two_readings_and_limits_effort_to_finish(self):
        self.invoke("reconcile", "--effort", "medium", "--finish-effort", "xhigh", "--audit")
        self.assertEqual(self.calls, ["matches", "edits", "edits", "finish", "edits", "reconcile", "reviews"])
        self.assertEqual(self.readings[0]["english"][1], [2, "Lamps shone."])
        self.assertEqual(self.readings[0]["other_reading"], self.edits)
        self.assertIn("The lamps burned.", (self.out / "proposed.txt").read_text())
        self.assertEqual(load(self.out / "run.json")[0]["finish_effort"], "xhigh")
        for name in ("alignment", "economy", "anchored", "finish", "direct", "reconcile", "audit/screen"):
            expected = "xhigh" if name == "finish" else "medium"
            self.assertEqual(load(self.out / name / "plan.json")[0]["effort"], expected)
            self.assertEqual(load(self.out / name / "calls/0000/receipt.json")[0]["effort"], expected)

    def test_finish_effort_is_explicit_and_immutable(self):
        self.invoke("direct", "--finish-effort", "high", error="requires finish")
        self.assertFalse(self.calls)
        self.invoke("finish", "--finish-effort", "max")
        self.assertEqual(load(self.out / "finish/plan.json")[0]["effort"], "max")
        self.assertEqual(load(self.out / "anchored/plan.json")[0]["effort"], "high")
        self.invoke("finish", error="settings changed")
        self.invoke("finish", "--finish-effort", "high", error="settings changed")
        self.invoke("finish", "--finish-effort", "max")
        self.assertEqual(self.calls, ["matches", "edits", "edits", "finish"])

    def test_reconcile_queues_withheld_changes_and_adds_audit_separately(self):
        self.evidence = "无据"
        self.polish[0]["replacement"] = "“Lights!”"
        self.repairs[0]["cue"] = "无据"
        self.invoke("reconcile")
        self.assertNotIn("finish_effort", load(self.out / "run.json")[0])
        queue = load(self.out / "withheld.jsonl")
        self.assertEqual([row["stage"] for row in queue], ["anchored", "finish", "reconcile"])
        self.assertEqual(load(self.out / "review.json")[0]["withheld_by_stage"],
                         {"economy": 0, "anchored": 1, "finish": 1, "direct": 0, "reconcile": 1})
        first = self.out / "concerns.html"
        original = first.read_bytes()
        self.assertIn(b"Source audit unavailable", original)
        self.assertIn(b"Reconcile pass", original)
        self.invoke("reconcile", "--audit")
        second = self.out / "concerns-audited.html"
        audited = second.read_bytes()
        self.assertNotIn(b"Source audit unavailable", audited)
        self.invoke("reconcile", "--audit")
        self.invoke("reconcile")
        self.assertEqual(self.calls, ["matches", "edits", "edits", "finish", "edits", "reconcile", "reviews"])
        self.assertEqual(first.read_bytes(), original)
        self.assertEqual(second.read_bytes(), audited)

    def test_interrupted_audit_and_pre_report_replay(self):
        self.invoke()
        first = self.out / "concerns.html"
        first.unlink()  # Older runs predate automatic reports.
        self.invoke()
        original = first.read_bytes()
        self.fail_stage = "reviews"
        self.invoke("direct", "--audit", error="--retry-failed")
        self.invoke()
        self.assertIn("Source audit incomplete", (self.out / "concerns-incomplete.html").read_text())
        self.fail_stage = None
        self.invoke("direct", "--audit", "--retry-failed", "1")
        self.assertTrue((self.out / "concerns-audited.html").is_file())
        self.assertEqual(first.read_bytes(), original)
        self.assertEqual(self.calls, ["matches", "edits", "reviews", "reviews"])

    def test_direct_draft_effort_replay_and_audit(self):
        for method, stages, expected in [
            ("line", ["line"], ["Private evening.", "Lamplight."]),
            ("splice", ["splice"], ["Private nightfall.", "Lights."]),
            ("selective", ["line", "selective"], ["Private evening.", "Lamplight."]),
        ]:
            with self.subTest(method=method):
                folder = self.out / method
                self.args[-1] = str(folder)
                self.calls.clear()
                console = self.invoke(method, "--direct-effort", "xhigh")
                self.assertEqual(console.count('"stage":"direct"'), 1)
                self.assertEqual(self.calls, ["matches", "edits", *stages])
                self.assertEqual(load(folder / "run.json")[0]["direct_effort"], "xhigh")
                self.assertEqual(load(folder / method / "proposals.jsonl")[0]["english"], expected)
                self.invoke(method, "--direct-effort", "xhigh", "--audit")
                self.invoke(method, "--direct-effort", "xhigh", "--audit")
                self.assertEqual(self.calls, ["matches", "edits", *stages, "reviews"])
                for name in ("alignment", "direct", *stages, "audit/screen"):
                    level = "xhigh" if name == "direct" else "high"
                    self.assertEqual(load(folder / name / "plan.json")[0]["effort"], level)
                    self.assertEqual(load(folder / name / "calls/0000/receipt.json")[0]["effort"], level)
        self.assertEqual(self.readings[0]["english"], [[1, "Private evening."], [2, "Lights."]])
        self.assertEqual(self.readings[0]["alternatives"], [[2, "Lamplight."]])

    def test_direct_effort_rejects_unrelated_and_changed_settings(self):
        for method in ("direct", "reconcile", "finish", "scene"):
            self.invoke(method, "--direct-effort", "xhigh", error="--direct-effort requires")
        self.invoke("line", "--finish-effort", "max", error="--finish-effort requires")
        self.assertFalse(self.calls)
        self.invoke("line", "--direct-effort", "high")
        self.invoke("line", error="settings changed")
        self.invoke("line", "--direct-effort", "xhigh", error="settings changed")
        self.assertEqual(self.calls, ["matches", "edits", "line"])

    def test_selective_collects_both_stages_and_skips_identical_passages(self):
        self.line_edits.append(dict(number=1, cue="无据", replacement="Evening fell."))
        self.choice = "uncertain"
        self.invoke("selective")
        self.assertNotIn("direct_effort", load(self.out / "run.json")[0])
        queue = load(self.out / "withheld.jsonl")
        self.assertEqual([(r["stage"], r["paragraph"]) for r in queue], [("line", 1), ("selective", 2)])
        self.assertTrue(queue[0]["unsupported"])
        self.assertEqual(queue[1]["reason"], "uncertain")
        self.assertEqual(load(self.out / "review.json")[0]["withheld_by_stage"],
                         {"direct": 0, "line": 1, "selective": 1})
        self.assertEqual(load(self.out / "selective/proposals.jsonl")[0]["english"], self.edits)
        self.args[-1] = str(self.root / "same")
        self.calls.clear()
        self.line_edits = []
        self.invoke("selective")
        self.invoke("selective")
        self.assertEqual(self.calls, ["matches", "edits", "line"])
        self.assertEqual(load(self.root / "same/selective/usage.json")[0]["calls"], 0)

    def test_splice_evidence_failure_preserves_fragment_and_direct_text(self):
        self.spans[0]["cue"] = "无据"
        self.invoke("splice")
        withheld, = load(self.out / "withheld.jsonl")
        self.assertEqual((withheld["stage"], withheld["before"], withheld["suggestion"]),
                         ("splice", "evening", "nightfall"))
        self.assertEqual(load(self.out / "splice/proposals.jsonl")[0]["english"], self.edits)

    def test_explicit_retry_after_direct_does_not_rerun_prerequisites(self):
        for method in ("line", "splice", "selective"):
            with self.subTest(method=method):
                folder = self.out / method
                self.args[-1] = str(folder)
                self.calls.clear()
                self.fail_stage = method
                self.invoke(method, error="--retry-failed")
                self.assertFalse((folder / "proposed.txt").exists())
                self.fail_stage = None
                self.invoke(method, "--retry-failed", "1")
                self.assertEqual(self.calls.count("edits"), 1)
                self.assertEqual(self.calls.count(method), 2)
                if method == "selective":
                    self.assertEqual(self.calls.count("line"), 1)
                self.assertTrue((folder / "proposed.txt").is_file())

    def test_refine_applies_phrases_to_line_and_isolates_efforts(self):
        flags = ("--direct-effort", "xhigh", "--refine-effort", "medium")
        self.invoke("refine", *flags)
        run, = load(self.out / "run.json")
        self.assertEqual((run["direct_effort"], run["effort"], run["refine_effort"]), ("xhigh", "high", "medium"))
        self.assertEqual(load(self.out / "direct/proposals.jsonl")[0]["english"], self.edits)
        self.assertEqual(load(self.out / "line/proposals.jsonl")[0]["english"], ["Private evening.", "Lamplight."])
        final, = load(self.out / "refine/proposals.jsonl")
        self.assertEqual(final["method"], "refine")
        self.assertEqual(final["english"], ["Private nightfall.", "Lamplight."])
        self.assertEqual((self.out / "proposed.txt").read_bytes(), "\ufeff  Private nightfall. \r\n\r\n\tLamplight.\n".encode())
        self.invoke("refine", *flags, "--audit")
        self.invoke("refine", *flags, "--audit")
        self.assertEqual(self.calls, ["matches", "edits", "line", "splice", "reviews"])
        levels = {"alignment": "high", "direct": "xhigh", "line": "high", "refine": "medium", "audit/screen": "high"}
        for name, level in levels.items():
            self.assertEqual(load(self.out / name / "plan.json")[0]["effort"], level)
            self.assertEqual(load(self.out / name / "calls/0000/receipt.json")[0]["effort"], level)

    def test_refine_default_and_prior_settings_stay_immutable(self):
        for method in ("line", "splice", "selective", "finish", "direct"):
            self.invoke(method, "--refine-effort", "high", error="--refine-effort requires")
        self.invoke("refine", "--finish-effort", "max", error="--finish-effort requires")
        self.assertFalse(self.calls)
        self.invoke("refine", "--effort", "medium")
        manifest, = load(self.out / "run.json")
        self.assertNotIn("refine_effort", manifest)
        self.assertNotIn("direct_effort", manifest)
        for stage in ("direct", "line", "refine"):
            self.assertEqual(load(self.out / stage / "plan.json")[0]["effort"], "medium")
        self.invoke("refine", "--effort", "medium", "--refine-effort", "medium", error="settings changed")
        self.invoke("refine", "--effort", "medium", "--direct-effort", "high", error="settings changed")
        self.assertEqual(self.calls, ["matches", "edits", "line", "splice"])

    def test_refine_retry_keeps_earlier_passes_and_both_withheld_suggestions(self):
        self.line_edits[0]["cue"] = "无据"
        self.spans[0]["cue"] = "无据"
        self.fail_stage = "splice"  # refine uses the splice request verbatim
        self.invoke("refine", "--refine-effort", "xhigh", error="--retry-failed")
        self.assertFalse((self.out / "proposed.txt").exists())
        self.fail_stage = None
        self.invoke("refine", error="settings changed")
        self.invoke("refine", "--refine-effort", "xhigh", "--retry-failed", "1")
        self.assertEqual(self.calls, ["matches", "edits", "line", "splice", "splice"])
        self.assertEqual(load(self.out / "refine/usage.json")[0]["failed_attempts"], 1)
        self.assertEqual(load(self.out / "refine/proposals.jsonl")[0]["english"], self.edits)
        queue = load(self.out / "withheld.jsonl")
        self.assertEqual([(r["stage"], r["paragraph"]) for r in queue], [("line", 2), ("refine", 1)])
        self.assertEqual(queue[1]["before"], "evening")
        self.assertEqual(load(self.out / "review.json")[0]["withheld_by_stage"],
                         {"direct": 0, "line": 1, "refine": 1})

    def test_invalid_line_stops_before_refinement(self):
        self.line_edits[0]["number"] = 99
        self.invoke("refine", error="line/review.html")
        self.assertEqual(self.calls, ["matches", "edits", "line"])
        self.assertFalse((self.out / "refine").exists())

    def test_repeat_reuses_refined_lines_and_base_effort(self):
        flags = ("--direct-effort", "xhigh", "--refine-effort", "medium")
        console = self.invoke("repeat", *flags)
        stages = {"alignment": "high", "direct": "xhigh", "line": "high", "refine": "medium", "repeat": "high"}
        for name, effort in stages.items():
            self.assertEqual(console.count(f'"stage":"{name}"'), 1)
            self.assertEqual(load(self.out / name / "plan.json")[0]["effort"], effort)
            self.assertEqual(load(self.out / name / "calls/0000/receipt.json")[0]["effort"], effort)
        self.assertEqual(load(self.out / "refine/proposals.jsonl")[0]["english"], ["Private nightfall.", "Lamplight."])
        final, = load(self.out / "repeat/proposals.jsonl")
        self.assertEqual(final["method"], "repeat")
        self.assertEqual(final["english"], ["Private twilight.", "Lamplight."])
        self.invoke("repeat", "--direct-effort", "xhigh", error="settings changed")
        self.invoke("repeat", *flags, "--audit")
        self.invoke("repeat", *flags, "--audit")
        self.assertEqual(self.calls, ["matches", "edits", "line", "splice", "repeat", "reviews"])

    def test_repeat_retry_preserves_stage_history_and_withheld_suggestions(self):
        self.line_edits[0]["cue"] = "无据"
        self.spans.append(dict(number=2, before="Lights", after="Lamps", cue="无据"))
        self.repeat_spans[0]["cue"] = "无据"
        self.fail_stage = "repeat"
        self.invoke("repeat", error="--retry-failed")
        self.assertFalse((self.out / "proposed.txt").exists())
        self.fail_stage = None
        self.invoke("repeat", "--retry-failed", "1")
        self.invoke("repeat", "--retry-failed", "1")
        self.assertEqual(self.calls, ["matches", "edits", "line", "splice", "repeat", "repeat"])
        self.assertEqual(load(self.out / "repeat/usage.json")[0]["failed_attempts"], 1)
        self.assertEqual(load(self.out / "repeat/proposals.jsonl")[0]["english"], ["Private nightfall.", "Lights."])
        queue = load(self.out / "withheld.jsonl")
        self.assertEqual([(r["stage"], r["paragraph"]) for r in queue],
                         [("line", 2), ("refine", 2), ("repeat", 1)])
        self.assertEqual(load(self.out / "review.json")[0]["withheld_by_stage"],
                         {"direct": 0, "line": 1, "refine": 1, "repeat": 1})

    def test_late_phrase_passes_use_preceding_text_and_base_effort(self):
        flags = ("--direct-effort", "medium", "--refine-effort", "xhigh")
        for method, stages, wording in [
            ("third", ["repeat", "third"], "Private sunset."),
            ("fourth", ["repeat", "third", "fourth"], "Private dusk."),
        ]:
            with self.subTest(method=method):
                root = self.out / method
                self.args[-1] = str(root)
                self.calls.clear()
                self.invoke(method, *flags)
                self.invoke(method, *flags, "--audit")
                self.invoke(method, *flags, "--audit")
                self.assertEqual(self.calls, ["matches", "edits", "line", "splice", *stages, "reviews"])
                self.assertEqual(load(root / method / "proposals.jsonl")[0]["english"], [wording, "Lamplight."])
                for name in ("alignment", "direct", "line", "refine", *stages, "audit/screen"):
                    expected = {"direct": "medium", "refine": "xhigh"}.get(name, "high")
                    self.assertEqual(load(root / name / "calls/0000/receipt.json")[0]["effort"], expected)

    def test_fourth_retry_and_withheld_fragments(self):
        self.third_spans.append(dict(number=2, before="Lamplight", after="Lamp", cue="无据"))
        self.fourth_spans[0]["cue"] = "无据"
        self.fail_stage = "fourth"
        self.invoke("fourth", error="--retry-failed")
        self.assertFalse((self.out / "proposed.txt").exists())
        self.fail_stage = None
        self.invoke("fourth", "--retry-failed", "1")
        self.invoke("fourth", "--retry-failed", "1")
        self.assertEqual(self.calls, ["matches", "edits", "line", "splice", "repeat", "third", "fourth", "fourth"])
        self.assertEqual(load(self.out / "fourth/usage.json")[0]["failed_attempts"], 1)
        self.assertEqual([r["stage"] for r in load(self.out / "withheld.jsonl")], ["third", "fourth"])
        self.assertIn("Private sunset.", (self.out / "proposed.txt").read_text())

    def test_invalid_third_paragraph_prevents_fourth(self):
        self.third_spans[0]["number"] = 9
        self.invoke("fourth", error="third/review.html")
        self.assertFalse((self.out / "fourth").exists())
        self.assertFalse((self.out / "proposed.txt").exists())

    def test_precision_uses_line_and_requires_lexical_evidence(self):
        self.invoke("precision", "--refine-effort", "xhigh", error="--refine-effort requires")
        self.assertFalse(self.calls)
        self.spans[0]["cue"] = "。"
        flags = ("--direct-effort", "xhigh")
        self.invoke("precision", *flags)
        self.invoke("precision", *flags)
        self.assertEqual(self.calls, ["matches", "edits", "line", "precision"])
        self.assertEqual(load(self.out / "direct/plan.json")[0]["effort"], "xhigh")
        self.assertEqual(load(self.out / "precision/plan.json")[0]["effort"], "high")
        self.assertFalse((self.out / "refine").exists())
        self.assertEqual(load(self.out / "precision/proposals.jsonl")[0]["english"], ["Private evening.", "Lamplight."])
        item, = load(self.out / "withheld.jsonl")
        self.assertEqual((item["stage"], item["reason"], item["cue"]), ("precision", "unsupported_cue", "。"))

    def test_precision_retry_reuses_line(self):
        self.fail_stage = "precision"
        self.invoke("precision", error="--retry-failed")
        self.fail_stage = None
        self.invoke("precision", "--retry-failed", "1")
        self.assertEqual(self.calls, ["matches", "edits", "line", "precision", "precision"])
        self.assertEqual(load(self.out / "precision/proposals.jsonl")[0]["english"], ["Private nightfall.", "Lamplight."])

    def test_scene_retry_reuses_interpretation(self):
        self.fail_stage = "edits"
        self.invoke("scene", error="--retry-failed")
        notes, = load(self.out / "scene/interpret/notes.jsonl")
        self.assertEqual(notes["notes"][0]["cue"], "灯火")
        self.fail_stage = None
        self.invoke("scene", "--retry-failed", "1")
        self.invoke("scene", "--retry-failed", "1")
        self.assertEqual(self.calls, ["matches", "readings", "edits", "edits"])
        self.assertEqual(load(self.out / "scene/edit/usage.json")[0]["failed_attempts"], 1)
        self.assertEqual(load(self.out / "scene/proposals.jsonl")[0]["english"], self.edits)

    def test_unsupported_cues_stop_before_export(self):
        self.evidence = "无据"
        for method, error, expected in [("scene", "scene/interpret", ["matches", "readings"]),
                                        ("restore", "restore/review.html", ["matches", "edits", "edits"])]:
            with self.subTest(method=method):
                folder = self.out / method
                self.args[-1] = str(folder)
                self.calls.clear()
                self.invoke(method, error=error)
                self.assertEqual(self.calls, expected)
                self.assertFalse((folder / "proposed.txt").exists())

    def test_uncertain_or_unsupported_alignment_stops_before_edit(self):
        for confidence, cue in [("uncertain", "灯火"), ("clear", "wrong cue")]:
            with self.subTest(confidence=confidence):
                self.confidence, self.cue = confidence, cue
                folder = self.out / confidence
                self.args[-1] = str(folder)
                self.calls.clear()
                self.invoke(error="alignment/review.html")
                self.assertEqual(self.calls, ["matches"])
                page = (folder / "alignment/review.html").read_text()
                self.assertIn("Private dusk.", page)
                self.assertIn("私密黄昏", page)
                self.assertNotIn("<script>", page)
                self.assertTrue((folder / "alignment/response.json").exists())
                self.assertFalse((folder / "proposed.txt").exists())

    def test_partial_alignment_and_continuity_warning(self):
        self.confidence = "partial"
        self.edits[1] = "“Lights."
        self.invoke()
        summary = load(self.out / "summary.json")[0]
        self.assertEqual(summary["partial_alignments"], 1)
        self.assertEqual(summary["continuity"]["flags"]["quote_balance"], 1)
        self.assertIn("“Lights.", (self.out / "proposed.txt").read_text())

    def test_invalid_draft_stops_synthesis_and_preserves_review(self):
        self.edits = ["One paragraph."]
        self.invoke("synthesis", error="voice/review.html")
        self.assertEqual(self.calls, ["matches", "edits"])
        self.assertIn("Incomplete revision", (self.out / "voice/review.html").read_text())
        self.assertEqual(load(self.out / "voice/proposals.jsonl")[0]["status"], "invalid")
        self.assertFalse((self.out / "proposed.txt").exists())

    def test_malformed_coverage_cannot_be_retried_as_a_transport_failure(self):
        self.omit = True
        self.invoke(error="Editor response IDs")
        self.invoke("direct", "--retry-failed", "1", error="Editor response IDs")
        self.assertEqual(self.calls, ["matches", "edits"])
        self.assertTrue((self.out / "direct/calls/0000/receipt.json").exists())
        self.assertFalse((self.out / "proposed.txt").exists())

    def test_explicit_retry_and_copy_recovery(self):
        self.fail_stage = "edits"
        self.invoke(error="--retry-failed")
        self.fail_stage = None
        self.invoke(error="--retry-failed")
        self.assertEqual(self.calls, ["matches", "edits"])
        self.invoke("direct", "--retry-failed", "1")
        self.assertEqual(self.calls, ["matches", "edits", "edits"])
        self.assertTrue((self.out / "direct/calls/0000-retry-1/receipt.json").exists())
        (self.out / "comparison.html").unlink()
        self.invoke("direct", "--retry-failed", "1")
        self.assertTrue((self.out / "comparison.html").exists())
        self.assertEqual(len(self.calls), 3)

    def test_resume_refuses_changed_inputs_copies_and_missing_receipts(self):
        self.invoke()
        self.invoke("source", error="settings changed")
        self.english.write_bytes(self.original.replace("\t", " ").encode())
        self.invoke(error="settings changed")
        self.english.write_bytes(self.original.encode())
        copy = self.out / "proposed.txt"
        copy.write_bytes(b"User edit")
        self.invoke(error="review copy differs")
        self.assertEqual(copy.read_bytes(), b"User edit")
        (self.out / "direct/calls/0000/receipt.json").unlink()
        self.invoke(error="Model stage stopped")
        self.assertEqual(self.calls, ["matches", "edits"])

    def test_unsafe_directory_before_model_work(self):
        self.out.mkdir(mode=0o700)
        (self.out / "foreign").touch()
        self.invoke(error="empty --out")
        (self.out / "foreign").unlink()
        self.out.chmod(0o755)
        self.invoke(error="private output")
        self.assertFalse(self.calls)


if __name__ == "__main__":
    unittest.main()
