"""Exercise the contextual literary edit with one synthetic scene."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import cadence
from protocol import load, save
from test_workshop import example


class Cadence(unittest.TestCase):
    def test_reads_scene_and_respects_working_copy(self):
        case, chapter, draft = example()
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            root = Path(temp)
            args = cadence.workshop.parser("test").parse_args([
                "--out", str(root / "out"), "--draft", str(root / "draft"), "--cases", str(root / "cases"),
                "--chapters", str(root / "chapters"), "--upstream", "fourth",
            ])
            save(args.chapters, [chapter])
            save(args.draft, [{**draft, "method": "fourth", "english": ["He pushed open the Blue Gate."],
                               "status": "edited", "changed": 1}])

            def call(prompt, schema, out, **kwargs):
                self.assertTrue(prompt.startswith(cadence.PROMPT))
                self.assertNotIn("hidden-", prompt)
                item, = json.loads(prompt.rsplit("\n", 1)[1])
                self.assertEqual(item["en_after"], ["Rain fell."])
                self.assertEqual(item["earlier_english"], case["english"])
                self.assertIn("pushed", item["english"][0][1])
                answer = {"edits": [{"id": item["id"], "corrections": []}]}
                return dict(answer=answer, seconds=1, cached=False,
                            usage=dict(input_tokens=1, output_tokens=1, reasoning_output_tokens=0, cached_input_tokens=0))

            row, = cadence.process([case], args, call)
            self.assertEqual(row["method"], "cadence")
            self.assertEqual(row["english"], load(args.draft)[0]["english"])
            self.assertEqual(row["changed"], 1)
            self.assertEqual(load(args.out / "listen/usage.json")[0]["calls"], 1)
