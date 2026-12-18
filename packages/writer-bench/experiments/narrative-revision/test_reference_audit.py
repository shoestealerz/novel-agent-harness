"""Synthetic chapters and local transcripts for the two-stage continuity check."""
from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import reference_audit as audit
import evidence
from inference import InferenceError
from protocol import DATA_RULE, compact, digest, load


CURRENT = [
    "All three prints arrived.", "Mae unlocked the gallery.", "A visitor left a red parcel.",
    "It began to rain.", "Mae handed the parcel to Celia.", "Celia gave Mae the blue box.",
    "A clock struck six.",
]
CHINESE = ["次日。", "两幅画都送来了。", "梅打开画廊的门。", "来客留下一个红包裹。",
           "雨下起来了。", "梅把包裹交给西莉亚。", "西莉亚把包裹还给梅。", "钟敲了六下。"]
PREVIOUS = dict(chinese=["雨停了。", "值班员登记了两幅画。"],
                english=["The rain stopped.", "The attendant registered two prints."])
USAGE = dict(input_tokens=24, cached_input_tokens=1, output_tokens=8, reasoning_output_tokens=3)


def anchor(en, previous=False):
    english = PREVIOUS["english"] if previous else CURRENT
    chinese = PREVIOUS["chinese"] if previous else CHINESE
    zh = en if previous else en + 1
    return dict(previous=previous, en=en, zh=zh, english=english[en - 1], chinese=chinese[zh - 1])


def pair(first=3, second=6, previous=False):
    return dict(first=anchor(first, previous), second=anchor(second),
                suspect="first", reason="hidden-initial-concern")


