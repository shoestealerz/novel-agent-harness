"""Exercise the frozen runner and scorer with synthetic CLI transcripts only."""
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
import evaluate
from edit import render
from evidence import inventory, pair
from inference import _save
from protocol import STRING, compact, digest, load, object_schema, save, trials


TOKENS = dict(input_tokens=8, cached_input_tokens=3, output_tokens=5, reasoning_output_tokens=2)


class Study(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch("inference._exec", self.transcript))
        self.failure = None
        self.invalid = False
        self.args = SimpleNamespace(out=self.root / "private-stage", model="private-model", effort="high",
                                    workers=1, retry_failed=0, batch=2, abstain_invalid_batch=True)

    def transcript(self, args, prompt, schema, timeout):
        # Stop at the process boundary. The real runner still writes and resumes its receipts.
        if self.failure == "unknown":
            return b"", 1
        answer = {"value": "private-answer"}
        if "votes" in json.loads(schema)["properties"]:
            cards = json.loads(prompt.splitlines()[-1])
            votes = []
            for card in cards:
                i = int(card["a"][0].split()[-1])
                want = "old" if i == 1 and self.args.rubric == "fidelity" else "new"
                side = "A" if card["a"][0].startswith(want) else "B"
                choice = {3: "tie", 4: "A", 5: "abstain"}.get(i, side)
                votes.append(dict(id=card["id"], choice=choice, reason="private-reason"))
            if self.invalid:
                if len(votes) == 1:
                    votes.clear()
                else:
                    votes[0]["reason"] = " "
            answer = {"votes": list(reversed(votes))}
        events = [{"type": "thread.started"}, {"type": "turn.started"},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
                  {"type": "turn.completed", "usage": TOKENS}]
        return "\n".join(map(compact, events)).encode(), int(self.failure == "known")

    def run_stage(self):
        trials(self.args, [("private-prompt", object_schema(value=STRING))])


