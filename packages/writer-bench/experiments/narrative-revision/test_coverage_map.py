"""Full-chapter coverage, evidence and replay using synthetic CLI transcripts."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import coverage_map
from edit import render
from protocol import DATA_RULE, compact, digest, load, save


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch("inference._exec", self.transcript))
        self.args = SimpleNamespace(chapters=self.root / "chapters", cases=None, proposals=None,
                                    out=self.root / "coverage", workers=1, retry_failed=0,
                                    model="synthetic", effort="high")
        self.zh = ["钟鸣。", "天亮。", "“走。”", "“不。”", "下雨又起风了。", "***", "作者附记。",
                   "也许。", "有人来。", "雷声响。", "又下雨。", "天黑了。", "只等。", "“好。”"]
        self.en = ["Dawn broke.", "Rain fell.", "Thunder rolled.", "It was dark.",
                   "The door flew open.", "He arrived.", "Rain fell."]
        self.book = dict(chapter=2, english=self.en, chinese=self.zh)
        save(self.args.chapters, [dict(chapter=1, english=["hidden-previous"], chinese=["前篇。"]), self.book])
        self.calls = []
        self.mutate = lambda reply: None

    def transcript(self, args, prompt, schema, timeout):
        stage = next(k for k, brief in coverage_map.BRIEFS.items() if prompt.startswith(brief))
        request = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append((stage, prompt, request))
        answer = dict(id=request["id"], readings=[self.reading(n, stage) for n in reversed(request["focus"])])
        self.mutate(answer)
        events = [dict(type="thread.started"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=compact(answer))),
                  dict(type="turn.completed", usage=dict(input_tokens=20, cached_input_tokens=1,
                                                         output_tokens=5, reasoning_output_tokens=2))]
        return "\n".join(map(compact, events)).encode(), 0

    def reading(self, n, stage):
        result = dict(number=n, status="uncertain", zh=self.zh[n - 1], en="", first=0, last=0,
                      after=-1, reason=f"hidden-{stage} evidence for this specific line")
        if n in (1, 3, 4, 9, 13, 14):
            gap = {1: 0, 3: 1, 4: 1, 9: 2 if stage == "locate" else 3, 13: 5, 14: len(self.en)}[n]
            result.update(status="omitted", after=gap)
            if n == 13:
                result["zh"] = "。"
        elif n in (2, 5, 10, 11, 12):
            line = {2: 1, 5: 2, 10: 3, 11: 2 if stage == "locate" else 7, 12: 4}[n]
            partial = n == 5 or n == 12 and stage == "recover"
            result.update(first=line, last=line, status="partial" if partial else "present",
                          en="Rain fell." if n == 10 else self.en[line - 1])
        elif n == 6:
            result["status"] = "divider"
        elif n == 7:
            result["status"] = "note"
        return result

    def proposals(self):
        cases, proposals = [], []
        for i, (a, b, first, last) in enumerate([(0, 3, 1, 6), (3, 7, 7, 14)]):
            case = dict(id=f"hidden-id-{i}", chapter=2, english=self.en[a:b], start=a + 1,
                        before=self.en[max(a - 2, 0):a], after=self.en[b:b + 2], terms=[],
                        chinese=self.zh[first - 1:last], zh_start=first, zh_focus=[first, last],
                        alignment=dict(first=first, last=last, note="hidden-alignment"))
            edited = [s.replace("He arrived.", "He came.") for s in case["english"]]
            cases.append(case)
            proposals.append(dict(render(case, dict(english=edited), "hidden-editor"), grade="hidden-verdict"))
        self.args.cases = self.root / "cases"
        self.args.proposals = self.root / "proposals"
        save(self.args.cases, cases[::-1])
        save(self.args.proposals, proposals)
        return cases, proposals

    def test_independent_groups_locations_and_uncertainty(self):
        rows, summary = coverage_map.run(self.args)
        self.assertEqual(summary, dict(english_paragraphs=7, chinese_paragraphs=14, present=1,
                                       partial=1, omitted=4, note=1, divider=1, uncertain=6))
        self.assertEqual([row["number"] for row in rows], list(range(1, 15)))
        self.assertEqual([r["status"] for r in rows],
                         ["omitted", "present", "omitted", "omitted", "partial", "divider", "note",
                          *(["uncertain"] * 6), "omitted"])
        self.assertEqual([(r["number"], r["after"]) for r in rows if r["after"] is not None],
                         [(1, 0), (3, 1), (4, 1), (14, 7)])
        data = dict(english=self.en, chinese=self.zh)
        self.assertEqual(load(self.args.out / "edition.json"), [data])
        self.assertEqual(load(self.args.out / "coverage.jsonl"), rows)
        self.assertEqual(load(self.args.out / "summary.json"), [summary])
        for row in rows:
            self.assertEqual(set(row), {"number", "input", "status", "after", "readings"})
            self.assertEqual(row["input"], digest(data))
            self.assertEqual(len(row["readings"]), 2)
            for record in row["readings"]:
                self.assertEqual(set(record), {"number", "status", "first", "last", "after", "zh", "en", "reason"})
                self.assertEqual(record["number"], row["number"])
        self.assertEqual([stage for stage, _, _ in self.calls], ["locate", "locate", "recover", "recover"])
        self.assertEqual(len({c["id"] for _, _, c in self.calls}), 4)
        for i, (_, prompt, card) in enumerate(self.calls):
            self.assertNotIn("hidden-", prompt)
            self.assertIn(DATA_RULE, prompt)
            self.assertEqual(card["chinese"], [[i, s] for i, s in enumerate(self.zh, 1)])
            self.assertEqual(card["english"], [[i, s] for i, s in enumerate(self.en, 1)])
            self.assertEqual(card["focus"], [13, 14] if i % 2 else list(range(1, 13)))
        self.assertNotIn("Dawn", self.log.getvalue())
        self.assertNotIn("hidden-", self.log.getvalue())
        self.assertEqual(coverage_map.run(self.args), (rows, summary))
        self.assertEqual(len(self.calls), 4)
        (self.args.out / "recover/calls/0001/receipt.json").unlink()
        with self.assertRaises(ValueError):
            coverage_map.run(self.args)
        self.assertEqual(len(self.calls), 4)

    def test_complete_revised_edition_and_changed_input_refusal(self):
        self.proposals()
        coverage_map.run(self.args)
        data, = load(self.args.out / "edition.json")
        self.assertEqual(list(data), ["english", "chinese"])
        self.assertEqual(data["english"], [s.replace("He arrived.", "He came.") for s in self.en])
        for _, prompt, _ in self.calls:
            self.assertNotIn("hidden-", prompt)
            self.assertNotIn("He arrived.", prompt)
            self.assertIn("He came.", prompt)
        self.args.cases = self.args.proposals = None
        with self.assertRaises(ValueError):
            coverage_map.run(self.args)
        self.assertEqual(len(self.calls), 4)

    def test_reject_wrong_cases_foreign_proposals_and_source_changes(self):
        cases, proposals = self.proposals()
        for i, (inputs, outputs) in enumerate([
            (cases[:1], proposals[:1]), (cases, [proposals[0], proposals[0]]),
            (cases, [dict(proposals[0], input="wrong"), proposals[1]]),
            (cases, [dict(proposals[0], id="foreign"), proposals[1]]),
        ]):
            self.args.cases, self.args.proposals = self.root / f"cases{i}", self.root / f"proposals{i}"
            save(self.args.cases, inputs)
            save(self.args.proposals, outputs)
            with self.subTest(i), self.assertRaises(ValueError):
                coverage_map.run(self.args)
        self.args.cases, self.args.proposals = self.root / "cases", self.root / "proposals"
        self.args.chapters = self.root / "swapped"
        save(self.args.chapters, [dict(self.book, chinese=list(reversed(self.zh)))])
        with self.assertRaises(ValueError):
            coverage_map.run(self.args)
        self.args.proposals = None
        with self.assertRaises(ValueError):
            coverage_map.run(self.args)
        self.assertFalse(self.calls)

    def test_bad_quotes_locations_and_reasons_are_uncertain(self):
        for n, patch_ in [(1, {"after": 8}), (1, {"after": -1}), (1, {"zh": "钟"}),
                          (1, {"reason": " "}), (2, {"en": "D"}), (2, {"last": 10}),
                          (2, {"first": 0}), (2, {"after": 1}), (2, {"zh": "钟鸣。"}),
                          (5, {"en": ""}), (6, {"zh": "*"}), (7, {"first": 1})]:
            item = self.reading(n, "locate") | patch_
            value = coverage_map.checked(item, self.en, self.zh)
            with self.subTest(patch_):
                self.assertEqual(value["status"], "uncertain")
                self.assertEqual((value["after"], value["first"], value["last"], value["en"]), (None, 0, 0, ""))
        self.assertTrue(coverage_map.literal("走。", "走。"))
        self.assertFalse(coverage_map.literal("。", "。"))

    def test_invalid_coverage_stops_and_does_not_leak_text(self):
        changes = [lambda r: r.update(id="hidden-foreign"), lambda r: r["readings"].pop(),
                   lambda r: r["readings"].append(r["readings"][0]),
                   lambda r: r["readings"][0].update(number=99),
                   lambda r: r.update(unexpected="hidden-foreign")]
        for i, mutate in enumerate(changes):
            self.mutate = mutate
            self.args.out = self.root / f"invalid-{i}"
            with self.subTest(i), self.assertRaises(ValueError) as caught:
                coverage_map.run(self.args)
            self.assertNotIn("hidden-", str(caught.exception))
            self.assertFalse((self.args.out / "coverage.jsonl").exists())

    def test_unsafe_output(self):
        self.args.out.mkdir(mode=0o700)
        (self.args.out / "edition.json").symlink_to("elsewhere")
        with self.assertRaises(ValueError):
            coverage_map.run(self.args)
        self.assertFalse(self.calls)
