"""Independent synthetic edit requests, mechanical safeguards and exact private replay."""
from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import reference_patch as repair
import evidence
from inference import InferenceError
from protocol import DATA_RULE, compact, digest, load


ENGLISH = [
    "The clerk stacked the ledgers on the upper shelf.",
    "The tide turned at noon.",
    "Mira took the ledgers down.",
    "“Copy the figures,” he said.",
    "She put them back on the lower shelf.",
    "A gull settled on the sill.",
    "The clock struck four.",
]
CHINESE = [
    "那天早上。", "职员把账本放在上层架子上。", "中午潮水转向。",
    "米拉拿下了账本。", "“抄下数字吧。”他说。", "她把账本放回上层架子。",
    "一只海鸥落在窗台上。", "时钟敲了四下。",
]
PREVIOUS = dict(english=["The ledgers were on the upper shelf."], chinese=["账本在上层架子上。"])
USAGE = dict(input_tokens=17, cached_input_tokens=3, output_tokens=2, reasoning_output_tokens=1)


def pair(first=1, second=5, previous=False):
    return dict(
        first=dict(previous=previous, en=first, zh=first if previous else first+1,
                   english="upper shelf", chinese="上层架子"),
        second=dict(previous=False, en=second, zh=second+1, english="lower shelf", chinese="上层架子"),
    )