class InventoryTests(Study):
    def test_retry_costs_raw_once_nested_stages_and_copied_control(self):
        for limit, failure in enumerate(["unknown", "known"]):
            self.failure = failure
            self.args.retry_failed = limit
            with self.assertRaises(RuntimeError):
                self.run_stage()
        self.failure = None
        self.args.retry_failed = 2
        self.run_stage()
        self.run_stage()
        self.args.out = self.root / "unlisted-method" / "subphase"
        self.args.out.parent.mkdir(mode=0o700)
        self.run_stage()
        case = dict(id="private-case", english=["private-passage"])
        for name in ("unlisted-method", "private-control"):
            save(self.root / name / "proposals.jsonl", [render(case, case, name)])
        totals = inventory(self.root)
        elapsed = sum(load(path)[0]["seconds"] for path in self.root.rglob("receipt.json"))
        self.assertEqual(totals, {
            **{key: 3 * value for key, value in TOKENS.items()}, "seconds": round(elapsed, 3),
            "stages": 2, "incomplete_stages": 0, "requests": 2, "pending": 0, "calls": 4,
            "receipts": 4, "retries": 2, "complete": 2, "failed_attempts": 2, "running": 0,
            "unknown_usage": 1, "unknown_seconds": 0, "proposal_only": 1, "proposal_only_rows": 1,
            "automatic_reviews": 0,
        })
        self.assertEqual(totals, inventory(self.root))
        self.assertNotIn("private", compact(totals))

    def test_stopped_stage_keeps_running_failed_and_pending_separate(self):
        self.failure = "known"
        with self.assertRaises(RuntimeError):
            self.run_stage()
        stage = self.args.out
        plan = load(stage / "plan.json")[0]
        plan["requests"] += [digest("other"), digest("pending")]
        (stage / "plan.json").write_text(compact(plan))
        running = stage / "calls/0001"
        running.mkdir(mode=0o700)
        _save(running / "receipt.json", dict(version=1, model=self.args.model, effort="high",
                                              request_sha256=digest("running"), status="running"))
        totals = inventory(self.root)
        for key in ("failed_attempts", "running", "pending", "unknown_usage", "unknown_seconds", "incomplete_stages"):
            self.assertEqual(totals[key], 1)
        self.assertEqual(totals["input_tokens"], 8)
        self.assertEqual(totals["requests"], 3)
        self.assertEqual(totals["calls"], 2)
        save(stage / "usage.json", [dict(TOKENS, calls=2, seconds=1)])
        with self.assertRaises(ValueError):
            inventory(self.root)

    def test_reject_missing_files_bad_integrity_and_resealed_contradictions(self):
        self.run_stage()
        for name in ("plan.json", "usage.json", "calls/0000/receipt.json"):
            path = self.args.out / name
            original = path.read_bytes()
            row = json.loads(original)
            for bad in [None, b'{"a":1,"a":1}', compact({**row, "private": 1}).encode()]:
                if bad is None:
                    path.unlink()
                else:
                    path.write_bytes(bad)
                with self.subTest(name=name, bad=bad), self.assertRaises(ValueError):
                    inventory(self.root)
                path.write_bytes(original)
                path.chmod(0o600)
        receipt = self.args.out / "calls/0000/receipt.json"
        record = load(receipt)[0]
        record.pop("sha256")
        for change in (dict(version=True), dict(model="other"), dict(effort="low"), dict(request_sha256="bad"),
                       dict(status="running"), dict(seconds=-2), dict(usage=TOKENS | {"input_tokens": False}),
                       dict(usage=TOKENS | {"cached_input_tokens": 9}), dict(answer="private")):
            _save(receipt, record | change)
            with self.subTest(change), self.assertRaises(ValueError):
                inventory(self.root)

    def test_missing_retry_wrong_job_and_unplanned_attempt(self):
        self.failure = "known"
        with self.assertRaises(RuntimeError):
            self.run_stage()
        self.args.retry_failed = 1
        self.failure = None
        self.run_stage()
        directory = self.args.out / "calls/0000-retry-1"
        for other in ("0001", "0000-retry-2", "00000-retry-1", "0000-copy"):
            moved = directory.rename(directory.with_name(other))
            with self.subTest(other), self.assertRaises(ValueError):
                inventory(self.root)
            moved.rename(directory)
        receipt = directory / "receipt.json"
        row = load(receipt)[0]
        row.pop("sha256")
        _save(receipt, row | {"request_sha256": digest("other")})
        with self.assertRaises(ValueError):
            inventory(self.root)

    def test_copied_controls_without_phases_are_zero_cost(self):
        case = dict(id="private-case", english=["private-passage"])
        path = self.root / "control/proposals.jsonl"
        save(path, [render(case, case, "calibrated")])
        self.assertEqual(inventory(self.root)["calls"], 0)
        self.assertEqual(inventory(self.root)["proposal_only_rows"], 1)
        path.write_text(compact(load(path)[0] | {"changed": True}))
        with self.assertRaises(ValueError):
            inventory(self.root)

    def test_unsafe_files_and_orphan_receipts(self):
        self.run_stage()
        for path in (self.root, self.args.out / "plan.json", self.args.out / "calls/0000/receipt.json"):
            mode = path.stat().st_mode
            path.chmod(mode | 0o044)
            with self.subTest(path), self.assertRaises(ValueError):
                inventory(self.root)
            path.chmod(mode)
        for name in (".git", "receipt.json"):
            path = self.root / name
            path.touch()
            with self.subTest(name), self.assertRaises(ValueError):
                inventory(self.root)
            path.unlink()
        (self.root / "private-link").symlink_to(self.args.out)
        with self.assertRaises(ValueError):
            inventory(self.root)

    def test_cli_redacts_paths_and_labels_on_success_and_failure(self):
        self.run_stage()
        cmd = [sys.executable, "-B", Path(__file__).with_name("evidence.py"), "--root", self.root]
        ok = subprocess.run(cmd, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(ok.stdout), inventory(self.root))
        path = self.args.out / "usage.json"
        path.write_text(compact(load(path)[0] | {"calls": 2}))
        for extra in ([], ["--private-switch"]):
            bad = subprocess.run(cmd + extra, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(bad.stdout, "")
            for hidden in ("private-", str(self.root), "Traceback"):
                self.assertNotIn(hidden, ok.stdout + ok.stderr + bad.stderr)


class PairTests(Study):
    def reviews(self, identical=False):
        cases = [dict(id=f"private-{n}", chapter=1 + n // 2, english=[f"old {n}"], chinese=[f"甲{n}"],
                      zh_start=1, zh_focus=[1, 1]) for n in range(6)]
        left = [render(case, case, "private-control") for case in cases]
        right = [render(case, case if identical or n == 0 else {"english": [f"new {n}"]}, "private-challenger")
                 for n, case in enumerate(cases)]
        paths = {key: self.root / key for key in ("cases", "left", "right", "prose", "fidelity")}
        for key, rows in (("cases", cases), ("left", left), ("right", right)):
            save(paths[key], reversed(rows))
        for rubric in ("prose", "fidelity"):
            self.args.out = paths[rubric]
            self.args.rubric = rubric
            save(self.args.out / "seed.json", [{"seed": "private-seed-" + rubric}])
            evaluate.review(self.args, cases, left, right)
        return paths

    def test_joint_counts_denominator_and_clustered_intervals(self):
        paths = self.reviews()
        result = pair(**paths)
        self.assertEqual(result["n"], 6)
        self.assertEqual(result["chapters"], 3)
        self.assertEqual(result["prose"]["counts"], dict(left=0, right=2, tie=1, identical=1, abstain=1, disagreement=1))
        self.assertEqual(result["prose"]["net"], 2 / 6)
        self.assertEqual(result["prose"]["ci95"], [0, .5])
        self.assertEqual(result["fidelity"]["net"], 0)
        self.assertEqual(result["fidelity"]["ci95"], [-.5, .5])
        self.assertEqual(result["both_wins"], 1)
        self.assertEqual(result["prose_wins_fidelity_losses"], 1)
        self.assertEqual(inventory(self.root)["receipts"], 12)
        self.assertNotIn("private", compact(result))

    def test_automatic_ties_need_no_calls(self):
        paths = self.reviews(identical=True)
        self.assertEqual(pair(**paths)["prose"]["counts"]["identical"], 6)
        self.assertFalse((paths["prose"] / "calls").exists())
        self.assertEqual(inventory(self.root)["automatic_reviews"], 2)

    def test_nonidentical_reviews_cannot_lose_all_attempt_records(self):
        paths = self.reviews()
        for name in ("calls", "plan.json", "usage.json"):
            (paths["prose"] / name).rename(self.root / ("hidden-" + name))
        with self.assertRaises(ValueError):
            inventory(paths["prose"])
        with self.assertRaises(ValueError):
            pair(**paths)

    def test_all_malformed_batches_count_as_abstentions(self):
        self.invalid = True
        paths = self.reviews()
        result = pair(**paths)
        self.assertEqual(result["fidelity"]["counts"]["abstain"], 5)
        self.assertEqual(result["prose"]["discarded"], {"batches": 6, "ballots": 10})
        self.assertIsNone(result["prose"]["agreement_rate"])
        path = paths["prose"] / "invalid-batches.json"
        path.unlink()
        with self.assertRaises(ValueError):
            pair(**paths)
        self.assertFalse(path.exists())

    def test_tampered_summary_receipt_ballot_and_proposal(self):
        paths = self.reviews()
        folder = paths["prose"]
        for name, key, value in [
            ("summary.json", "ci95", [-1, 1]), ("summary.json", "agreement_rate", True),
            ("plan.json", "requests", [digest("other")] * 6),
            ("invalid-batches.json", "batches", False),
        ]:
            path = folder / name
            saved = path.read_bytes()
            path.write_text(compact(load(path)[0] | {key: value}))
            with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                pair(**paths)
            path.write_bytes(saved)

        path = folder / "calls/0000/receipt.json"
        saved = path.read_bytes()
        row = load(path)[0]
        row.pop("sha256")
        _save(path, row | {"request_sha256": digest("alien")})
        with self.assertRaises(ValueError):
            pair(**paths)
        path.write_bytes(saved)

        ballots = folder / "ballots.jsonl"
        saved = ballots.read_bytes()
        rows = [json.loads(line) for line in saved.splitlines()]
        rows[0][0]["reason"] = "unearned reason"
        ballots.write_text("".join(compact(row) + "\n" for row in rows))
        with self.assertRaises(ValueError):
            pair(**paths)
        ballots.write_bytes(saved)

        paths["left"].write_text(compact({"private": True}))
        with self.assertRaises(ValueError):
            pair(**paths)
