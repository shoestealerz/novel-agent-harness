"""Check the factual pass offline with a synthetic line draft."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import precision
from protocol import save
from test_refine import CHANGE, example


class PrecisionTests(unittest.TestCase):
    def test_no_new_style_edit_and_lexical_evidence(self):
        case, draft = example(1)
        card = precision.refine.prepare(case, draft)
        for cue in ["。", " ", "", "北风", "轻步"]:
            with self.subTest(cue=cue):
                answer = {"spans": [dict(CHANGE, cue=cue)]}
                row = precision.repair(case, draft, card, answer)
                self.assertEqual(row["method"], "precision")
                if cue == "轻步":
                    self.assertIn("tiptoed", row["english"][0])
                    self.assertEqual(row["evidence"][0]["cue"], cue)
                else:
                    self.assertEqual(row["english"], draft["english"])
                    self.assertEqual(row["withheld"][0]["reason"], "unsupported_cue")
                    self.assertEqual(row["withheld"][0]["cue"], cue)
        old = precision.splice.apply(case, draft, card, {"spans": [dict(CHANGE, cue="。")]})
        self.assertIn("tiptoed", old["english"][0])
        bad = precision.repair(case, draft, card, {"spans": [dict(CHANGE, number=9)]})
        self.assertEqual(bad["status"], "invalid")

    def test_noop_and_stale_draft(self):
        case, draft = example(1)

        def runner(prompt, schema, path, **kwargs):
            self.assertTrue(prompt.startswith(precision.PROMPT))
            self.assertNotIn("private-", prompt)
            card, = json.loads(prompt.removeprefix(precision.PROMPT))
            self.assertEqual(schema, precision.splice.SCHEMA)
            answer = {"edits": [{"id": card["id"], "spans": []}]}
            return dict(answer=answer, seconds=1, cached=False, usage=dict(
                input_tokens=1, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=0))

        with TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            args = SimpleNamespace(line=Path(temp) / "line", out=Path(temp) / "out", workers=1,
                                   model="synthetic", effort="high", batch=4)
            save(args.line, [draft])
            row, = precision.process([case], args, runner)
            self.assertEqual(row["english"], draft["english"])
            self.assertEqual(row["method"], "precision")
            with self.assertRaises(ValueError):
                precision.process([{**case, "terms": [["甲", "First"]]}], args, runner)
