"""Independent synthetic English-only preference panels and frozen review receipts."""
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
from protocol import compact, digest, load, save
import writing_review


def transcript(args, prompt, schema, timeout):
    card, = json.loads(prompt.splitlines()[-1])
    if set(card) != {"id", "a", "b", "chinese"} or card["chinese"]:
        raise AssertionError("Unexpected labeling on the private English ballot")
    n = int(card["a"][0].split()[1])
    desired = "other" if n == 5 else "preferred"
    choice = "A" if card["a"][0].startswith(desired) else "B"
    vote = dict(id=card["id"], choice={1: "tie", 2: "A", 3: "abstain"}.get(n, choice),
                reason=" " if n == 4 else "private-comment")
    events = [{"type": "thread.started"}, {"type": "turn.started"},
              {"type": "item.completed", "item": {"type": "agent_message", "text": compact({"votes": [vote]})}},
              {"type": "turn.completed", "usage": dict(input_tokens=7, cached_input_tokens=2,
                                                       output_tokens=5, reasoning_output_tokens=0)}]
    return "\n".join(map(compact, events)).encode(), 0


def prepare(root, count, model):
    panel, reviews = root / "panel", root / "reviews"
    cases, contrast, reference, keys = [], [], [], []
    for i in range(1, count + 1):
        if count == 37:
            genre, chapter, longer = "other", (i - 1) % 32 + 1, 19
        else:
            group = int(i > 22) + int(i > 44)
            genre = ("xianxia", "wuxia", "xuanhuan")[group]
            chapter, longer = group * 7 + (i - 1 - 22 * group) % 7 + 1, 64
        # A complete response can have different paragraph breaks from its rival.
        a = f"preferred\n\n{i} " + "test " * (8 + (i <= longer))
        b = f"other {i} " + "test " * (8 + (longer < i < count))
        identity = digest([i, a, b, genre])[:20]
        case = dict(id=identity, chapter=chapter, start=1, before=[], after=[], chinese=[], zh_start=1,
                    zh_focus=[1, 0], english=[a], terms=[])
        base = dict(id=identity, input=digest(case))
        cases.append(case)
        contrast.append(dict(base, english=[b], method="contrast", changed=1, status="edited"))
        reference.append(dict(base, english=[a], method="reference", changed=0, status="unchanged"))
        keys.append(dict(id=identity, chapter=chapter, genre=genre, gap=(i % 3) + 1,
                         chosen_words=len(a.split()), rejected_words=len(b.split())))
    save(panel / "cases.jsonl", cases)
    save(panel / "contrast/proposals.jsonl", reversed(contrast))
    save(panel / "reference/proposals.jsonl", reference)
    save(panel / "key.jsonl", reversed(keys))
    save(reviews / "seed.json", [{"seed": "private-seed"}])
    args = SimpleNamespace(out=reviews, workers=1, effort="high", model=model, rubric="prose", batch=1,
                           abstain_invalid_batch=True)
    evaluate.review(args, cases, contrast, reference)
    return panel, reviews


class WritingReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(TemporaryDirectory()))
        with patch("inference._exec", transcript), redirect_stdout(StringIO()):
            cls.genre = prepare(cls.root / "fiction", 70, "gpt-6.3-astra")
            cls.matched = prepare(cls.root / "matched", 37, "gpt-6.2-astra")

    def test_both_reviewers_and_length_control(self):
        for paths, n, longer, prompts in ((self.genre, 70, 64, 21), (self.matched, 37, 19, 32)):
            with self.subTest(n=n):
                panel, reviews = paths
                process = subprocess.run([sys.executable, "-B", Path(__file__).with_name("writing_review.py"),
                                          "--panel", panel, "--reviews", reviews], capture_output=True,
                                         text=True, check=True)
                for secret in ("private-", "preferred", str(self.root), "gpt-", load(panel / "key.jsonl")[0]["id"]):
                    self.assertNotIn(secret, process.stdout + process.stderr)
                data = json.loads(process.stdout)
                all_ = data["all"]
                self.assertEqual((all_["n"], all_["prompts"]), (n, prompts))
                self.assertEqual((all_["wins"], all_["losses"], all_["ties"]), (n - 5, 1, 1))
                self.assertEqual((all_["disagreements"], all_["abstentions"]), (1, 2))
                self.assertEqual(all_["net"], (n - 6) / n)
                self.assertEqual(all_["ci95"], load(reviews / "summary.json")[0]["ci95"])
                self.assertEqual(all_["human_agreement"], (n - 5) / n)
                self.assertEqual(all_["order_agreement_rate"], (n - 3) / (n - 2))
                self.assertEqual(all_["length_only"]["wins"], longer)
                self.assertEqual(all_["length_only"]["ties"], 1)
                self.assertEqual(all_["length_only"]["human_agreement"], longer / n)
                self.assertEqual(all_["agreement_minus_length"], (n - 5 - longer) / n)
                self.assertEqual(all_["longer_selected"], longer - 5)
                self.assertEqual(all_["shorter_selected"], n - longer)
                self.assertEqual(data["discarded"], {"batches": 2, "ballots": 2})
                for group in ("genre", "gap", "length"):
                    self.assertEqual(sum(row["n"] for row in data[group].values()), n)
                self.assertEqual(data["length"]["chosen_longer"]["n"], longer)
                self.assertEqual(data["length"]["equal"]["wins"], 1)
                self.assertIsNone(data["length"]["equal"]["ci95"])
                self.assertEqual(data["gap"]["one"]["n"], n // 3)
                expected = {"xianxia": 22, "wuxia": 22, "xuanhuan": 26} if n == 70 else {"other": 37}
                self.assertEqual({k: row["n"] for k, row in data["genre"].items()}, expected)

    def test_prompt_resampling_and_paired_difference(self):
        labels = [dict(id=i, chapter=1, length="rejected_longer") for i in range(3)]
        labels.append(dict(id=3, chapter=2, length="chosen_longer"))
        cell = writing_review._counts(labels, {0: "right", 1: "right", 2: "right", 3: "left"})
        self.assertEqual(cell["net"], 0.5)
        self.assertEqual(cell["ci95"], [-1, 1])
        self.assertEqual(cell["human_agreement_ci95"], [0, 1])
        self.assertEqual(cell["agreement_minus_length"], .5)
        self.assertEqual(cell["agreement_minus_length_ci95"], [-1, 1])
        empty = writing_review._counts([], {})
        self.assertEqual(empty["n"], 0)
        self.assertIsNone(empty["net"])
        self.assertIsNone(empty["human_agreement"])

    def reject(self, path, modify):
        saved = path.read_bytes()
        try:
            rows = [json.loads(line) for line in saved.splitlines()]
            modify(rows)
            path.write_text("".join(compact(row) + "\n" for row in rows))
            with self.assertRaisesRegex(ValueError, "^Invalid writing panel"):
                writing_review.report(*self.matched)
        finally:
            path.write_bytes(saved)

    def test_require_complete_panel_and_individual_label_binding(self):
        panel, _ = self.matched
        for filename in ("cases.jsonl", "key.jsonl", "contrast/proposals.jsonl", "reference/proposals.jsonl"):
            self.reject(panel / filename, lambda rows: rows.pop())
        for change in [dict(gap=0), dict(gap=True), dict(gap=4), dict(chosen_words=11), dict(rejected_words=False),
                       dict(genre="xianxia"), dict(genre="private-label"), dict(id="foreign"), dict(chapter=0)]:
            with self.subTest(change):
                self.reject(panel / "key.jsonl", lambda rows: rows[0].update(change))
        for change in [dict(method="reference"), dict(status="unchanged"), dict(changed=True),
                       dict(input="foreign"), dict(english=["changed"])]:
            self.reject(panel / "contrast/proposals.jsonl", lambda rows: rows[0].update(change))
        with self.assertRaises(ValueError):
            writing_review.report(panel, self.genre[1])

    def test_length_and_genre_rules_survive_consistent_row_totals(self):
        panel, _ = self.matched
        key, other = panel / "key.jsonl", panel / "contrast/proposals.jsonl"
        original = key.read_bytes(), other.read_bytes()
        try:
            labels, proposals = load(key), load(other)
            labels[0]["rejected_words"] += 2
            proposals[0]["english"][0] += " extra words"
            for path, rows in ((key, labels), (other, proposals)):
                path.write_text("".join(compact(row) + "\n" for row in rows))
            with self.assertRaises(ValueError):
                writing_review._inputs(panel)
        finally:
            key.write_bytes(original[0])
            other.write_bytes(original[1])

        panel, _ = self.genre
        key = panel / "key.jsonl"
        saved = key.read_bytes()
        try:
            labels = load(key)
            labels[0]["genre"], labels[-1]["genre"] = labels[-1]["genre"], labels[0]["genre"]
            key.write_text("".join(compact(row) + "\n" for row in labels))
            with self.assertRaises(ValueError):
                writing_review._inputs(panel)
        finally:
            key.write_bytes(saved)

    def test_require_frozen_raw_review(self):
        _, reviews = self.matched
        for filename, change in [
            ("plan.json", dict(model="other")), ("plan.json", dict(effort="low")),
            ("summary.json", dict(ci95=[0, 0])), ("summary.json", dict(agreement_rate=False)),
            ("invalid-batches.json", dict(ballots=1)), ("seed.json", dict(seed="other")),
            ("calls/0000/receipt.json", dict(seconds=999)), ("summary.json", dict(left="reference")),
        ]:
            with self.subTest(filename=filename, change=change):
                self.reject(reviews / filename, lambda rows: rows[0].update(change))
        self.reject(reviews / "ballots.jsonl", lambda rows: rows[0][1].update(reason="private-forgery"))
        self.reject(reviews / "plan.json", lambda rows: rows[0]["requests"].pop())
        self.reject(reviews / "private-keys.jsonl", lambda rows: rows[0].popitem())

    def test_failed_cli_keeps_paths_private(self):
        bad = self.root / "private-missing"
        process = subprocess.run([sys.executable, "-B", Path(__file__).with_name("writing_review.py"),
                                  "--panel", self.matched[0], "--reviews", bad], capture_output=True, text=True)
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(process.stdout, "")
        self.assertNotIn(str(self.root), process.stderr)
        self.assertFalse(bad.exists())
