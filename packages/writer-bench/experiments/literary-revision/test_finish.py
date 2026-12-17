import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from edit import render
from finish import finish, prepare, process
from protocol import save


def pair(i):
    case = {
        "id": f"private-id-{i}", "chapter": i, "start": 9, "terms": [["灯", "lamp"]],
        "alignment": {"note": "private-alignment"}, "english": ["At West Hall the flame died.", "“Wait.”", "A\nbell."],
        "before": ["Dawn."], "after": ["Dusk."], "zh_start": 1, "zh_focus": [2, 4],
        "chinese": ["天亮。", "西堂灯灭。", "“且慢。”", "一声，钟鸣。", "天晚。"],
    }
    draft = render(case, {"english": ["At West Hall the lamp went out.", "“Wait.”", "A\nbell."]}, "anchored")
    draft.update(protected=[{"number": 1, "expressions": ["went out"]}],
                 evidence=[{"cue": "private-evidence"}], withheld=[{"suggestion": "private-rejection"}])
    return case, draft


def change(number=3, cue="一声，钟鸣", replacement="One\nbell."):
    return dict(number=number, cue=cue, replacement=replacement)


class FinishTests(unittest.TestCase):
    def setUp(self):
        self.case, self.draft = pair(2)
        self.view = prepare(self.case, self.draft)

    def apply(self, *corrections):
        return finish(self.case, self.draft, self.view, {"corrections": list(corrections)})

    def test_selective_edit_retains_working_copy(self):
        row = self.apply()
        self.assertEqual(row["method"], "finish")
        self.assertEqual(row["english"], self.draft["english"])
        self.assertEqual(row["changed"], 1)
        self.assertEqual(row["evidence"], [])
        row = self.apply(change())
        self.assertEqual(row["changed"], 2)
        self.assertEqual(row["english"][-1], "One\nbell.")
        self.assertEqual(row["evidence"], [{"paragraph": 11, "cue": "一声，钟鸣"}])
        self.assertEqual(self.draft["english"][-1], "A\nbell.")

    def test_holds_names_glossary_and_inherited_phrases(self):
        for phrase, text in [
            ("West Hall", "At West Halls the lamp went out."),
            ("lamp", "At West Hall the lantern went out."),
            ("went out", "At West Hall the lamp died."),
        ]:
            with self.subTest(phrase=phrase):
                result = self.apply(change(1, "灯灭", text), change())
                self.assertEqual(result["withheld"][0]["missing"], [phrase])
                self.assertEqual(result["withheld"][0]["suggestion"], text)
                self.assertEqual(result["english"][0], self.draft["english"][0])
                self.assertEqual(result["english"][2], "One\nbell.")

    def test_literal_focus_required_and_quotation_loss_withheld(self):
        for cue in ("", " ", "天亮", "一声钟鸣", "钟鸣。天晚"):
            row = self.apply(change(2, "且慢", "“Hold on.”"), change(cue=cue))
            self.assertTrue(row["withheld"][0]["unsupported"])
            self.assertEqual(row["english"][1:], ["“Hold on.”", "A\nbell."])
        row = self.apply(change(2, "且慢", "“Hold on."), change())
        self.assertTrue(row["withheld"][0]["quotation_change"])
        self.assertEqual(row["english"][1:], ["“Wait.”", "One\nbell."])

    def test_invalid_address_or_layout_invalidates_entire_passage(self):
        for changes in ([change(0)], [change(True)], [change(5)], [change(), change()],
                        [change(replacement=" ")], [change(replacement="No break.")],
                        [change(replacement="One\n ")], [change(replacement="One\n\0bell.")]):
            with self.subTest(changes=changes):
                row = self.apply(*changes)
                self.assertEqual(row["status"], "invalid")
                self.assertEqual(row["english"], self.case["english"])

    def test_inconsistent_draft(self):
        for update in ({"id": "other"}, {"input": "stale"}, {"method": "other"}, {"status": "invalid"},
                       {"changed": 0}, {"english": ["broken"]}, {"english": [1, 2, 3]},
                       {"protected": [{"number": 1, "expressions": ["absent"]}]}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                prepare(self.case, self.draft | update)

    def test_anonymous_batches_and_reordered_responses(self):
        prompts = []

        def runner(prompt, schema, out, **kwargs):
            prompts.append(prompt)
            cards = json.loads(prompt.splitlines()[-1])
            edits = [{"id": c["id"], "corrections": [change()]} for c in reversed(cards)]
            return dict(answer=dict(edits=edits), seconds=1, cached=False,
                        usage=dict(input_tokens=2, cached_input_tokens=0, output_tokens=1, reasoning_output_tokens=0))

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            args = argparse.Namespace(out=Path(tmp) / "run", anchored=Path(tmp) / "drafts",
                                      workers=1, batch=4, model="fake", effort="high")
            cases, drafts = zip(*(pair(i) for i in range(1, 6)))
            save(args.anchored, reversed(drafts))
            rows = process(list(cases), args, runner)
            self.assertEqual([r["id"] for r in rows], [c["id"] for c in cases])
            self.assertTrue(all(r["changed"] == 2 for r in rows))
            self.assertEqual(len(prompts), 2)
            self.assertNotIn("private-", str(prompts))
            card = json.loads(prompts[0].splitlines()[-1])[0]
            self.assertEqual(card["english"][0], [1, self.draft["english"][0]])
            self.assertEqual(card["earlier_english"], self.case["english"])
            self.assertEqual(card["zh_focus"], self.case["chinese"][1:4])
