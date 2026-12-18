"""Synthetic rehearsal of the real editor sequence without model calls."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import baseline
from edit import render
from inference import InferenceError
from protocol import load


def example():
    return dict(id="sample", chapter=3, english=["He heard bells at dusk."], before=[], after=[],
                chinese=["黄昏他听到钟声。"], zh_start=1, zh_focus=[1, 1], start=1, terms=[])


class BaselineTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))
        self.args = SimpleNamespace(out=root / "study", model="synthetic", batch=4,
                                    workers=1, effort="high", retry_failed=0)
        self.seen = []
        self.fail = False

    def reply(self, prompt, schema, out, **kwargs):
        method = out.parent.parent.name
        self.seen.append(method)
        card, = json.loads(prompt.rsplit("\n", 1)[-1])
        item = dict(id=card["id"])
        if method == "direct":
            item["english"] = [] if self.fail else ["At dusk he heard bells."]
        elif method == "line":
            item["corrections"] = [dict(number=1, cue="钟声", replacement="At dusk he heard the bells.")]
        else:
            item["spans"] = []
        return dict(answer={"edits": [item]}, seconds=1, cached=False,
                    usage=dict(input_tokens=1, output_tokens=1, reasoning_output_tokens=0, cached_input_tokens=0))

    def test_chain_and_immutable_replay(self):
        cases = [example()]
        result = baseline.run(cases, self.args, self.reply)
        self.assertEqual(self.seen, ["direct", "line", "refine", "repeat", "third", "fourth"])
        self.assertEqual(result[0]["english"], ["At dusk he heard the bells."])
        self.assertEqual(result, load(self.args.out / "fourth/proposals.jsonl"))
        self.assertFalse((self.args.out / "original/calls").exists())
        self.assertEqual(result, baseline.run(cases, self.args, self.reply))
        with self.assertRaises(ValueError):
            baseline.run([dict(example(), before=["Other."])], self.args, self.reply)
        with self.assertRaises(RuntimeError):
            baseline.run(cases, self.args)

    def test_original_fallback_cannot_advance(self):
        self.fail = True
        with self.assertRaises(ValueError):
            baseline.run([example()], self.args, self.reply)
        self.assertEqual(self.seen, ["direct"])
        self.assertFalse((self.args.out / "direct/proposals.jsonl").exists())

    def test_reject_wrong_stage_layout_or_receipt(self):
        case = example()
        row = render(case, case, "line")
        with self.assertRaises(ValueError):
            baseline.validated([case], [row], "direct")
        bad = render(case, {"english": ["Hey\0!"]}, "line")
        with self.assertRaises(ValueError):
            baseline.validated([case], [bad], "line")
        self.args.out.mkdir(mode=0o700)
        (self.args.out / "usage.json").touch()
        with self.assertRaises(InferenceError):
            baseline.resume("text", {}, self.args.out / "calls/0000")
