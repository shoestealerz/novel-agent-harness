"""Exercise reference choices using invented paragraphs and a local runner only."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import reference_choice as choice
from inference import RecordedFailure
from protocol import DATA_RULE, load


USAGE = dict(input_tokens=20, cached_input_tokens=2, output_tokens=10, reasoning_output_tokens=5)


def book():
    return {
        "chinese": ["他把蓝绳系在腰间。", "天渐渐黑了。", "蓝绳挂在了枝头。", "钟响了。他打开包裹，叠好油布。"],
        "english": ["He tied the blue cord around his waist.", "The sky darkened.",
                    "The blue cord caught on a branch.", "A bell rang.", "He folded the silk."],
        "control": ["He tied the red cord around his waist.", "Hidden unrequested alternative.",
                    "The blue cord caught on a branch.", "A bell rang.", "He folded the oilcloth."],
        "previous": {"chinese": ["雨来了。", "他用油布包好东西。"],
                     "english": ["Rain came. He wrapped the parcel in oilcloth."]},
    }


class ChoiceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.edition = book()
        self.args = SimpleNamespace(out=self.root / "study", targets=[1, 3, 5], workers=1, model="synthetic",
                                    effort="high", retry_failed=0, offline=False)
        self.calls = []
        self.alter = lambda answer, card: None
        self.failures = 0
        self.enterContext(patch.object(choice, "resume", side_effect=AssertionError("unexpected request")))

    def runner(self, prompt, schema, out, **kwargs):
        card = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append((card, prompt, out.name))
        if self.failures:
            self.failures -= 1
            raise RecordedFailure(dict(reason="synthetic failure", seconds=2, usage=USAGE))
        if card["paragraph"] == 1:
            target = dict(previous=False, en=1, zh=1, english="blue cord", chinese="蓝绳")
            link = dict(previous=False, en=3, zh=3, english="blue cord", chinese="蓝绳")
        else:
            target = dict(previous=False, en=5, zh=4, english="oilcloth", chinese="油布")
            link = dict(previous=True, en=1, zh=2, english="oilcloth", chinese="油布")
        side = "A" if target["english"] in card["A"] else "B"
        answer = dict(id=card["id"], choice=side, finding="repair", meaning_ok=True,
                      english_ok=True, target=target, link=link, reason="Hidden explanation.")
        self.alter(answer, card)
        return dict(answer=answer, cached=False, seconds=1, usage=USAGE)

    def trial(self):
        return choice.run(self.edition, self.args, self.runner)

    def test_complete_anonymous_context_in_both_orders_one_change_per_card(self):
        original = deepcopy(self.edition)
        rows, summary = self.trial()
        self.assertEqual(self.edition, original)
        self.assertEqual(summary, dict(n=3, compared=2, requests=4, control=1, proposal=1, identical=1,
                                       tie=0, disagreement=0, abstain=0, unsupported=0, uncertain=0))
        self.assertEqual([(r["number"], r["outcome"]) for r in rows],
                         [(1, "proposal"), (3, "identical"), (5, "control")])
        self.assertIn("English paragraph 1 and Chinese paragraph 2 in the preceding chapter", rows[-1]["reason"])
        self.assertTrue(all(set(r) == {"number", "outcome", "reason"} and r["reason"] for r in rows))
        self.assertNotIn("Hidden", json.dumps(rows))
        self.assertEqual(rows, load(self.args.out / "choices.jsonl"))
        self.assertEqual([summary], load(self.args.out / "summary.json"))
        records = load(self.args.out / "readings.jsonl")
        self.assertEqual(len(records), 4)
        self.assertTrue(all(r["answer"]["reason"] == "Hidden explanation." for r in records))
        ids = {card["id"] for card, _, _ in self.calls}
        self.assertEqual(len(ids), 4)
        for card, prompt, _ in self.calls:
            self.assertIn(DATA_RULE, prompt)
            self.assertNotRegex(prompt, "Hidden|control|proposal|synthetic|detector")
            self.assertEqual(set(card), {"id", "paragraph", "previous", "current", "A", "B"})
            self.assertNotIn(card["id"], self.log.getvalue())
            for field in ("english", "chinese"):
                prev = self.edition["previous"][field]
                self.assertEqual(card["previous"][field], [[n, p] for n, p in enumerate(prev, 1)])
                current = self.edition[field].copy()
                if field == "english":
                    current[card["paragraph"] - 1] = None
                self.assertEqual(card["current"][field], [[n, p] for n, p in enumerate(current, 1)])
        for number in (1, 5):
            x, y = [c for c, _, _ in self.calls if c["paragraph"] == number]
            self.assertEqual((x["A"], x["B"]), (y["B"], y["A"]))
            self.assertEqual({x["A"], x["B"]}, {self.edition[k][number - 1] for k in ("control", "english")})
        self.assertNotRegex(self.log.getvalue(), "Hidden|oilcloth|cord|蓝绳|synthetic")
        self.args.out = self.root / "independent"
        self.calls.clear()
        self.trial()
        self.assertTrue(ids.isdisjoint(c["id"] for c, _, _ in self.calls))

    def test_empty_and_identical_no_calls_or_stage(self):
        for targets in ([], [3, 4]):
            self.args.out = self.root / str(len(targets))
            self.args.targets = targets
            self.args.offline = False
            rows, summary = self.trial()
            self.assertEqual(len(rows), len(targets))
            self.assertEqual(summary["identical"], len(targets))
            self.assertFalse(summary["requests"])
            self.assertFalse((self.args.out / "compare").exists())
            self.args.offline = True
            self.assertEqual(choice.run(self.edition, self.args), (rows, summary))
        self.assertFalse(self.calls)

    def test_neither_disagreement_and_insufficient_support(self):
        self.args.targets = [5]
        for i, (first, second, expected) in enumerate([
            ("variation", "variation", "tie"),
            ("meaning_damage", "english_damage", "tie"),
            ("both_faulty", "repair", "disagreement"),
            ("repair", "opposite", "disagreement"),
            ("repair", "uncertain", "abstain"),
            ("uncertain", "uncertain", "abstain"),
            ("repair", "unsupported", "abstain"),
        ]):
            self.args.out = self.root / str(i)
            actions = iter([first, second])

            def alter(answer, card):
                action = next(actions)
                if action == "opposite":
                    answer["choice"] = "B" if answer["choice"] == "A" else "A"
                    answer["target"]["english"] = "silk"
                elif action == "uncertain":
                    answer.update(choice=action, finding=action)
                elif action == "unsupported":
                    answer["link"]["english"] = "missing"
                elif action != "repair":
                    answer.update(choice="neither", finding=action)

            self.alter = alter
            with self.subTest(outcome=expected):
                rows, counts = self.trial()
                self.assertEqual(rows[0]["outcome"], expected)
                self.assertEqual(counts[expected], 1)
                self.assertEqual(counts["uncertain"], (first, second).count("uncertain"))
                self.assertEqual(counts["unsupported"], (first, second).count("unsupported"))

    def test_each_anchor_must_be_literal_and_applicable(self):
        self.args.targets = [5]
        for i, (field, values) in enumerate([
            ("target", dict(previous=True)), ("target", dict(en=1)), ("target", dict(zh=9)),
            ("target", dict(english="cloth")), ("target", dict(english="He folded")),
            ("target", dict(english="silk")), ("target", dict(english=".")), ("target", dict(chinese="蓝绳")),
            ("link", dict(previous=False, en=5)), ("link", dict(en=2)), ("link", dict(zh=1)),
            ("link", dict(chinese="油纸")), ("link", dict(english="silk")), ("link", dict(english="")),
            ("link", dict(english="oil")), ("link", dict(chinese="。")), ("link", dict(zh=0)),
            ("answer", dict(id="stale")), ("answer", dict(reason="  ")), ("answer", dict(meaning_ok=False)),
            ("answer", dict(english_ok=False)), ("answer", dict(finding="variation")),
        ]):
            self.args.out = self.root / str(i)
            self.alter = lambda a, c: (a if field == "answer" else a[field]).update(values)
            with self.subTest(field=field, changes=values):
                rows, counts = self.trial()
                self.assertEqual(rows[0]["outcome"], "abstain")
                self.assertEqual(counts["unsupported"], 2)

    def test_unequal_paragraph_counts_need_distinct_source_mentions(self):
        self.args.targets = [1]
        self.edition["previous"] = None
        self.alter = lambda answer, card: answer["link"].update(zh=1)
        rows, _ = self.trial()
        self.assertEqual(rows[0]["outcome"], "abstain")
        self.edition["chinese"][0] += self.edition["chinese"].pop(2)
        self.args.out = self.root / "two"
        rows, _ = self.trial()
        self.assertEqual(rows[0]["outcome"], "proposal")
        self.assertIsNone(self.calls[-1][0]["previous"])

    def test_invalid_inputs_fail_before_requests(self):
        malformed = [
            dict(control=[]), dict(previous={}), dict(previous=dict(self.edition["previous"], score=1)),
            dict(chinese=[" "]), dict(english=["line\nbreak"] * 5), dict(english=["\ufeffx"] * 5),
            dict(chinese=["长" * 40_001]), dict(control=["x" * 16_001] * 5),
            dict(english=["x" * 16_001] * 5), dict(previous=dict(chinese=["字"], english=["x" * 80_001])),
            dict(previous=dict(chinese=["字" * 40_001], english=["test"])), dict(reason="extra"),
            dict(english=["x", "x" * 79_996, "y", "z", "w"]),
        ]
        for change in malformed:
            with self.assertRaises(ValueError):
                choice.run(dict(self.edition, **change), self.args, self.runner)
        for targets in ([0], [6], [False], [1, 1], [3, 1], [1.0], (1,), None):
            self.args.targets = targets
            with self.assertRaises(ValueError):
                self.trial()
        self.args.targets = [1]
        self.args.retry_failed = 5
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.calls)
        self.assertFalse(self.args.out.exists())

    def test_read_only_offline_replay_and_tampering(self):
        self.args.targets = [5]
        first = self.trial()
        self.calls.clear()
        root = self.args.out

        def snapshot():
            paths = [root, *root.rglob("*")]
            self.assertTrue(all(not p.stat().st_mode & 0o077 for p in paths))
            return {p: (p.stat().st_mtime_ns, None if p.is_dir() else p.read_bytes()) for p in paths}

        original = snapshot()
        self.assertEqual(self.trial(), first)
        self.args.offline = True
        with patch.object(choice, "save", side_effect=AssertionError("unexpected write")), \
                patch.object(choice, "trials", side_effect=AssertionError("unexpected call")):
            self.assertEqual(choice.run(self.edition, self.args), first)
        self.assertEqual(snapshot(), original)
        self.assertFalse(self.calls)
        self.edition["control"][1] = "Changed outside the target."
        with self.assertRaises(ValueError):
            self.trial()
        self.edition = book()
        self.args.targets = [1]
        with self.assertRaises(ValueError):
            self.trial()
        self.args.targets = [5]
        for name in ("seal.json", "bindings.json", "readings.jsonl", "choices.jsonl", "summary.json",
                     "compare/plan.json", "compare/usage.json", "compare/external-0000.json"):
            path = root / name
            backup = path.rename(self.root / "backup")
            with self.subTest(missing=name), self.assertRaises(ValueError):
                self.trial()
            backup.rename(path)
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            with self.subTest(tampered=name), self.assertRaises(ValueError):
                self.trial()
            path.write_bytes(raw)
        self.assertFalse(self.calls)
        self.assertEqual(choice.run(self.edition, self.args), first)

    def test_recorded_failure_retry_and_replay(self):
        self.args.targets = [1]
        self.args.retry_failed = 1
        self.failures = 1
        result = self.trial()
        self.assertEqual([out for _, _, out in self.calls], ["0000", "0000-retry-1", "0001"])
        self.assertEqual(self.calls[0][:2], self.calls[1][:2])
        stats, = load(self.args.out / "compare/usage.json")
        self.assertEqual((stats["calls"], stats["failed_attempts"], stats["input_tokens"]), (3, 1, 60))
        self.args.offline = True
        self.assertEqual(choice.run(self.edition, self.args), result)
        self.assertEqual(len(self.calls), 3)

    def test_private_paths_links_and_missing_offline_root(self):
        self.args.offline = True
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.args.out.exists())
        self.args.offline = False
        self.args.out.mkdir()
        self.args.out.chmod(0o755)
        with self.assertRaises(ValueError):
            self.trial()
        self.args.out.chmod(0o700)
        original = self.args.out
        self.args.out = self.root / "link"
        self.args.out.symlink_to(original)
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.calls)
        self.args.out = original
        self.trial()
        proof = original / "summary.json"
        proof.symlink_to(proof.rename(self.root / "saved"))
        with self.assertRaises(ValueError):
            self.trial()

    def test_interrupted_execution_reuses_the_original_assignment(self):
        self.args.targets = [1]
        self.failures = 1
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse((self.args.out / "summary.json").exists())
        draw = (self.args.out / "bindings.json").read_bytes()
        self.args.offline = True
        with self.assertRaises(ValueError):
            self.trial()
        self.args.offline = False
        self.args.retry_failed = 1
        rows, _ = self.trial()
        self.assertEqual(rows[0]["outcome"], "proposal")
        self.assertEqual(draw, (self.args.out / "bindings.json").read_bytes())
        self.assertEqual(len(self.calls), 3)
        retry, = [c for c in self.calls if c[2] == "0000-retry-1"]
        self.assertEqual(retry[:2], self.calls[0][:2])

    def test_malformed_response_never_publishes_a_choice(self):
        self.args.targets = [1]
        self.alter = lambda answer, card: answer["target"].update(en=True)
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse((self.args.out / "choices.jsonl").exists())
        self.assertFalse((self.args.out / "summary.json").exists())
