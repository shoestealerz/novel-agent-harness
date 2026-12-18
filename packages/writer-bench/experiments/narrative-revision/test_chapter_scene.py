"""Synthetic continuous readings with controlled responses at the CLI boundary."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import chapter_scene as scene
import cases
import edit
import evidence
from inference import InferenceError
from protocol import DATA_RULE, compact, digest, load, save
from witness import HAN


ENGLISH = ["The light faded.", "She folded the letter.", "“Will you come?”",
           "A bell rang. 钟", "“Perhaps.”", "The light faded."]
CHINESE = ["日落了。", "她把信折起来。", "你来吗？", "钟响了。", "也许吧。", "天暗下来。", "尾声。"]
FIRST = ["Dusk fell.", *ENGLISH[1:]]
SECOND = ["Dusk came quietly.", *ENGLISH[1:4], "“I might.”", ENGLISH[-1]]
USAGE = dict(input_tokens=31, cached_input_tokens=4, output_tokens=3, reasoning_output_tokens=1)


class SceneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.seen = []
        self.mutate = lambda n, card, vote: None
        self.fail_call = None
        self.enterContext(patch("inference._exec", self.transcript))
        self.serial = 0
        self.prepare()

    def prepare(self, *, prior=True, right=SECOND):
        self.serial += 1
        self.root = self.tmp / f"hidden-{self.serial}"
        self.cmd = []
        for name in ("cases", "chapters", "left", "right", "out"):
            self.cmd.extend(["--" + name, str(self.root / name)])
        self.args = scene.parser().parse_args([*self.cmd, "--workers", "1"])
        book = dict(chapter=2 if prior else 1, english=ENGLISH.copy(), chinese=CHINESE.copy(), grade="hidden-grade")
        books = [book]
        if prior:
            books.insert(0, dict(chapter=1, english=["hidden-previous"], chinese=["前文。"]))
        windows = []
        for focus, (a, b) in zip(cases.pick(book, full=True, breaks=[2, 4]),
                                 ((1, 2), (3, 4), (4, 6)), strict=True):
            alignment = dict(id=focus["id"], first=a, last=b, first_cue=CHINESE[a - 1], last_cue=CHINESE[b - 1],
                             confidence="partial" if a == 4 else "clear", note="hidden-alignment")
            windows.append(cases.align(focus, CHINESE, alignment, []))

        def version(lines, name):
            rows = []
            for case in reversed(windows):
                start = case["start"] - 1
                item = edit.render(case, dict(english=lines[start:start + len(case["english"])]), name)
                rows.append(dict(item, evidence="hidden-evidence", rationale="hidden-judgment", score=718))
            return rows

        self.inputs = dict(cases=windows, chapters=books, left=version(FIRST, "hidden-prior"),
                           right=version(right, "hidden-candidate"))
        for key, rows in self.inputs.items():
            save(getattr(self.args, key), rows)

    def answer(self, prompt):
        card = json.loads(prompt.rsplit("\n", 1)[1])
        self.seen.append((prompt, card))
        n = len(self.seen)
        if self.fail_call == n:
            raise InferenceError("hidden-provider-error")
        # Favor the first underlying text in English and the other against the source.
        target = SECOND if "chinese" in card else FIRST
        choice = "A" if card["A"][0] == target[0] else "B"
        vote = dict(id=card["id"], choice=choice, reason="hidden-rationale",
                    a_anchors=[card["A"][0], "bell rang", "light faded"],
                    b_anchors=[card["B"][0], "letter"])
        self.mutate(n, card, vote)
        return vote

    def transcript(self, args, prompt, schema, timeout):
        self.assertEqual(json.loads(schema), scene.SCHEMA)
        self.assertEqual(args[args.index("-m") + 1], "gpt-6.3-astra")
        self.assertIn('model_reasoning_effort="high"', args)
        events = [dict(type="thread.started"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=compact(self.answer(prompt)))),
                  dict(type="turn.completed", usage=USAGE)]
        return "\n".join(map(compact, events)).encode(), 0

    def rejected(self):
        before = len(self.seen)
        with self.assertRaises(ValueError) as exc:
            scene.run(self.args)
        self.assertEqual(before, len(self.seen))
        self.assertNotIn("hidden-", str(exc.exception) + self.log.getvalue())

    def test_independent_orders_entire_chapter_no_window_metadata(self):
        result = scene.run(self.args)
        self.assertEqual(set(result), {"prose", "fidelity"})
        self.assertEqual(result["prose"]["left"], 1)
        self.assertEqual(result["fidelity"]["right"], 1)
        for axis in result.values():
            self.assertTrue(all(type(x) is int for x in axis.values()))
            self.assertEqual(axis["n"], 1)
            self.assertNotIn("ci95", axis)
        self.assertEqual(len({card["id"] for _, card in self.seen}), 4)
        for i, (prompt, card) in enumerate(self.seen):
            self.assertIn(DATA_RULE, prompt)
            self.assertNotRegex(prompt, r"hidden-|718|前文|zh_focus|window|alignment")
            self.assertNotIn(str(self.root), prompt)
            self.assertNotIn(card["id"], {r["id"] for r in self.inputs["cases"]})
            if i < 2:
                self.assertIsNone(HAN.search(prompt))
                self.assertEqual(set(card), {"id", "A", "B"})
                expected = [[HAN.sub("[…]", p) for p in lines] for lines in (FIRST, SECOND)]
            else:
                self.assertEqual(set(card), {"id", "A", "B", "chinese"})
                self.assertEqual(card["chinese"], CHINESE)
                expected = [FIRST, SECOND]
            self.assertCountEqual([card["A"], card["B"]], expected)
            if i % 2:
                first = self.seen[i - 1][1]
                self.assertEqual((card["A"], card["B"]), (first["B"], first["A"]))
        logs = load(self.args.out / "judgments.jsonl")
        self.assertEqual([record["outcome"] for record in logs], ["left", "right"])
        for record in logs:
            for reading in record["readings"]:
                self.assertEqual(reading["matches"]["A"], [[1], [4], [6]])
                self.assertEqual(reading["errors"], [])
                self.assertEqual(reading["answer"]["reason"], "hidden-rationale")
        self.assertNotIn("hidden-", self.log.getvalue() + compact(result))
        self.assertEqual(evidence.inventory(self.args.out)["calls"], 4)
        self.assertTrue(all(not p.stat().st_mode & 0o077 for p in self.args.out.rglob("*")))

    def test_identity_and_embedded_han_only_difference(self):
        self.prepare(prior=False, right=FIRST)
        original = scene.run(self.args)
        self.assertEqual([s["identical"] for s in original.values()], [1, 1])
        self.assertFalse((self.args.out / "reading").exists())
        self.args.offline = True
        self.assertEqual(scene.run(self.args), original)
        self.assertFalse(self.seen)
        other = FIRST.copy()
        other[3] = "A bell rang. 铃"
        self.prepare(right=other)
        result = scene.run(self.args)
        self.assertEqual(result["prose"]["identical"], 1)
        self.assertEqual(result["fidelity"]["identical"], 0)
        self.assertEqual(len(self.seen), 2)
        self.assertTrue(all("chinese" in card for _, card in self.seen))

    def test_abstain_on_invalid_support_on_either_side(self):
        def mutate(n, card, vote):
            chosen = vote["choice"]
            other = "B" if chosen == "A" else "A"
            if n == 1:
                vote[chosen.lower() + "_anchors"] = []
            elif n == 2:
                vote[other.lower() + "_anchors"] = [card[chosen][0]]
            elif n == 3:
                vote.update(choice="tie", a_anchors=[card["A"][0], "not in this reading"])
            else:
                vote.update(choice="uncertain", b_anchors=[])

        self.mutate = mutate
        result = scene.run(self.args)
        for axis in result.values():
            self.assertEqual((axis["abstain"], axis["both_abstain"]), (1, 1))
            self.assertEqual(axis["unmatched_anchor"], 1)
        self.assertEqual(result["prose"]["missing_support"], 1)
        self.assertEqual(result["prose"]["invalid_votes"], 2)
        self.assertEqual(result["fidelity"]["invalid_votes"], 1)
        self.assertEqual(result["fidelity"]["uncertain_votes"], 1)
        self.assertIn("not in this reading", (self.args.out / "judgments.jsonl").read_text())

    def test_masks_rationale_excess_and_wrong_public_ids(self):
        def mutate(n, card, vote):
            if n == 1:
                vote["a_anchors"] = ["bell rang. […]", "bell rang. 钟", "ell", "."]
            elif n == 2:
                vote["id"] = "hidden-foreign"
            elif n == 3:
                vote["reason"] = "  "

        self.mutate = mutate
        result = scene.run(self.args)
        for key in ("unmatched_anchor", "too_many_anchors", "foreign_id"):
            self.assertEqual(result["prose"][key], 1)
        self.assertEqual(result["fidelity"]["missing_reason"], 1)
        self.assertEqual(result["fidelity"]["one_abstain"], 1)
        vote = load(self.args.out / "judgments.jsonl")[0]["readings"][0]
        self.assertEqual(vote["matches"]["A"], [[], [], [], []])

    def test_ties_opposition_and_single_tie_remain_distinct(self):
        self.mutate = lambda n, card, vote: vote.update(choice="A" if n <= 2 else "tie")
        result = scene.run(self.args)
        self.assertEqual((result["prose"]["disagreement"], result["prose"]["opposed"]), (1, 1))
        self.assertEqual(result["fidelity"]["tie"], 1)
        self.prepare(prior=False)
        self.mutate = lambda n, card, vote: vote.update(choice="tie") if n % 2 else None
        result = scene.run(self.args)
        self.assertTrue(all(row["split_tie"] == row["disagreement"] == 1 for row in result.values()))

    def test_invalid_chapters_cases_proposals_and_order_fail_before_execution(self):
        bad = [
            ("chapters", lambda r: r.insert(0, r[0])),
            ("chapters", lambda r: r[0].update(chapter=2)),
            ("chapters", lambda r: r[1]["english"].__setitem__(0, "Different.")),
            ("chapters", lambda r: r[1]["chinese"].__setitem__(0, "其他。")),
            ("cases", lambda r: r.reverse()),
            ("cases", lambda r: r.pop()),
            ("cases", lambda r: r[1].update(start=1)),
            ("cases", lambda r: r[0].update(chapter=1)),
            ("cases", lambda r: r[0]["alignment"].update(first_cue="其他。")),
            ("cases", lambda r: r[1]["alignment"].update(confidence="uncertain")),
            ("cases", lambda r: r[1]["alignment"].update(id="foreign")),
            ("left", lambda r: r[0].update(id=r[1]["id"])),
            ("left", lambda r: r[0].update(status="invalid")),
            ("right", lambda r: r[1].update(input=digest({}))),
            ("right", lambda r: r[0].update(changed=True)),
            ("right", lambda r: r[1]["english"].append("Extra.")),
            ("right", lambda r: r[0]["english"].__setitem__(0, "Bad\nlayout.")),
            ("right", lambda r: [item.update(method="hidden-prior") for item in r]),
            ("right", lambda r: [item.update(method="../hidden") for item in r]),
        ]
        for n, (key, mutation) in enumerate(bad):
            data = deepcopy(self.inputs[key])
            mutation(data)
            path = self.root / f"bad-{n}"
            save(path, data)
            with self.subTest(n=n), patch.object(self.args, key, path):
                self.rejected()
        self.assertFalse(self.args.out.exists())

    def test_replay_tampering_and_no_replacement(self):
        result = scene.run(self.args)
        root = self.args.out
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file()}
        self.args.offline = True
        with patch("inference._exec") as execute:
            self.assertEqual(scene.run(self.args, self.fail_on_call), result)
            execute.assert_not_called()
        self.assertTrue(all((p.read_bytes(), p.stat().st_mtime_ns) == data for p, data in before.items()))
        for name in ("bindings.json", "private-keys.jsonl", "summary.json", "judgments.jsonl",
                     "reading/calls/0001/receipt.json", "reading/usage.json", "reading/plan.json"):
            path = root / name
            moved = path.rename(self.tmp / "saved")
            self.rejected()
            self.assertFalse(path.exists())
            moved.rename(path)
            path.write_bytes(b"{}\n")
            self.rejected()
            self.assertEqual(path.read_bytes(), b"{}\n")
            path.write_bytes(before[path][0])
        self.args.offline = False
        (root / "reading/calls/0000/receipt.json").unlink()
        self.rejected()

    def test_recomputed_checksum_cannot_replace_original_request_or_response(self):
        expected = scene.run(self.args)
        self.args.offline = True
        path = self.args.out / "reading/calls/0000/receipt.json"
        raw = path.read_bytes()
        for change in ("request", "answer"):
            entry, = load(path)
            entry.pop("sha256")
            if change == "request":
                entry["request_sha256"] = "0" * 64
            else:
                entry["answer"]["reason"] = "hidden-forged"
            entry["sha256"] = digest(entry)
            path.write_text(compact(entry) + "\n")
            with self.subTest(change=change):
                self.rejected()
                self.assertEqual(load(path), [entry])
                self.assertEqual(load(self.args.out / "summary.json"), [expected])
            path.write_bytes(raw)
        self.assertEqual(scene.run(self.args), expected)

    def test_distinct_runs_use_fresh_keys_and_labels(self):
        scene.run(self.args)
        first = self.args.out
        self.args.out = self.root / "other"
        scene.run(self.args)
        self.assertEqual(len({card["id"] for _, card in self.seen}), 8)
        self.assertNotEqual(load(first / "bindings.json")[0]["seed"],
                            load(self.args.out / "bindings.json")[0]["seed"])

    def fail_on_call(self, *args, **kwargs):
        self.fail("Unexpected runner invocation")

    def test_earlier_context_and_model_are_bound_but_worker_count_can_change(self):
        first = scene.run(self.args)
        self.args.workers = 2
        self.assertEqual(scene.run(self.args, self.fail_on_call), first)
        self.assertEqual(len(self.seen), 4)
        books = deepcopy(self.inputs["chapters"])
        books[0]["english"] = ["Another day."]
        changed = self.root / "other"
        save(changed, books)
        for field, value in (("chapters", changed), ("model", "other"), ("effort", "xhigh"),
                             ("workers", True), ("retry_failed", 5), ("offline", 1)):
            with self.subTest(field=field), patch.object(self.args, field, value):
                self.rejected()

    def test_retry_history_and_cli_redaction(self):
        self.fail_call = 4
        with self.assertRaises(ValueError):
            scene.run(self.args)
        self.rejected()
        self.args.retry_failed = 1
        expected = scene.run(self.args)
        self.assertEqual(len(self.seen), 5)
        self.assertEqual(evidence.inventory(self.args.out)["failed_attempts"], 1)
        cmd = [sys.executable, "-B", str(Path(__file__).with_name("chapter_scene.py")), *self.cmd, "--offline"]
        env = dict(os.environ, LITERARY_CODEX_BIN=str(self.tmp / "hidden-unavailable"))
        for extra in ([], ["--hidden-flag"], ["--cases", str(self.args.right)]):
            response = subprocess.run(cmd + extra, capture_output=True, text=True, env=env, timeout=15)
            self.assertEqual(response.returncode == 0, not extra)
            for secret in ("hidden-", str(self.tmp), "Traceback", "Dusk", "钟响"):
                self.assertNotIn(secret, response.stdout + response.stderr)
            if not extra:
                self.assertEqual(json.loads(response.stdout.splitlines()[-1]), expected)

    def test_links_privacy_and_injected_runner(self):
        self.args.offline = True
        self.rejected()
        self.assertFalse(self.args.out.exists())
        self.args.offline = False
        link = self.root / "link"
        link.symlink_to(self.args.left)
        with patch.object(self.args, "left", link):
            self.rejected()
        self.args.left.chmod(0o644)
        self.rejected()
        self.args.left.chmod(0o600)
        self.args.out.mkdir(mode=0o700)
        (self.args.out / "reading").symlink_to(self.root)
        self.rejected()
        (self.args.out / "reading").unlink()

        def runner(prompt, schema, out, **kwargs):
            return dict(answer=self.answer(prompt), cached=False, usage=USAGE, seconds=1)

        summary = scene.run(self.args, runner)
        self.assertEqual(summary["prose"]["left"], 1)
        self.args.offline = True
        self.rejected()
