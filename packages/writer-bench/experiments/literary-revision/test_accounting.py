import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from accounting import report
from edit import render
from fidelity import summarize
from inference import _save
from protocol import compact, save


TOKENS = dict(input_tokens=15, cached_input_tokens=1, output_tokens=9, reasoning_output_tokens=2)


def attempt(path, name="0000", status="complete", usage=TOKENS):
    directory = path / "calls" / name
    directory.mkdir(parents=True)
    path.chmod(0o700)
    _save(directory / "receipt.json", dict(status=status, usage=usage, seconds=1, answer="private"))


def stage(path):
    attempt(path)
    save(path / "usage.json", [dict(TOKENS, calls=1, seconds=1)])


class AccountingTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.case = {"id": "private", "english": ["An old oak."]}
        save(self.root / "cases.jsonl", [self.case])

    def test_fixed_reference_labels(self):
        for name in ("reference", "contrast", "standard", "finish"):
            row = render(self.case, {"english": self.case["english"]}, name)
            save(self.root / name / "proposals.jsonl", [row])
        stage(self.root / "finish")
        data = report(self.root)
        self.assertEqual(data["incomplete_runs"], 0)
        self.assertEqual(data["unrecognized_directories"], 0)
        self.assertEqual(data["totals"]["calls"], 1)

    def test_composed_passes_count_incremental_work(self):
        stages = ("texture", "reconcile", "detail", "refinish", "line", "splice", "selective", "refine", "repeat",
                  "third", "fourth", "precision", "fifth", "sixth")
        for name in stages:
            save(self.root / name / "proposals.jsonl", [render(self.case, self.case, name)])
            stage(self.root / name)
        data = report(self.root)
        self.assertEqual(data["incomplete_runs"], 0)
        self.assertEqual(data["unrecognized_directories"], 0)
        self.assertEqual(data["totals"]["calls"], len(stages))

    def test_proof_terms_and_protected_suggestions(self):
        row = render(self.case, self.case, "proof")
        row["withheld"] = [{"suggestion": "private"}]
        save(self.root / "proof/proposals.jsonl", [row])
        stage(self.root / "proof")
        data = dict(passages=1, clear=0, review=1, unavailable=0, flags=1, recurrent=1,
                    possible_substitutions=0, speech=0, pronoun=1, secret="private")
        save(self.root / "terminology-proof/summary.json", [data])
        result = report(self.root)
        self.assertEqual(result["incomplete_runs"], 0)
        self.assertEqual(result["totals"]["calls"], 1)
        self.assertEqual(result["runs"]["proof"]["counts"]["withheld_suggestions"], 1)
        self.assertEqual(result["runs"]["terminology-proof"]["summary"]["recurrent"], 1)
        self.assertNotIn("private", compact(result))
        save(self.root / "terminology-source/summary.json", [dict(data, flags=0)])
        self.assertEqual(report(self.root)["incomplete_runs"], 1)

    def test_discarded_batches_with_abstentions(self):
        folder = self.root / "prose-anchored-proof"
        stage(folder)
        data = dict(n=1, chapters=1, left="anchored", right="proof", rubric="prose", net=0, ci95=None,
                    counts=dict(left=0, right=0, tie=0, identical=0, disagreement=0, abstain=1),
                    failures=dict(opposed=0, split_tie=0, one_abstain=1, both_abstain=0))
        save(folder / "summary.json", [data])
        save(folder / "invalid-batches.json", [dict(batches=1, ballots=1, details=["private"])])
        result = report(self.root)
        self.assertEqual(result["incomplete_runs"], 0)
        self.assertEqual(result["runs"][folder.name]["summary"]["discarded"], {"batches": 1, "ballots": 1})
        self.assertNotIn("private", compact(result))

    def test_retry_reuse_and_unknown_token_counts(self):
        attempt(self.root, status="failed", usage=None)
        attempt(self.root, "0000-retry-1")
        save(self.root / "usage.json", [dict(TOKENS, calls=2, seconds=2, failed_attempts=1, unknown_usage=1)])
        first = report(self.root)
        self.assertEqual(first, report(self.root))
        self.assertEqual(first["incomplete_runs"], 0)
        self.assertEqual(first["totals"], dict(TOKENS, calls=2, seconds=2, receipts=2, retries=1,
                                                failed_attempts=1, unknown_usage=1, unknown_seconds=0))
        self.assertIsNone(first["local_replays"])
        self.assertEqual(first["totals"], report(self.root, aggregates_only=True)["totals"])

    def test_incomplete_missing_or_corrupted_receipts(self):
        attempt(self.root, status="failed")
        attempt(self.root, "0000-retry-1", status="running")
        attempt(self.root, "0001")
        (self.root / "calls/0001/receipt.json").write_text('{"sha256":"private"}')
        (self.root / "calls/0002").mkdir()
        result = report(self.root)
        self.assertEqual(result["totals"]["calls"], 3)
        self.assertEqual(result["totals"]["unknown_usage"], 2)
        self.assertEqual(result["totals"]["input_tokens"], 15)
        self.assertEqual(result["totals"]["failed_attempts"], 1)
        self.assertEqual(result["incomplete_runs"], 1)
        self.assertEqual(set(result["runs"]["alignment"]["issues"]), {
            "unfinished_attempt", "invalid_receipt", "missing_receipt", "missing_or_invalid_usage",
        })

    def test_method_stages_audit_and_continuity(self):
        for method in ("scene", "original", "anchored"):
            save(self.root / method / "proposals.jsonl", [render(self.case, self.case, method)])
        for name in ("anchored", "scene/edit", "scene/interpret", "audit-scene/screen", "audit-scene/verify"):
            stage(self.root / name)
        # Parent rollups must not charge twice.
        (self.root / "audit-scene").chmod(0o700)
        save(self.root / "audit-scene/usage.json", [dict(TOKENS, calls=99, seconds=99)])
        summary = summarize([{"status": "complete", "issues": [
            {"kind": "repaired", "severity": "material", "verdict": "confirmed", "verification": {}}
        ]}])
        save(self.root / "audit-scene/summary.json", [summary])
        save(self.root / "continuity-scene/summary.json", [
            dict(passages=1, clear=0, review=1, invalid=0, flags={"term_count": 2, "private": 3})
        ])
        result = report(self.root)
        self.assertEqual(result["incomplete_runs"], 0)
        self.assertEqual(result["totals"]["calls"], 5)
        self.assertEqual(result["totals"]["seconds"], 5)
        self.assertEqual(result["runs"]["scene"]["counts"]["words"], 3)
        self.assertEqual(result["runs"]["anchored"]["stages"]["edit"]["calls"], 1)
        self.assertEqual(result["runs"]["audit-scene"]["summary"]["confirmed_material_repaired"], 1)
        self.assertEqual(result["runs"]["continuity-scene"]["summary"]["flags"], {"term_count": 2})
        self.assertNotIn("private", compact(result))

    def test_two_rubrics_and_no_cost_for_identical(self):
        for kind in ("prose", "fidelity"):
            folder = self.root / f"{kind}-direct-restore"
            data = dict(n=1, chapters=1, left="direct", right="restore", rubric=kind, net=0, ci95=None,
                        counts=dict(left=0, right=0, tie=0, identical=1, disagreement=0, abstain=0),
                        failures=dict(opposed=0, split_tie=0, one_abstain=0, both_abstain=0),
                        outcomes={"private": "private"})
            save(folder / "summary.json", [data])
        result = report(self.root)
        self.assertEqual(result["incomplete_runs"], 0)
        self.assertEqual(result["totals"]["calls"], 0)
        self.assertNotIn("private", compact(result))
        self.assertEqual(result["runs"]["fidelity-direct-restore"]["summary"]["counts"]["identical"], 1)

    def test_bad_summaries_and_immutable_method_binding(self):
        save(self.root / "continuity-voice/summary.json", [
            dict(passages=1, clear=True, review=0, invalid=0, flags={})
        ])
        save(self.root / "voice/proposals.jsonl", [render(self.case, self.case, "direct")])
        attempt(self.root / "voice")
        save(self.root / "voice/usage.json", [dict(TOKENS, calls=2, seconds=5)])
        result = report(self.root)
        self.assertEqual(result["incomplete_runs"], 2)
        self.assertIn("usage_mismatch", result["runs"]["voice"]["issues"])
        self.assertNotIn("summary", result["runs"]["continuity-voice"])
        self.assertEqual(result["totals"]["calls"], 1)

    def test_cli_aggregate_only_ignores_private_bytes_and_labels(self):
        (self.root / "cases.jsonl").write_bytes(b"private-invalid")
        stage(self.root)
        (self.root / "calls/0000/receipt.json").write_bytes(b"private-invalid")
        (self.root / "prose-direct-private").mkdir()
        (self.root / "voice").symlink_to(self.root)
        result = subprocess.run([
            sys.executable, "-B", str(Path(__file__).with_name("accounting.py")),
            "--root", str(self.root), "--aggregates-only",
        ], capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        self.assertEqual(data["incomplete_runs"], 0)
        self.assertEqual(data["unrecognized_directories"], 2)
        self.assertEqual(data["totals"]["input_tokens"], 15)
        for secret in ("private", str(self.root), "old oak"):
            self.assertNotIn(secret, result.stdout + result.stderr)
