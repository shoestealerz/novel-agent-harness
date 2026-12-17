import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from edit import publish
from inference import _check
from protocol import digest, load
from scene import process


def passage(i):
    return {
        "id": f"private-id-{i}", "chapter": i // 2, "start": 4, "alignment": {"label": "private-grade"},
        "terms": [["钟", "bell"]], "zh_start": 5, "zh_focus": [6, 7], "score": "private-score",
        "chinese": ["昨晚。", f"钟响{i}下。", "且等。", "又是一夜。"],
        "english": [f"The bell struck {i}.", "Just\nwait."], "before": ["Last night."], "after": ["Another night."],
    }


class SceneTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.args = argparse.Namespace(out=Path(tmp.name) / "scene", workers=1, model="fake", batch=4, effort="high")
        self.cases = [passage(i) for i in range(2, 10)]
        self.calls = []
        self.bad_stage = None
        self.include_valid = True
        self.logs = io.StringIO()

    def runner(self, prompt, schema, out, **kwargs):
        cards = json.loads(prompt.splitlines()[-1])
        stage = out.parent.parent.name
        self.calls.append((stage, cards))
        records = []
        for c in reversed(cards):
            if stage == "interpret":
                cue = c["zh_focus"][0]
                valid = dict(cue=cue, reading="钟声有数。")
                notes = [
                    dict(cue="昨晚", reading="neighbor"),
                    dict(cue="无", reading="absent"),
                    dict(cue=" ", reading="blank"),
                    dict(cue=cue, reading=" "),
                    dict(cue=cue, reading="长" * 101),
                ]
                if self.include_valid:
                    notes.extend([valid, valid])
                records.append(dict(id=c["id"], notes=notes))
            else:
                first, second = c["english"]
                replacement = {"The bell struck 2.": "Wait\nhere.", "The bell struck 3.": "Wait."}
                records.append(dict(id=c["id"], english=[first, replacement.get(first, second)]))
        if self.bad_stage == stage:
            records[-1]["id"] = records[0]["id"]
        answer = {"readings" if stage == "interpret" else "edits": records}
        _check(schema, answer)
        return dict(answer=answer, cached=False, seconds=1,
                    usage=dict(input_tokens=3, output_tokens=4, cached_input_tokens=0, reasoning_output_tokens=1))

    def trial(self):
        with contextlib.redirect_stdout(self.logs):
            rows = process(self.cases, self.args, self.runner)
            publish(self.args, rows)
        return rows

    def test_independent_interpretation_and_edit(self):
        rows = self.trial()
        self.assertEqual([stage for stage, _ in self.calls], ["interpret", "interpret", "edit", "edit"])
        self.assertNotIn("private-", str(self.calls))
        for stage, cards in self.calls:
            self.assertEqual(len(cards), 4)
            self.assertEqual(len({int(c["zh_focus"][0][2]) // 2 for c in cards}), 4)
            for c in cards:
                if stage == "interpret":
                    self.assertEqual(set(c), {"id", "zh_before", "zh_focus", "zh_after"})
                    continue
                self.assertEqual(c["notes"], [{"cue": c["zh_focus"][0], "reading": "钟声有数。"}])
                self.assertEqual(c["before"], ["Last night."])
                self.assertEqual(c["after"], ["Another night."])
                self.assertEqual(c["names_and_terms"], [["钟", "bell"]])
        for stage in ("interpret", "edit"):
            self.assertEqual(load(self.args.out / stage / "usage.json")[0]["calls"], 2)
        notes = load(self.args.out / "interpret/notes.jsonl")
        self.assertEqual([r["id"] for r in notes], [c["id"] for c in self.cases])
        self.assertTrue(all(r["rejected"] == 6 for r in notes))
        self.assertEqual(load(self.args.out / "proposals.jsonl"), rows)
        self.assertEqual([r["input"] for r in rows], [digest(c) for c in self.cases])
        self.assertTrue(all(r["method"] == "scene" for r in rows))
        self.assertEqual(rows[0]["status"], "edited")
        self.assertEqual(rows[1]["status"], "invalid")
        self.assertEqual(rows[1]["english"], self.cases[1]["english"])
        self.assertTrue(all(r["status"] == "unchanged" for r in rows[2:]))
        for private in ("private-", "钟声", "Last night", "The bell"):
            self.assertNotIn(private, self.logs.getvalue())

    def test_no_supported_cues_aborts_before_edit(self):
        self.include_valid = False
        with self.assertRaisesRegex(ValueError, "No grounded notes"):
            self.trial()
        self.assertFalse((self.args.out / "edit").exists())
        self.assertTrue((self.args.out / "interpret/usage.json").exists())

    def test_invalid_response_coverage(self):
        for stage in ("interpret", "edit"):
            self.bad_stage = stage
            self.args.out = self.args.out / stage
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "Duplicate ID"):
                self.trial()
            self.assertFalse((self.args.out / "proposals.jsonl").exists())

    def test_bad_input_fails_before_interpretation(self):
        for cases in ([], [passage(2), passage(2)], [dict(passage(2), zh_focus=[1, 8])]):
            self.cases = cases
            with self.assertRaises(ValueError):
                self.trial()
        self.assertFalse(self.calls)