def snapshot(root):
    return {p.relative_to(root): (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
            for p in (root, *root.rglob("*"))}


class PatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.edition = dict(previous=deepcopy(PREVIOUS), english=ENGLISH.copy(), chinese=CHINESE.copy(),
                            control=[f"hidden-control-{i}" for i in range(len(ENGLISH))])
        self.root = self.tmp / "hidden-run"
        self.args = Namespace(out=self.root, model="gpt-6.3-astra", effort="high", workers=1,
                              offline=False, retry_failed=0, pairs=[pair()])
        self.calls = []
        self.change = lambda n, answer: None
        self.fail_at = None
        self.enterContext(patch("inference._exec", self.transcript))

    def answer(self, prompt):
        card = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append((prompt, card))
        if len(self.calls) == self.fail_at:
            raise InferenceError("hidden-provider-error")
        response = dict(id=card["id"], choice="second", number=5, before="lower", after="upper",
                        first_cue="上层", second_cue="上层架子", reason="Both mentions indicate the upper shelf.")
        self.change(len(self.calls) - 1, response)
        return response

    def transcript(self, args, prompt, schema, timeout):
        self.assertEqual(json.loads(schema), repair.SCHEMA)
        self.assertEqual(args[args.index("-m") + 1], self.args.model)
        self.assertIn(f'model_reasoning_effort="{self.args.effort}"', args)
        events = [dict(type="thread.started"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=compact(self.answer(prompt)))),
                  dict(type="turn.completed", usage=USAGE)]
        return "\n".join(map(compact, events)).encode(), 0

    def runner(self, prompt, schema, out, **kwargs):
        return dict(answer=self.answer(prompt), seconds=1, cached=False, usage=USAGE)

    def check(self, runner=None):
        return repair.run(self.edition, self.args, runner)

    def rejected(self):
        before = len(self.calls)
        with self.assertRaises(ValueError) as exc:
            self.check()
        self.assertEqual(len(self.calls), before)
        for value in ("hidden-", str(self.root), ENGLISH[0], CHINESE[0]):
            self.assertNotIn(value, self.log.getvalue() + str(exc.exception))

    def empty(self, row, status="withheld"):
        self.assertEqual(set(row), {"index", "status", "number", "before", "after", "text", "reason"})
        self.assertEqual((row["status"], row["number"]), (status, 0))
        self.assertEqual((row["before"], row["after"], row["text"]), ("", "", ""))
        self.assertTrue(row["reason"].strip())

    def test_complete_context_one_request_per_pair_no_control_or_prior_edits(self):
        self.args.pairs.append(pair(previous=True))
        original = deepcopy(self.edition)
        rows, counts = self.check()
        self.assertEqual(counts, dict(n=2, proposed=2, unchanged=0, withheld=0))
        self.assertEqual(self.edition, original)
        self.assertEqual(len({card["id"] for _, card in self.calls}), 2)
        for i, (prompt, card) in enumerate(self.calls):
            self.assertIn(DATA_RULE, prompt)
            self.assertNotIn("hidden-", prompt)
            self.assertNotIn(str(self.tmp), prompt)
            self.assertNotIn("Both mentions indicate", prompt)
            self.assertEqual(set(card), {"id", "previous", "current", "first", "second"})
            self.assertEqual(card["first"], self.args.pairs[i]["first"])
            self.assertEqual(card["second"], self.args.pairs[i]["second"])
            for label, book in (("previous", PREVIOUS), ("current", self.edition)):
                expected = {lang: [[n, line] for n, line in enumerate(book[lang], 1)]
                            for lang in ("english", "chinese")}
                self.assertEqual(card[label], expected)
            self.assertEqual(rows[i], dict(index=i, status="proposed", number=5, before="lower", after="upper",
                                           text="She put them back on the upper shelf.",
                                           reason="Both mentions indicate the upper shelf."))
        self.assertEqual(load(self.root / "patches.jsonl"), rows)
        self.assertEqual(evidence.inventory(self.root)["calls"], 2)
        self.assertNotIn("hidden-", self.log.getvalue())
        self.assertTrue(all(p.stat().st_mode & 0o077 == 0 for p in (self.root, *self.root.rglob("*"))))

    def test_first_current_endpoint_without_a_previous_chapter(self):
        self.edition["previous"] = None
        for n in (1, 5):
            self.edition["chinese"][n] = self.edition["chinese"][n].replace("上层", "下层")
        for a in self.args.pairs[0].values():
            a["chinese"] = "下层架子"
        self.change = lambda n, answer: answer.update(choice="first", number=1, before="upper", after="lower",
                                                     first_cue="下层", second_cue="下层",
                                                     reason="The first location differs from both source mentions.")
        rows, summary = self.check()
        self.assertIsNone(self.calls[0][1]["previous"])
        self.assertEqual(summary["proposed"], 1)
        self.assertEqual(rows[0]["text"], ENGLISH[0].replace("upper", "lower"))
        self.assertEqual(rows[0]["number"], 1)

    def test_uncertainty_no_change_and_inconsistent_no_change(self):
        self.args.pairs.append(pair(previous=True))

        def change(i, answer):
            if i:
                answer.update(choice="uncertain")
            else:
                answer.update(choice="unchanged", number=0, before="", after="", first_cue="", second_cue="",
                              reason="The source leaves either reading open.")

        self.change = change
        rows, counts = self.check()
        self.empty(rows[0], "unchanged")
        self.empty(rows[1])
        self.assertEqual(counts, dict(n=2, proposed=0, unchanged=1, withheld=1))
        self.args.out = self.tmp / "another"
        self.change = lambda i, answer: answer.update(choice="unchanged")
        self.assertEqual(self.check()[1]["withheld"], 2)

    def test_reject_missing_or_irrelevant_chinese_evidence_and_foreign_targets(self):
        self.args.pairs = [pair(previous=True)]
        corrections = [
            dict(number=1, choice="first", before="upper", after="lower"),
            dict(number=4), dict(number=0), dict(id="hidden-foreign"),
            dict(first_cue=""), dict(second_cue="。"), dict(first_cue="放回"),
            dict(second_cue="账本"), dict(first_cue="在上层架子 "), dict(second_cue="假"),
            dict(reason=""), dict(reason="hidden\nreason"), dict(reason="<script>run()</script>"),
            dict(number=True), dict(extra="hidden-answer"), dict(choice="speculative"),
        ]
        for i, correction in enumerate(corrections):
            self.args.out = self.tmp / str(i)
            self.change = lambda n, answer: answer.update(**correction)
            with self.subTest(correction=correction):
                rows, counts = self.check(self.runner)
                self.empty(rows[0])
                self.assertEqual(counts["withheld"], 1)
                saved = load(self.args.out / "responses.jsonl")[0]
                self.assertEqual(saved["answer"] | correction, saved["answer"])

    def test_invalid_pairs_and_editions_precede_all_requests(self):
        good = pair()
        bad = [
            [good, deepcopy(good)], [good] * 9, None, (good,),
            [good | {"reason": "hidden-allegation"}], [good | {"target": 5}],
            [dict(first=good["second"], second=good["first"])],
            [dict(first=good["first"], second=good["first"])],
            [dict(first=good["first"], second=pair(previous=True)["first"])],
        ]
        for change in (dict(en=0), dict(zh=-1), dict(en=True), dict(previous=1), dict(chinese="错"),
                       dict(english="helf"), dict(english="."), dict(english=""), dict(score=9)):
            bad.append([good, good | {"first": good["first"] | change}])
        bad.append([good, good | {"first": good["first"] | {"english": "upper"}}])
        for pairs in bad:
            with self.subTest(pairs=pairs), patch.object(self.args, "pairs", pairs):
                self.rejected()
        for change in (dict(chinese=["字" * 40_001]), dict(english=[]), dict(control=["a"]),
                       dict(english=["a" * 80_001] + ENGLISH[1:]), dict(previous=PREVIOUS | dict(grade=0)),
                       dict(previous={"english": [" "], "chinese": ["字"]}), dict(method="hidden")):
            with patch.dict(self.edition, change):
                self.rejected()
        with patch.dict(self.edition, previous=None), patch.object(self.args, "pairs", [pair(previous=True)]):
            self.rejected()
        for key, value in (("workers", True), ("offline", 1), ("model", "hidden/model"), ("retry_failed", 5)):
            with patch.object(self.args, key, value):
                self.rejected()
        self.assertFalse(self.root.exists())

    def test_unrelated_changes_partial_words_multiple_locations_and_quote_boundaries(self):
        for text, anchor, old, new in (
            ("The red boat at a tired pier.", "red", "tired", "quiet"),
            ("The red boat at a pier.", "red boat", "red boat at a pier", "red boat at a dock"),
            ("“Go,” he said.", "Go", "“Go", "Stop“"),
            ("“Go,” he said.", "Go", "“Go", "Stop"),
            ("“Blue,” she said, “red.”", "Blue", "Blue,” she said, “red", "Red,” he said, “blue"),
            ("The bridge fell.", "bridge", "bridge", "“gate”"),
            ("She called Mara's name.", "Mara", "Mara", "Maya"),
            ("His steel-blue coat.", "steel", "steel", "dark"),
            ("A fish swam.", "fish", "ish", "rog"),
            ("Left or right? Left.", "Left", "Left", "Right"),
            ("A red lamp.", "lamp", "lamp", "lamp"),
            ("A red lamp.", "lamp", "lamp.", "lamp!"),
            ("A red lamp.", "lamp", "red lamp", "a b c d e f g"),
            ("A red lamp.", "lamp", "lamp", "x" * 97),
            ("The <span> is here.", "span", "span", "script"),
            ("Go to htps://example.invalid", "htps", "htps", "https"),
            ("Try [red](blue).", "red", "red", "green"),
        ):
            with self.subTest(text=text, before=old, after=new):
                self.assertIsNone(repair._replace(text, anchor, old, new))

    def test_edit_preserves_surrounding_text_and_contractions(self):
        for text, cue, before, after, expected in (
            ("“Go,” she said.", "Go", "“Go,”", "“Come,”", "“Come,” she said."),
            ("She won't go.", "won't", "won't", "wouldn't", "She wouldn't go."),
            ("The ledgers.", "ledgers", "ledgers", "red ledgers", "The red ledgers."),
            ("She saw the cart.", "the cart", "the cart", "her cart", "She saw her cart."),
            ("There were 12.", "12", "12", "15", "There were 15."),
        ):
            self.assertEqual(repair._replace(text, cue, before, after), expected)

    def test_span_controls_markup_and_whitespace_tricks(self):
        changes = [
            "", " ", " Upper", "Upper ", "the  upper", "up\tper", "up\rper", "up\nper", "up\0per",
            "up\u00a0per", "up\u200bper", "up\u202eper", "up\u2066per", "up\u2028per", "up\u2029per",
            "upper\ufe0f", "upper字", "upper\U00020000", "upper<tag>", "upper＜tag＞", "[upper](link)",
            "upper &lt;", "**upper**", "upper\x60code\x60", "https://host/path",
        ]
        for change in changes:
            with self.subTest(after=change):
                self.assertIsNone(repair._replace(ENGLISH[4], "lower shelf", "lower", change))

    def test_upper_pair_bound_independent_positions_and_replay(self):
        self.args.pairs = []
        for i in range(8):
            at = i + 1
            self.edition["english"].append(ENGLISH[4])
            self.edition["chinese"].append(CHINESE[5])
            self.edition["control"].append(f"hidden-final-{i}")
            self.args.pairs.append(pair(1, 7 + at))
        self.change = lambda i, answer: answer.update(number=i + 8)
        rows, counts = self.check()
        self.assertEqual(counts["proposed"], 8)
        self.assertEqual([r["index"] for r in rows], list(range(8)))
        self.assertEqual([r["number"] for r in rows], list(range(8, 16)))
        self.assertEqual(len({card["id"] for _, card in self.calls}), 8)
        self.args.offline = True
        self.args.workers = 3
        self.assertEqual(self.check(), (rows, counts))

    def test_zero_pairs_skip_calls_and_preserve_immutable_empty_records(self):
        self.args.pairs = []
        result = self.check()
        self.assertEqual(result, ([], dict(n=0, proposed=0, unchanged=0, withheld=0)))
        self.assertFalse((self.root / "edit").exists())
        before = snapshot(self.root)
        self.args.offline = True
        self.assertEqual(self.check(), result)
        self.assertFalse(self.calls)
        self.assertEqual(snapshot(self.root), before)

    def test_full_read_only_replay_and_identity_binding(self):
        original = self.check()
        before = snapshot(self.root)
        self.args.offline = True
        with patch("inference._exec") as execute, patch("baseline.resume") as resume:
            self.assertEqual(self.check(self.runner), original)
            execute.assert_not_called()
            resume.assert_not_called()
        self.assertEqual(snapshot(self.root), before)
        with patch.dict(self.edition, control=ENGLISH):
            self.rejected()
        with patch.dict(self.edition, previous=None):
            self.rejected()
        with patch.object(self.args, "pairs", [pair(previous=True)]):
            self.rejected()
        with patch.object(self.args, "model", "different"):
            self.rejected()
        self.assertEqual(snapshot(self.root), before)

    def test_damage_blocks_replay_and_never_regenerates_a_completed_request(self):
        self.check()
        self.args.offline = True
        for name in ("bindings.json", "responses.jsonl", "patches.jsonl", "summary.json",
                     "edit/usage.json", "edit/plan.json", "edit/calls/0000/receipt.json"):
            path = self.root / name
            moved = path.rename(self.tmp / "saved")
            self.rejected()
            self.assertFalse(path.exists())
            moved.rename(path)
            original = path.read_bytes()
            path.write_bytes(b"{}\n")
            self.rejected()
            self.assertEqual(path.read_bytes(), b"{}\n")
            path.write_bytes(original)
        receipt = self.root / "edit/calls/0000/receipt.json"
        row, = load(receipt)
        row.pop("sha256")
        row["request_sha256"] = "0" * 64
        row["sha256"] = digest(row)
        receipt.write_text(compact(row) + "\n")
        self.args.offline = False
        self.rejected()

    def test_failed_attempt_needs_explicit_retry_and_exact_offline_replay(self):
        self.fail_at = 1
        with self.assertRaises(ValueError):
            self.check()
        path = self.root / "edit/calls/0000/receipt.json"
        failure = path.read_bytes()
        self.rejected()
        self.args.retry_failed = 1
        result = self.check()
        self.assertEqual(path.read_bytes(), failure)
        self.assertEqual(evidence.inventory(self.root)["failed_attempts"], 1)
        self.args.retry_failed = 0
        self.args.offline = True
        self.assertEqual(self.check(), result)
        self.assertEqual(len(self.calls), 2)

    def test_private_output_and_no_live_fallback(self):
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
        (self.root / "edit").symlink_to(self.tmp)
        self.rejected()
        (self.root / "edit").unlink()
        self.check(self.runner)
        self.args.offline = True
        self.rejected()


    def test_limit_checked_after_substitution_and_before_request(self):
        self.edition["english"][-1] += "a" * (80_000 - sum(map(len, self.edition["english"])))
        self.edition["chinese"][-1] += "字" * (40_000 - sum(map(len, self.edition["chinese"])))
        self.args.pairs.append(pair(previous=True))
        self.change = lambda i, answer: answer.update(after="topmost") if i else None
        rows, counts = self.check()
        self.assertEqual(counts["proposed"], 1)
        self.empty(rows[1])
        self.edition["chinese"][-1] += "字"
        self.args.out = self.tmp / "oversize"
        self.rejected()
        self.assertFalse(self.args.out.exists())

    def test_changing_pair_while_reading_prevents_publication(self):
        self.change = lambda i, answer: self.args.pairs.clear()
        with self.assertRaises(ValueError):
            self.check()
        self.assertTrue((self.root / "edit/calls/0000/receipt.json").is_file())
        for name in ("patches.jsonl", "responses.jsonl", "summary.json"):
            self.assertFalse((self.root / name).exists())
