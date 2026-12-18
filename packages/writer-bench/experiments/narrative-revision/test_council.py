"""Offline whole-passage selection on synthetic complete readings."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import council
from edit import publish, render
from inference import _check
from protocol import DATA_RULE, compact, digest, load, save
from test_workshop import example


USAGE = dict(input_tokens=5, cached_input_tokens=0, output_tokens=2, reasoning_output_tokens=1)
METHODS = ("fourth", "reprise", "witness")


def reading(i):
    return [f"v{i} he opened the Blue Gate.", f"v{i} the lamp went out."]


class CouncilTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.args = council.parser().parse_args([
            "--cases", str(self.root / "cases"), "--chapters", str(self.root / "chapters"),
            "--draft", str(self.root / "draft"), "--upstream", "fourth", "--out", str(self.root / "out"),
            "--one", str(self.root / "one"), "--two", str(self.root / "two"), "--workers", "1",
        ])
        self.calls = []
        self.ranks = {"forward": (2, 1, 3), "reverse": (2, 1, 3), "check": (1, 1, 1)}
        self.problems = []
        self.alter = lambda stage, reply: None

    def prepare(self, groups=((0, 1, 2),), replacement=None):
        self.cases, chapters, drafts = [], [], [[], [], []]
        for n, group in enumerate(groups, 1):
            case, chapter, _ = example(n)
            case.update(english=["hidden-early.", "An old lamp."], zh_focus=[2, 3],
                        chinese=["夜深。", "他推开青门。", "灯灭了。", "雨落。"])
            case["alignment"].update(last=3, last_cue="灯灭")
            chapter.update(english=["Night. 密", *case["english"], "Rain fell."],
                           chinese=[*case["chinese"], "后" * 4000])
            self.cases.append(case)
            chapters.append(chapter)
            for i, code in enumerate(group):
                text = reading(code)
                if i == 1 and replacement:
                    text[1] = replacement
                row = render(case, {"english": text}, METHODS[i])
                row.update(score="hidden-score", reason="hidden-reason", evidence=["hidden-evidence"])
                if i == 0:
                    row["protected"] = [{"number": 2, "expressions": ["lamp"]}]
                drafts[i].append(row)
        save(self.args.chapters, chapters)
        for path, rows in zip((self.args.draft, self.args.one, self.args.two), drafts, strict=True):
            save(path, reversed(rows))

    def answer(self, stage, prompt):
        card, = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append((stage, prompt, card))
        versions = {}
        for row in card["readings"]:
            first = row["english"][0]
            line = first[1] if stage == "check" else first
            versions[row["id"]] = int(line[1])
        grades = self.ranks[stage]
        order = sorted({grades[i] for i in versions.values()})
        reply = dict(id=card["id"], ranks=[])
        for label, i in reversed(versions.items()):
            rank = dict(id=label, rank=order.index(grades[i]) + 1)
            if stage == "check":
                rank["cues"] = [dict(number=n, cue="推开" if n == 1 else "灯灭") for n in reversed(card["numbers"])]
            reply["ranks"].append(rank)
        if stage == "check":
            reply["problems"] = [dict(number=1, cue="推开", levels=[
                dict(id=label, severity=levels[i]) for label, i in reversed(versions.items())
            ]) for levels in self.problems]
        self.alter(stage, reply)
        return {"passages": [reply]}

    def trial(self):
        def runner(prompt, schema, out, **kwargs):
            _check(schema)
            return dict(answer=self.answer(out.parent.parent.name, prompt), seconds=1, usage=USAGE, cached=False)

        self.args.out = self.root / f"trial-{len(self.calls)}"
        return council.process(self.cases, self.args, runner)

    def test_independent_labels_reversal_privacy_and_deduplication(self):
        self.prepare(((0, 1, 2), (0, 1, 1), (0, 0, 0)))
        self.assertEqual((self.args.batch, self.args.effort), (1, "high"))
        rows = self.trial()
        self.assertEqual([r["english"] for r in rows], [reading(1), reading(1), reading(0)])
        self.assertEqual([r["method"] for r in rows], ["council"] * 3)
        self.assertEqual([s for s, _, _ in self.calls], ["forward"] * 2 + ["reverse"] * 2 + ["check"] * 2)
        seen, faces = set(), {}
        for stage, prompt, card in self.calls:
            self.assertIn(DATA_RULE, prompt)
            self.assertNotRegex(prompt, "hidden-|fourth|reprise|witness")
            keys = [card["id"], *(v["id"] for v in card["readings"])]
            self.assertEqual(len(set(keys)), len(keys))
            self.assertFalse(seen.intersection(keys))
            seen.update(keys)
            if stage == "check":
                self.assertEqual(card["zh_focus"], ["他推开青门。", "灯灭了。"])
                self.assertEqual(card["zh_after"], ["雨落。", "后" * 4000])
                self.assertEqual(card["numbers"], [1, 2])
            else:
                self.assertFalse(council.HAN.search(prompt))
                self.assertEqual(set(card), {"id", "en_before", "en_after", "readings"})
                self.assertEqual(card["en_before"], ["Night. […]"])
                faces[stage, len(card["readings"])] = [v["english"] for v in card["readings"]]
        for n in (2, 3):
            self.assertEqual(faces["forward", n], faces["reverse", n][::-1])
        decisions = load(self.args.out / "decisions.jsonl")
        self.assertEqual(decisions[1]["origins"], ["reprise", "witness"])
        self.assertEqual(decisions[2]["origins"], list(METHODS))
        self.assertEqual(decisions[2]["replies"], {})
        self.assertEqual(decisions[0]["proposal"], digest(rows[0]))
        self.assertNotRegex(self.log.getvalue(), "hidden-|Gate|推开")

    def test_dense_ranks_and_no_loss_in_either_dimension(self):
        self.prepare()
        tied = (1, 1, 1)
        for forward, reverse, source, choice in [
            (tied, tied, tied, 0),
            ((1, 2, 3), (2, 1, 3), (2, 1, 3), 1),
            ((1, 2, 3), (2, 1, 3), tied, 0),
            ((1, 2, 3), (1, 2, 3), (2, 1, 3), 0),
            ((2, 1, 3), (2, 1, 3), (1, 2, 3), 0),
            ((3, 1, 2), (3, 2, 1), (2, 1, 1), min((1, 2), key=lambda n: digest(reading(n)))),
        ]:
            self.ranks = dict(forward=forward, reverse=reverse, check=source)
            with self.subTest(forward=forward, reverse=reverse, source=source):
                row, = self.trial()
                self.assertEqual(row["english"], reading(choice))

    def test_each_source_problem_is_a_separate_veto(self):
        self.prepare()
        self.ranks.update(forward=(3, 1, 2), reverse=(3, 1, 2))
        for levels, why in [
            (("clear", "minor", "clear"), "new_problem"),
            (("minor", "material", "minor"), "worse_problem"),
            (("minor", "uncertain", "minor"), "uncertain"),
        ]:
            # Improving the first problem cannot excuse the second.
            self.problems = [("material", "clear", "material"), levels]
            with self.subTest(levels):
                row, = self.trial()
                self.assertEqual(row["english"], reading(2))
                decision, = load(self.args.out / "decisions.jsonl")
                self.assertEqual(decision["vetoes"][1], [why])
        self.problems = [("uncertain", "clear", "clear")]
        self.assertEqual(self.trial()[0]["english"], reading(0))
        self.problems = [("clear", "minor", "clear")]
        self.alter = lambda stage, reply: reply["problems"][0].update(cue="雨落") if stage == "check" else None
        self.assertEqual(self.trial()[0]["english"], reading(0))

    def test_one_blocked_paragraph_reverts_every_change(self):
        self.prepare()
        for cue in ("雨落", "。", ""):
            def alter(stage, reply):
                if stage == "check":
                    for row in reply["ranks"]:
                        row["cues"][0]["cue"] = cue
            self.alter = alter
            row, = self.trial()
            self.assertEqual(row["english"], reading(0))
            self.assertEqual(row["evidence"], [])
            decision, = load(self.args.out / "decisions.jsonl")
            self.assertEqual((decision["selected"], decision["winner"]), (1, 0))
            self.assertEqual(decision["origins"], ["fourth"])
            self.assertTrue(decision["withheld"][0]["unsupported"])

    def test_expression_lock_forces_complete_fallback(self):
        self.prepare(replacement="The light faded.")
        row, = self.trial()
        self.assertEqual(row["english"], reading(0))
        decision, = load(self.args.out / "decisions.jsonl")
        self.assertEqual(decision["withheld"][0]["missing"], ["lamp"])

    def test_identical_passages_skip_all_sessions(self):
        self.prepare(((0, 0, 0),))
        row, = self.trial()
        self.assertEqual(row["english"], reading(0))
        self.assertFalse(self.calls)
        for stage in council.STAGES:
            self.assertFalse((self.args.out / stage).exists())

    def test_reject_invalid_labels_ranks_and_coverage(self):
        self.prepare()
        self.problems = [("clear", "minor", "clear")]
        for target, bad in [
            ("forward", lambda r: r.update(id="foreign")),
            ("forward", lambda r: r["ranks"].pop()),
            ("reverse", lambda r: r["ranks"].append(r["ranks"][0])),
            ("reverse", lambda r: r["ranks"][0].update(id="foreign")),
            ("reverse", lambda r: r["ranks"][0].update(rank=True)),
            ("check", lambda r: r["ranks"][0].update(rank=3)),
            ("check", lambda r: r["ranks"][0]["cues"].pop()),
            ("check", lambda r: r["ranks"][0]["cues"][0].update(number=1)),
            ("check", lambda r: r["problems"][0]["levels"].pop()),
            ("check", lambda r: r["problems"][0]["levels"][0].update(severity="unknown")),
            ("check", lambda r: r["problems"][0].update(number=3)),
            ("check", lambda r: r.update(replacement="unwritten")),
        ]:
            self.alter = lambda stage, reply: bad(reply) if stage == target else None
            with self.subTest(stage=target), self.assertRaises(ValueError):
                self.trial()
            self.assertFalse((self.args.out / "decisions.jsonl").exists())

    def test_validate_inputs_before_presentations(self):
        self.prepare()
        for field, bad in (("one", self.args.two), ("two", self.args.one), ("upstream", "other"),
                           ("batch", 2), ("effort", "xhigh")):
            with patch.object(self.args, field, bad), self.assertRaises(ValueError):
                self.trial()
        stale = self.root / "stale"
        save(stale, [load(self.args.one)[0] | dict(input="other")])
        with patch.object(self.args, "one", stale), self.assertRaises(ValueError):
            self.trial()
        self.args.chapters = self.root / "oversized"
        chapter = load(self.root / "chapters")[0]
        chapter["chinese"].append("夜" * 40_000)
        save(self.args.chapters, [chapter])
        with self.assertRaises(ValueError):
            self.trial()
        self.assertFalse(self.calls)

    def test_offline_replay_keeps_labels_and_refuses_incomplete_reviews(self):
        self.prepare()

        def transcript(args, prompt, schema, timeout):
            answer = self.answer(council.STAGES[len(self.calls)], prompt)
            events = [{"type": "thread.started"}, {"type": "turn.started"},
                      {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
                      {"type": "turn.completed", "usage": USAGE}]
            return "\n".join(map(compact, events)).encode(), 0

        with patch("inference._exec", transcript):
            rows = council.process(self.cases, self.args)
            publish(self.args, rows)
        saved = {}
        for name in ("draw.json", "bindings.jsonl", "decisions.jsonl"):
            path = self.args.out / name
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            saved[path] = path.read_bytes()
        with patch("inference._exec", side_effect=AssertionError("Unexpected execution")) as execute:
            self.assertEqual(council.process(self.cases, self.args), rows)
            self.assertTrue(all(path.read_bytes() == raw for path, raw in saved.items()))
            (self.args.out / "check/calls/0000/receipt.json").unlink()
            with self.assertRaises(RuntimeError):
                council.process(self.cases, self.args)
            (self.args.out / "draw.json").unlink()
            with self.assertRaises(ValueError):
                council.process(self.cases, self.args)
            execute.assert_not_called()
