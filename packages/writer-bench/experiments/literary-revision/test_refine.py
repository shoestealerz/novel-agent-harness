"""Exercise local refinement with synthetic line proposals and an offline runner."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from edit import render
from protocol import load, save
from refine import prepare, process
import splice


def example(i):
    case = {
        "id": f"private-{i}", "chapter": i, "start": 7, "zh_start": 4, "zh_focus": [5, 6],
        "english": ["She came at dusk.", "“Come.”"], "chinese": ["北风。", "暮色里她轻步入林。", "“来吧。”", "天黑。"],
        "before": ["Wind from the north."], "after": ["Darkness."], "terms": [],
        "alignment": {"note": "private-note"},
    }
    version = [f"At dusk she walked quietly into the grove of {i} trees.", "“Come.”"]
    draft = render(case, {"english": version}, "line")
    draft.update(protected=[{"number": 1, "expressions": ["the grove"]}],
                 evidence=[{"cue": "private-cue"}], withheld=[{"suggestion": "private-rejected"}])
    return case, draft


CHANGE = dict(number=1, before="walked quietly", after="tiptoed", cue="轻步")


class RefineTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.args = argparse.Namespace(line=root / "line.jsonl", out=root / "trial", batch=4,
                                       workers=1, model="synthetic", effort="high")
        self.cases, self.drafts = map(list, zip(*(example(i) for i in range(1, 6))))
        self.prompts = []
        self.spans = [CHANGE]
        self.omit = False

    def runner(self, prompt, schema, path, **kwargs):
        self.assertEqual(schema, splice.SCHEMA)
        self.assertTrue(prompt.startswith(splice.PROMPT))
        self.assertNotIn("private-", prompt)
        self.prompts.append(prompt)
        cards = json.loads(prompt.removeprefix(splice.PROMPT))
        edits = [dict(id=c["id"], spans=self.spans) for c in reversed(cards)]
        if self.omit:
            edits.pop()
        return dict(answer=dict(edits=edits), seconds=1, cached=False,
                    usage=dict(input_tokens=4, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=0))

    def run_trial(self):
        save(self.args.line, reversed(self.drafts))
        with redirect_stdout(StringIO()):
            return process(self.cases, self.args, self.runner)

    def test_matching_working_copy_and_exact_span_contract(self):
        saved = deepcopy(self.drafts)
        result = self.run_trial()
        self.assertEqual(load(self.args.out / "usage.json")[0]["calls"], 2)
        first = json.loads(self.prompts[0].removeprefix(splice.PROMPT))[0]
        self.assertEqual(first["english"][0], [1, saved[0]["english"][0]])
        self.assertEqual(first["earlier_english"], self.cases[0]["english"])
        for case, row, draft in zip(self.cases, result, self.drafts, strict=True):
            self.assertEqual((row["method"], row["id"], row["input"]), ("refine", case["id"], draft["input"]))
            self.assertEqual(row["english"][0], draft["english"][0].replace("walked quietly", "tiptoed"))
            self.assertEqual(row["evidence"][0]["paragraph"], 7)
            self.assertEqual(row["evidence"][0]["cue"], CHANGE["cue"])
            self.assertEqual(row["withheld"], [])
        self.assertEqual(load(self.args.line), saved[::-1])

    def test_noop_preserves_line_and_inherited_lock(self):
        self.spans = []
        row = self.run_trial()[0]
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertIn("the grove", row["protected"][0]["expressions"])
        self.assertEqual(row["changed"], 1)

    def test_protected_and_unsupported_replacements(self):
        self.spans = [dict(CHANGE, before="the grove", after="a forest"),
                      dict(CHANGE, number=2, before="Come", after="Hurry", cue="北风")]
        row = self.run_trial()[0]
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual([item["paragraph"] for item in row["withheld"]], [7, 8])
        self.assertEqual(row["withheld"][0]["missing"], ["the grove"])
        self.assertEqual(row["withheld"][1]["reason"], "unsupported_cue")

    def test_overlap_and_structural_failure(self):
        self.spans = [CHANGE, dict(CHANGE, before="quietly", after="softly")]
        row = self.run_trial()[0]
        self.assertEqual([item["reason"] for item in row["withheld"]], ["overlap", "overlap"])
        self.args.out = self.args.out.parent / "bad"
        self.spans = [dict(CHANGE, number=0)]
        row = self.run_trial()[0]
        self.assertEqual((row["method"], row["status"]), ("refine", "invalid"))

    def test_coverage_and_draft_validation_before_requests(self):
        case, draft = example(1)
        saved = deepcopy(draft)
        prepare(case, draft)
        self.assertEqual(draft, saved)
        for bad in [{"method": "direct"}, {"changed": True}, {"status": "invalid"}, {"input": "stale"},
                    {"english": ["broken"]}, {"protected": [{"number": 1, "expressions": ["absent"]}]}]:
            with self.subTest(bad), self.assertRaises(ValueError):
                prepare(case, draft | bad)
        self.drafts.pop()
        with self.assertRaises(ValueError):
            self.run_trial()
        self.assertFalse(self.prompts)

    def test_missing_reply(self):
        self.omit = True
        with self.assertRaises(ValueError):
            self.run_trial()
