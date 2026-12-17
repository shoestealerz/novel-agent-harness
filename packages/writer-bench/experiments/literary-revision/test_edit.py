import argparse
import json
import tempfile
import unittest
from pathlib import Path

from edit import batches, evidence, process, render, request
from protocol import load, match, private_dir, save


def fixture(index):
    return {
        "id": str(index), "chapter": index // 2, "start": 1, "english": ["Dusk fell.", "Two\nlines."],
        "before": [], "after": [], "chinese": ["左", "黄昏", "两行", "右"], "zh_start": 7,
        "zh_focus": [8, 9], "terms": [], "alignment": {"note": "not-for-editor"},
    }


class TestEditing(unittest.TestCase):
    def test_no_labels_and_neighbors(self):
        c = fixture(1)
        self.assertEqual(evidence(c)["zh_focus"], ["黄昏", "两行"])
        self.assertEqual(evidence(c)["zh_before"], ["左"])
        self.assertEqual(evidence(c)["zh_after"], ["右"])
        self.assertNotIn("not-for-editor", request([c], "direct")[0])
        with self.assertRaises(ValueError):
            evidence({**c, "zh_focus": [7, 11]})

    def test_invalid_is_explicit(self):
        c = fixture(2)
        for bad in [[], ["Only."], ["", "Two\nlines."], ["Dusk.", "One line."]]:
            result = render(c, {"english": bad}, "direct")
            self.assertEqual(result["status"], "invalid")
            self.assertEqual(result["english"], c["english"])

    def test_id_verification(self):
        inputs = [fixture(2), fixture(3)]
        for invalid in [[], inputs[:-1], [inputs[0]] * 2, [inputs[1], fixture(4)]]:
            with self.assertRaises(ValueError):
                match(inputs, invalid)
        self.assertEqual(match(inputs, inputs[::-1]), inputs)

    def test_order_and_cost(self):
        def synth(prompt, schema, out, **kwargs):
            cards = json.loads(prompt.splitlines()[-1])
            return {"answer": {"edits": [{"id": c["id"], "english": ["Evening.", "Two\nlines."]}
                                         for c in reversed(cards)]}, "seconds": 1, "cached": False,
                    "usage": dict(input_tokens=50, output_tokens=12, cached_input_tokens=8, reasoning_output_tokens=2)}

        cases = [fixture(i) for i in range(2, 8)]
        chunks = batches(cases, 3)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(len({r["chapter"] for r in chunks[0]}), 3)
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(out=Path(tmp), method="voice", batch=3, model="synthetic", effort="high", workers=2)
            results = process(cases, args, synth)
            self.assertEqual([r["id"] for r in results], [r["id"] for r in cases])
            self.assertTrue(all(r["changed"] == 1 for r in results))
            self.assertEqual(load(args.out / "usage.json")[0]["output_tokens"], 24)
            args.method = "source"
            with self.assertRaises(ValueError):
                process(cases, args, synth)

    def test_private_and_immutable(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            f = p / "record"
            save(f, [{"id": "A"}])
            save(f, [{"id": "A"}])
            self.assertEqual(f.stat().st_mode & 0o077, 0)
            with self.assertRaises(ValueError):
                save(f, [{"id": "B"}])
            (p / ".git").mkdir()
            with self.assertRaises(ValueError):
                private_dir(p / "experiment")
