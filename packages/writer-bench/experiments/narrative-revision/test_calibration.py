"""Synthetic WMT panels with the original scorer, auditor and local receipt writer."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import bootstrap
import calibration
import evaluate
import fidelity
import mqm
from protocol import compact, load, save


def transcript(args, prompt, schema, timeout):
    cards = json.loads(prompt.splitlines()[-1])
    second = args[args.index("-m") + 1] == "gpt-6.2-astra"
    rows = []
    for card in reversed(cards):
        if "a" in card:
            n = int(card["a"][0].split()[-1])
            want = "other" if n == 3 or second and n == 7 else "preferred"
            side = "A" if card["a"][0].startswith(want) else "B"
            choice = {4: "tie", 5: "abstain", 6: "A"}.get(n, side)
            rows.append(dict(id=card["id"], choice=choice, reason="private-rationale"))
        elif "revision" in card:
            n = int(card["revision"][0].split()[-1])
            issues = []
            if "positive" in card["revision"][0] and n in (1, 20):
                issue = dict(kind="introduced", category="agency", severity="material", zh="雨",
                             en="other", note="private-issue")
                issues.append(issue)
                if n == 1:
                    issues.append(issue | dict(severity="critical", zh="山"))
            rows.append(dict(id=card["id"], status="uncertain" if n == 3 else "complete",
                             issues=issues, note="private-screen"))
        else:
            side = "A" if card["A"][0].startswith("other") else "B"
            rows.append(dict(id=card["id"], faulty=side, severity="material",
                             zh=card["cue"], en="other", note="private-check"))
    answer = {"votes" if "a" in cards[0] else "reviews": rows}
    events = [{"type": "thread.started"}, {"type": "turn.started"},
              {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
              {"type": "turn.completed", "usage": dict(input_tokens=6, output_tokens=4,
                                                       cached_input_tokens=1, reasoning_output_tokens=2)}]
    return "\n".join(map(compact, events)).encode(), 0


def panels(root):
    source = []
    for panel in ("positive", "negative"):
        for i in range(1, 30):
            for rater in "abc":
                base = [f"{panel}-{i:02}", 1, 1, rater, f"山雨{i}。"]
                source.append(["a", *base, f"preferred {panel} {i}", "No-error", "no-error"])
                if panel == "positive":
                    source.append(["b", *base, f"<v>other</v> {panel} {i}", "Accuracy/Mistranslation", "Major"])
                    if i > 16:
                        source.append(["b", *base, f"other {panel} {i}", "Style/Awkward", "Minor"])
                else:
                    source.append(["b", *base, f"other {panel} {i}", "No-error", "no-error"])
    data = mqm.read(source, [])
    for name, panel in zip(("positive", "negative"), mqm.panels(data), strict=True):
        folder = root / name
        mqm.write(data, panel, folder)
        cases = load(folder / "cases.jsonl")
        contrast = load(folder / "contrast/proposals.jsonl")
        reference = load(folder / "reference/proposals.jsonl")
        args = SimpleNamespace(rubric="fidelity", effort="high", workers=1, batch=5, abstain_invalid_batch=True)
        for suffix, model in (("", "gpt-6.3-astra"), ("-reviewer", "gpt-6.2-astra")):
            args.model = model
            args.out = root / (name + suffix) / "fidelity-contrast-reference"
            save(args.out / "seed.json", [{"seed": "hidden-" + name + suffix}])
            evaluate.review(args, cases, contrast, reference)
        args.out = folder / "audit-contrast"
        args.model = "gpt-6.3-astra"
        rows, summary = fidelity.process(cases, contrast, args)
        save(args.out / "audit.jsonl", rows)
        save(args.out / "summary.json", [summary])


class CalibrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(TemporaryDirectory()))
        with patch("inference._exec", transcript), redirect_stdout(StringIO()):
            panels(cls.root)

    def test_cli_reconstructs_all_groups_without_private_data(self):
        result = subprocess.run([sys.executable, "-B", Path(__file__).with_name("calibration.py"),
                                 "--root", self.root], check=True, capture_output=True, text=True)
        self.assertEqual(result.stderr, "")
        for hidden in ("private-", "hidden-", str(self.root), "山雨", "preferred"):
            self.assertNotIn(hidden, result.stdout)
        groups = json.loads(result.stdout)
        self.assertEqual(set(groups), {"positive", "positive_unflagged", "negative"})
        for name, n, issues, passages in [("positive", 29, 3, 2), ("positive_unflagged", 16, 2, 1),
                                         ("negative", 29, 0, 0)]:
            group = groups[name]
            self.assertEqual(group["n"], n)
            self.assertEqual(group["primary"], dict(reference=n - 4, contrast=1, tie=1, disagreement=1, abstain=1))
            self.assertEqual(group["reviewer"], dict(reference=n - 5, contrast=2, tie=1, disagreement=1, abstain=1))
            self.assertEqual(group["both_reference"], n - 5)
            self.assertEqual(group["audit"], dict(confirmed_material_introduced=issues,
                                                  passages_material_introduced=passages, unresolved=1))

    def reject(self, relative, change):
        path = self.root / relative
        original = path.read_bytes()
        try:
            rows = [json.loads(line) for line in original.splitlines()]
            change(rows)
            path.write_text("".join(compact(row) + "\n" for row in rows))
            with self.subTest(relative=relative), self.assertRaisesRegex(ValueError, "^Invalid private calibration"):
                calibration.report(self.root)
        finally:
            path.write_bytes(original)

    def test_labels_and_proposals(self):
        self.reject("positive/key.jsonl", lambda rows: rows.pop())
        self.reject("positive/key.jsonl", lambda rows: rows[0].update(fluency_or_style=True))
        self.reject("positive/key.jsonl", lambda rows: rows[0]["major"][0].clear())
        self.reject("negative/key.jsonl", lambda rows: rows[0].update(fluency_or_style=0))
        self.reject("positive/cases.jsonl", lambda rows: rows[0].update(id="private-stale"))
        self.reject("positive/contrast/proposals.jsonl", lambda rows: rows[0].update(changed=True))
        self.reject("positive/reference/proposals.jsonl", lambda rows: rows[0].update(method="contrast"))

    def test_reviewer_results_require_the_plan_keys_and_raw_votes(self):
        folder = "positive-reviewer/fidelity-contrast-reference/"
        self.reject(folder + "seed.json", lambda rows: rows[0].update(seed="other"))
        self.reject(folder + "plan.json", lambda rows: rows[0].update(model="gpt-6.3-astra"))
        self.reject(folder + "summary.json", lambda rows: rows[0].update(ci95=[-1, 1]))
        self.reject(folder + "ballots.jsonl", lambda rows: rows[0][0].update(reason="unrecorded"))
        self.reject(folder + "calls/0000/receipt.json", lambda rows: rows[0].update(seconds=999))

    def test_audit_records_and_receipts_are_bound_to_controls(self):
        folder = "positive/audit-contrast/"
        self.reject(folder + "audit.jsonl", lambda rows: rows[0].update(proposal="private-foreign"))
        self.reject(folder + "audit.jsonl", lambda rows: rows[0]["issues"][0].update(verdict="dismissed"))
        self.reject(folder + "audit.jsonl", lambda rows: rows[0]["screen"].update(note="unrecorded"))
        self.reject(folder + "summary.json", lambda rows: rows[0].update(unresolved=True))
        self.reject(folder + "verify/calls/0000/receipt.json", lambda rows: rows[0].update(status="running"))

    def test_missing_panel_stays_missing_and_diagnostics_are_safe(self):
        root = self.root / "private-missing"
        failed = subprocess.run([sys.executable, "-B", Path(__file__).with_name("calibration.py"),
                                 "--root", root], capture_output=True, text=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(failed.stdout, "")
        self.assertNotIn(str(root), failed.stderr)
        self.assertFalse(root.exists())