def snapshot(root):
    return {path.relative_to(root): (path.stat().st_mtime_ns, path.read_bytes() if path.is_file() else None)
            for path in (root, *root.rglob("*"))}


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.edition = dict(chinese=CHINESE.copy(), english=CURRENT.copy(), previous=deepcopy(PREVIOUS),
                            control=[f"hidden-control-{n}" for n in range(len(CURRENT))])
        self.root = self.tmp / "hidden-run"
        self.args = Namespace(out=self.root, workers=1, model="gpt-6.3-astra", effort="high",
                              offline=False, retry_failed=0)
        self.pairs = [pair()]
        self.complete = True
        self.calls = []
        self.scan = lambda reply: None
        self.verify = lambda i, reply: None
        self.fail_at = None
        self.enterContext(patch("inference._exec", self.transcript))

    def answer(self, prompt):
        card = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append((prompt, card))
        if self.fail_at == len(self.calls):
            raise InferenceError("hidden-provider-failure")
        if "first" not in card:
            result = dict(id=card["id"], pairs=deepcopy(self.pairs), complete=self.complete)
            self.scan(result)
        else:
            result = dict(id=card["id"], first=deepcopy(card["first"]), second=deepcopy(card["second"]),
                          linked="yes", broken="yes", fault="second", reason="The later wording changes the object.")
            self.verify(len(self.calls) - 2, result)
        return result

    def transcript(self, args, prompt, schema, timeout):
        self.assertEqual(args[args.index("-m") + 1], self.args.model)
        self.assertIn(f'model_reasoning_effort="{self.args.effort}"', args)
        result = self.answer(prompt)
        self.assertEqual(json.loads(schema), audit.SCAN_SCHEMA if "pairs" in result else audit.VERIFY_SCHEMA)
        events = [dict(type="thread.started"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=compact(result))),
                  dict(type="turn.completed", usage=USAGE)]
        return "\n".join(map(compact, events)).encode(), 0

    def runner(self, prompt, schema, out, **kwargs):
        return dict(answer=self.answer(prompt), seconds=1, cached=False, usage=USAGE)

    def check(self, runner=None):
        return audit.run(self.edition, self.args, runner)

    def rejected(self):
        before = len(self.calls)
        with self.assertRaises(ValueError) as exc:
            self.check()
        self.assertEqual(len(self.calls), before)
        for secret in ("hidden-", str(self.root), CURRENT[0], CHINESE[0]):
            self.assertNotIn(secret, str(exc.exception) + self.log.getvalue())

    def test_blind_confirmation_two_chapters_and_distinct_current_targets(self):
        self.pairs = [pair(), pair(2, 1, True), pair(2, 5), pair(5, 6)]
        self.verify = lambda i, reply: reply.update(fault=("second", "both", "first", "both")[i])
        rows, summary = self.check()
        self.assertEqual([r["targets"] for r in rows], [[6], [1], [2], [5, 6]])
        self.assertEqual([r["status"] for r in rows], ["confirmed"] * 4)
        self.assertEqual(summary["targets"], 4)
        self.assertEqual(summary["confirmed"], summary["verified"])
        self.assertEqual(summary["incomplete"], 0)
        self.assertTrue(all(type(v) is int for v in summary.values()))
        self.assertEqual(json.loads(compact(rows)), rows)
        self.assertEqual(len({card["id"] for _, card in self.calls}), 5)
        for i, (prompt, card) in enumerate(self.calls):
            self.assertIn(DATA_RULE, prompt)
            self.assertNotIn("hidden-", prompt)
            self.assertNotIn(str(self.tmp), prompt)
            self.assertNotIn("suspect", card)
            self.assertEqual(set(card), {"id", "current", "previous"} | ({"first", "second"} if i else set()))
            for key, book in (("current", self.edition), ("previous", PREVIOUS)):
                self.assertEqual(set(card[key]), {"chinese", "english"})
                for lang in ("english", "chinese"):
                    self.assertEqual(card[key][lang], [[n, line] for n, line in enumerate(book[lang], 1)])
            if i:
                self.assertNotIn(self.calls[0][1]["id"], prompt)
                self.assertNotIn("The later wording", prompt)
                self.assertEqual(card["first"], self.pairs[i-1]["first"])
                self.assertEqual(card["second"], self.pairs[i-1]["second"])
        for row in rows:
            self.assertEqual(set(row), {"first", "second", "targets", "reason", "status"})
            for k in ("first", "second"):
                self.assertEqual(set(row[k]), {"previous", "en", "zh", "english", "chinese"})
        self.assertNotIn("hidden-", self.log.getvalue() + compact(rows))
        self.assertEqual(load(self.root / "findings.jsonl"), rows)
        self.assertEqual(evidence.inventory(self.root)["calls"], 5)
        self.assertTrue(all(p.stat().st_mode & 0o077 == 0 for p in (self.root, *self.root.rglob("*"))))

    def test_negative_uncertain_and_previous_only_findings(self):
        self.pairs = [pair(2, 1, True), pair(1, 4), pair(1, 5), pair(3, 6), pair(4, 7), pair(5, 6)]
        changes = [dict(fault="first"), dict(linked="no", broken="no", fault="neither"),
                   dict(broken="no", fault="neither"), dict(linked="uncertain"),
                   dict(broken="uncertain"), dict(linked="no", broken="yes")]
        self.verify = lambda i, reply: reply.update(changes[i])
        rows, summary = self.check()
        self.assertEqual([r["status"] for r in rows],
                         ["uncertain", "dismissed", "dismissed", "uncertain", "uncertain", "uncertain"])
        self.assertTrue(all(r["targets"] == [] for r in rows))
        self.assertEqual(summary["previous_only"], 1)
        self.assertEqual(summary["inconsistent"], 1)
        self.assertEqual(summary["disputed"], 2)
        self.assertEqual(summary["uncertain"], 4)
        self.assertEqual(summary["incomplete"], 1)

    def test_duplicate_invalid_and_reversed_pairs_retained_only_in_private_scan(self):
        self.pairs = [pair(), pair(), pair(6, 3), pair(2, 2), pair(1, 3), pair(2, 4), pair(3, 5), pair(2, 6)]
        self.pairs[1]["first"].update(english="red parcel")
        self.pairs[4]["second"].update(chinese="别的。")
        self.pairs[5]["second"].update(english="ain")
        self.pairs[6]["first"].update(zh=7, chinese=CHINESE[6])
        self.pairs[7]["second"] = anchor(1, True)
        rows, summary = self.check()
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(len(rows), 1)
        self.assertEqual((summary["invalid"], summary["duplicates"], summary["invalid_evidence"]), (6, 1, 2))
        self.assertEqual(summary["incomplete"], 1)
        result, = load(self.root / "scan.json")
        self.assertEqual(result["answer"]["pairs"], self.pairs)
        self.assertEqual(result["codes"], ["verify", "duplicate", "order", "order",
                                           "evidence", "evidence", "order", "order"])

    def test_two_fresh_anchors_required_on_verification(self):
        self.pairs = [pair(i, 7) for i in range(1, 7)] + [pair(2, 1, True), pair(1, 6)]

        def alter(i, answer):
            if i == 0:
                answer.update(first=anchor(2))
            elif i == 1:
                answer["second"].update(english="six o'clock")
            elif i == 2:
                answer["first"].update(chinese="。")
            elif i == 3:
                answer["second"].update(chinese="次日。")
            elif i == 4:
                answer.update(id="hidden-foreign")
            elif i == 5:
                answer.update(reason=" ")
            elif i == 6:
                answer["first"].update(previous=False)
            else:
                answer["first"].update(english="prints", chinese="两幅画")
                answer["second"].update(english="the blue box", chinese="包裹")

        self.verify = alter
        rows, summary = self.check()
        self.assertEqual((summary["invalid_evidence"], summary["unsupported"]), (5, 7))
        self.assertTrue(all(r["status"] == "unsupported" and not r["targets"] for r in rows[:7]))
        self.assertEqual(rows[-1]["targets"], [6])
        raw = load(self.root / "verifications.jsonl")
        self.assertEqual(raw[4]["answer"]["id"], "hidden-foreign")
        self.assertNotIn("hidden-foreign", compact(rows))
        self.assertEqual(summary["incomplete"], 1)

    def test_absent_predecessor_bad_positions_and_blank_evidence(self):
        self.edition["previous"] = None
        self.pairs = [pair(2, 1, True)] + [pair() for _ in range(7)]
        for bad, change in zip(self.pairs[1:], ({"en": 0}, {"en": -1}, {"zh": 0}, {"zh": 100},
                                              {"chinese": ""}, {"english": "."}, {"english": " visitor"})):
            bad["first"].update(change)
        rows, summary = self.check()
        self.assertIsNone(self.calls[0][1]["previous"])
        self.assertEqual(rows, [])
        self.assertEqual(summary["invalid"], 8)
        self.assertEqual(summary["incomplete"], 1)
        self.assertFalse((self.root / "verify").exists())

    def test_malformed_records_cannot_turn_into_findings(self):
        self.pairs = [pair(), pair(2, 5), pair(2, 6), pair(3, 7)]
        self.pairs[0]["first"].update(previous=1)
        self.pairs[1]["second"].pop("zh")
        self.pairs[2]["second"].update(en=True)
        self.verify = lambda i, answer: answer["first"].update(zh=False)
        rows, summary = self.check(self.runner)
        self.assertEqual(summary["malformed"], 4)
        self.assertEqual(summary["invalid"], 3)
        self.assertEqual(rows[0]["status"], "unsupported")
        self.assertFalse(rows[0]["targets"])
        self.assertEqual(load(self.root / "scan.json")[0]["answer"]["pairs"], self.pairs)
        self.assertIs(load(self.root / "verifications.jsonl")[0]["answer"]["first"]["zh"], False)
        self.args.offline = True
        self.rejected()

    def test_foreign_scan_and_overflow_do_not_trigger_verification(self):
        for i, changes in enumerate((dict(id="foreign"), dict(pairs=[pair()] * 9))):
            self.args.out = self.tmp / str(i)
            self.scan = lambda answer: answer.update(changes)
            rows, summary = self.check()
            self.assertFalse(rows)
            self.assertEqual((summary["invalid_scan"], summary["incomplete"]), (1, 1))
            self.assertFalse((self.args.out / "verify").exists())
        self.assertEqual(len(self.calls), 2)

    def test_no_candidates_is_distinct_from_an_unfinished_scan(self):
        self.pairs = []
        for i in range(2):
            self.args.out = self.tmp / str(i)
            self.complete = not i
            self.args.offline = False
            rows, summary = self.check()
            self.assertEqual(rows, [])
            self.assertEqual(summary["verified"], 0)
            self.assertEqual(summary["incomplete_scan"], i)
            self.assertEqual(summary["incomplete"], i)
            self.assertFalse((self.args.out / "verify").exists())
            self.args.offline = True
            self.assertEqual(self.check(), (rows, summary))
        self.assertEqual(len(self.calls), 2)

    def test_limits_exact_fields_and_no_early_calls(self):
        for change in (
            dict(english=[]), dict(previous={}), dict(previous=PREVIOUS | {"control": []}),
            dict(previous=dict(chinese=["字" * 40_001], english=["Hi"])),
            dict(english=["a\nb"] * len(CURRENT)), dict(english=[""] * len(CURRENT)),
            dict(chinese=["\0"]), dict(chinese=[0]), dict(control=CURRENT[:-1]),
            dict(control=["e" * 80_001] + CURRENT[1:]), dict(english=["e" * 80_001] + CURRENT[1:]),
            dict(chinese=["字" * 40_001]), dict(grade="foreign"),
        ):
            with patch.dict(self.edition, change):
                self.rejected()
        with patch.dict(self.edition):
            del self.edition["previous"]
            self.rejected()
        for field, value in (("workers", 0), ("workers", True), ("offline", 1),
                             ("model", "hidden/model"), ("retry_failed", 5), ("retry_failed", -1)):
            with patch.object(self.args, field, value):
                self.rejected()
        self.assertFalse(self.root.exists())
        self.pairs = []
        self.edition.update(previous=None, chinese=["字" * 40_000], english=["e" * 80_000], control=["c" * 80_000])
        self.assertEqual(self.check()[1]["incomplete"], 0)
        self.assertEqual(len(self.calls), 1)

    def test_read_only_replay_bound_to_control_and_previous(self):
        result = self.check()
        before = snapshot(self.root)
        self.args.offline = True
        self.args.workers = 3
        with patch("inference._exec") as execute, patch("baseline.resume") as resume:
            self.assertEqual(self.check(self.runner), result)
            execute.assert_not_called()
            resume.assert_not_called()
        self.assertEqual(before, snapshot(self.root))
        self.edition["control"][0] = "changed"
        self.rejected()
        self.edition["control"][0] = "hidden-control-0"
        self.edition["previous"]["english"][0] = "The sky cleared."
        self.rejected()
        self.assertEqual(before, snapshot(self.root))

    def test_missing_and_tampered_records_stop_before_any_new_requests(self):
        self.check()
        self.args.offline = True
        for name in ("bindings.json", "scan.json", "verifications.jsonl", "findings.jsonl", "summary.json",
                     "scan/plan.json", "verify/usage.json", "verify/calls/0000/receipt.json"):
            path = self.root / name
            moved = path.rename(self.tmp / "saved")
            with self.subTest(name=name):
                self.rejected()
                self.assertFalse(path.exists())
            moved.rename(path)
            original = path.read_bytes()
            path.write_text("{}\n")
            self.rejected()
            self.assertEqual(path.read_bytes(), b"{}\n")
            path.write_bytes(original)
        path = self.root / "scan/calls/0000/receipt.json"
        entry, = load(path)
        entry.pop("sha256")
        entry["request_sha256"] = "0" * 64
        entry["sha256"] = digest(entry)
        path.write_text(compact(entry) + "\n")
        self.args.offline = False
        self.rejected()

    def test_failed_verification_requires_explicit_retry_and_preserves_history(self):
        self.fail_at = 2
        with self.assertRaises(ValueError):
            self.check()
        failure = self.root / "verify/calls/0000/receipt.json"
        saved = failure.read_bytes()
        self.rejected()
        self.args.retry_failed = 1
        expected = self.check()
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(failure.read_bytes(), saved)
        self.assertEqual(evidence.inventory(self.root)["failed_attempts"], 1)
        self.args.offline, self.args.retry_failed = True, 0
        self.assertEqual(self.check(), expected)
        self.assertEqual(len(self.calls), 3)

    def test_outputs_are_dedicated_and_private(self):
        self.args.offline = True
        self.rejected()
        self.assertFalse(self.root.exists())
        self.args.offline = False
        self.root.symlink_to(self.tmp)
        self.rejected()
        self.root.unlink()
        self.root.mkdir(mode=0o700)
        self.root.chmod(0o755)
        self.rejected()
        self.root.chmod(0o700)
        (self.root / "scan").symlink_to(self.tmp)
        self.rejected()
        (self.root / "scan").unlink()
        self.check()
        path = self.root / "findings.jsonl"
        path.chmod(0o644)
        self.rejected()

    def test_edition_change_during_scan_stops_before_verification(self):
        self.scan = lambda response: self.edition["english"].append("A different ending.")
        with self.assertRaises(ValueError):
            self.check()
        self.assertEqual(len(self.calls), 1)
        self.assertTrue((self.root / "scan/calls/0000/receipt.json").is_file())
        for name in ("scan.json", "verify", "findings.jsonl", "summary.json"):
            self.assertFalse((self.root / name).exists())

    def test_incomplete_verification_needs_the_original_plan(self):
        self.fail_at = 2
        with self.assertRaises(ValueError):
            self.check()
        self.args.offline = True
        self.rejected()
        self.args.offline = False
        self.args.retry_failed = 1
        plan = self.root / "verify/plan.json"
        plan.unlink()
        before = snapshot(self.root)
        self.rejected()
        self.assertEqual(snapshot(self.root), before)

    def test_two_different_runs_get_unrelated_ids(self):
        self.check()
        self.args.out = self.tmp / "second-private-run"
        self.check()
        self.assertEqual(len({card["id"] for _, card in self.calls}), 4)
