"""Synthetic exact-span editing tests, offline."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from edit import render
from protocol import load, save
from splice import apply, prepare, process


def fixture(i=1):
    case = {
        "id": f"private-label-{i}", "chapter": i, "start": 9, "terms": [["石", "stone"]],
        "before": ["At noon."], "after": ["By night."], "alignment": {"note": "private-note"},
        "english": ["He crossed the bridge at dusk.", "“Wait.”", "Rain\nat dusk."],
        "chinese": ["中午。", "林轻踏石桥，桥下暮水幽幽。", "“等，等。”", "暮雨。", "夜色。"],
        "zh_start": 1, "zh_focus": [2, 4],
    }
    lines = ["Lin slowly crossed the stone bridge by West Hall as the water darkened.",
             "“Wait, wait for me, wait now.”", "Rain on the road\nat the end of day."]
    draft = render(case, {"english": lines}, "direct")
    draft["evidence"] = [{"cue": "private-evidence"}]
    return case, draft


def span(before="slowly crossed", after="tiptoed across", cue="轻踏", number=1):
    return dict(before=before, after=after, cue=cue, number=number)


class SpliceTests(TestCase):
    def setUp(self):
        self.case, self.draft = fixture()
        self.card = prepare(self.case, self.draft)

    def edit(self, *changes):
        return apply(self.case, self.draft, self.card, {"spans": list(changes)})

    def test_unordered_replacements_use_original_offsets(self):
        result = self.edit(span("darkened", "grew dark", "幽幽"), span(after="darkened"),
                           span("the end of day", "dusk", "暮雨", 3))
        self.assertEqual(result["english"][0], "Lin darkened the stone bridge by West Hall as the water grew dark.")
        self.assertEqual(result["english"][2], "Rain on the road\nat dusk.")
        self.assertEqual([x["paragraph"] for x in result["evidence"]], [9, 9, 11])
        for item in result["evidence"]:
            old = self.draft["english"][item["paragraph"] - 9]
            self.assertEqual(old[item["start"]:item["end"]], item["before"])
        self.assertEqual(self.draft, fixture()[1])
        self.assertEqual(self.edit()["english"], self.draft["english"])

    def test_overlap_discards_both_but_keeps_independent_edit(self):
        third = span("darkened", "grew dark", "幽幽")
        for conflict in (span(), span("crossed the", "went over the")):
            result = self.edit(span(), conflict, third)
            self.assertEqual([x["reason"] for x in result["withheld"]], ["overlap", "overlap"])
            self.assertEqual(result["english"][0], self.draft["english"][0].replace("darkened", "grew dark"))

    def test_ambiguous_or_absent_span_and_controls(self):
        for change in [
            span("wait", "stop", "等", 2), span(before="missing"), span(before="cross"),
            span(before=""), span(after=""), span(after=" "), span(after="new\nline"),
            span(after="new\rline"), span(after="new\u2028line"), span(after="new\0line"),
            span("road\nat", "road in", "暮雨", 3), span(cue=" "), span(cue="夜色"), span(cue="石桥桥下"),
            span(after="x" * 97), span(after="word " * 12 + "more"),
        ]:
            with self.subTest(change):
                row = self.edit(change)
                self.assertEqual(row["english"], self.draft["english"])
                self.assertEqual(row["withheld"][0]["paragraph"], change["number"] + 8)

    def test_original_repeated_substring_and_invalid_addresses(self):
        case = self.case | {"english": ["The sign read aaaaa in tiny letters."]}
        draft = render(case, case, "direct")
        result = apply(case, draft, prepare(case, draft), {"spans": [span(before="aaa")]})
        self.assertEqual(result["withheld"][0]["reason"], "ambiguous_or_absent")
        for n in (0, True, 4):
            self.assertEqual(self.edit(span(number=n))["status"], "invalid")

    def test_locks_quotes_and_limits(self):
        for old in ("Lin", "stone", "West Hall"):
            row = self.edit(span(old, "mist"))
            self.assertIn(old, row["withheld"][0]["missing"])
        for change in [span(after="“stepped over”"), span("now.”", "soon.", "等", 2)]:
            self.assertTrue(self.edit(change)["withheld"][0]["quotation_change"])
        self.assertEqual(self.edit(span("the water", "it’s cold"))["withheld"], [])
        full = span(self.draft["english"][0], "Rain.")
        self.assertEqual(self.edit(full)["english"], self.draft["english"])
        majority = span("Lin slowly crossed the stone bridge by West Hall", "alone")
        self.assertEqual(self.edit(majority)["withheld"][0]["reason"], "coverage")
        self.assertEqual([item["reason"] for item in self.edit(*[span()] * 4)["withheld"]], ["too_many"] * 4)

    def test_wrong_upstream_and_missing_cases(self):
        for change in [{"input": "stale"}, {"method": "other"}, {"changed": True}, {"status": "invalid"},
                       {"english": ["x"]}, {"english": ["x", "y", "line without break"]}]:
            with self.subTest(change), self.assertRaises(ValueError):
                prepare(self.case, self.draft | change)

    def test_one_pass_no_labels_and_reply_coverage(self):
        cases, drafts = map(list, zip(*(fixture(i) for i in range(1, 6))))
        prompts = []

        def runner(prompt, schema, path, **kwargs):
            prompts.append(prompt)
            cards = json.loads(prompt.splitlines()[-1])
            edits = [dict(id=c["id"], spans=[span()]) for c in reversed(cards)]
            if len(prompts) > 2:
                edits.pop()
            return dict(answer=dict(edits=edits), cached=False, seconds=1,
                        usage=dict(input_tokens=3, output_tokens=2, cached_input_tokens=1, reasoning_output_tokens=0))

        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            root = Path(folder)
            args = argparse.Namespace(direct=root / "upstream", out=root / "trial", batch=4,
                                      model="synthetic", workers=1, effort="high")
            save(args.direct, reversed(drafts))
            result = process(cases, args, runner)
            self.assertEqual([r["id"] for r in result], [c["id"] for c in cases])
            self.assertTrue(all(row["method"] == "splice" for row in result))
            self.assertEqual(load(args.out / "usage.json")[0]["calls"], 2)
            self.assertNotIn("private-", str(prompts))
            self.assertNotIn("direct", str(prompts))
            args.out = root / "invalid"
            with self.assertRaises(ValueError):
                process(cases, args, runner)
            with self.assertRaises(ValueError):
                process(cases[:-1], args, runner)
            self.assertEqual(len(prompts), 4)
