import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from edit import publish, render
from protocol import load, save
from synthesis import process


def passage(i):
    return {
        "id": f"private-id-{i}", "chapter": i // 2, "start": 3,
        "english": [f"Bell {i}.", "Rain\nagain."], "before": ["Wait."], "after": ["Listen."],
        "chinese": ["等。", f"钟响{i}声。", "又下雨了。", "听。"],
        "zh_start": 2, "zh_focus": [3, 4], "terms": [["钟", "Bell"]],
        "alignment": {"note": "private-alignment"}, "grade": "private-outcome",
    }


class SynthesisTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.args = argparse.Namespace(out=self.root / "run", voice=self.root / "voice",
                                       source=self.root / "source", model="private-model", workers=1,
                                       effort="high", batch=4)
        self.cases = [passage(i) for i in range(2, 10)]
        self.prompts = []
        self.answer = lambda card: card["english"]
        for method, text in (("voice", "The bell rang"), ("source", "The bell struck")):
            rows = []
            for case in self.cases:
                i = case["english"][0].split()[-1]
                edited = render(case, {"english": [f"{text} {i}", "Rain\nagain."]}, method)
                rows.append({**edited, "model": "private-model", "verdict": "private-verdict"})
            save(self.root / method, list(reversed(rows)))

    def runner(self, prompt, schema, out, **kwargs):
        self.prompts.append(prompt)
        cards = json.loads(prompt.splitlines()[-1])
        edits = [{"id": card["id"], "english": self.answer(card)} for card in reversed(cards)]
        return dict(answer={"edits": edits}, seconds=1, cached=False,
                    usage=dict(input_tokens=10, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=1))

    def run_trial(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return process(self.cases, self.args, self.runner)

    def test_opaque_balanced_order_and_input_coverage(self):
        self.answer = lambda c: c["alternatives"][0]
        rows = self.run_trial()
        self.assertEqual(len(self.prompts), 2)
        for prompt in self.prompts:
            self.assertNotIn("private-", prompt)
            cards = json.loads(prompt.splitlines()[-1])
            self.assertEqual(len(cards), 4)
            for card in cards:
                self.assertEqual(set(card), {"id", "english", "alternatives", "zh_before", "zh_focus",
                                             "zh_after", "before", "after", "names_and_terms"})
                self.assertEqual(card["zh_before"], ["等。"])
                self.assertEqual(card["zh_after"], ["听。"])
                self.assertEqual(card["names_and_terms"], [["钟", "Bell"]])
                i = card["english"][0].split()[-1]
                self.assertEqual({v[0] for v in card["alternatives"]}, {f"The bell rang {i}", f"The bell struck {i}"})
        self.assertEqual([r["id"] for r in rows], [c["id"] for c in self.cases])
        self.assertEqual(sum("rang" in r["english"][0] for r in rows), 4)
        self.assertTrue(all(r["method"] == "synthesis" and r["changed"] == 1 for r in rows))
        original = self.prompts.copy()
        self.prompts.clear()
        self.args.out = self.root / "second"
        self.args.voice = self.root / "shuffled"
        save(self.args.voice, list(reversed(load(self.root / "voice"))))
        self.assertEqual(self.run_trial(), rows)
        self.assertEqual(self.prompts, original)

    def test_original_new_text_and_invalid_fallback(self):
        def answer(card):
            first, second = card["english"]
            if first == "Bell 2.":
                return [first, "The rain\nreturned."]
            if first == "Bell 3.":
                return [first, "No break."]
            return [first, second]

        self.answer = answer
        rows = self.run_trial()
        with contextlib.redirect_stdout(io.StringIO()):
            publish(self.args, rows)
        self.assertEqual(load(self.args.out / "proposals.jsonl"), rows)
        self.assertEqual(rows[0]["status"], "edited")
        self.assertEqual(rows[0]["english"][1], "The rain\nreturned.")
        self.assertEqual(rows[1]["status"], "invalid")
        self.assertEqual(rows[1]["english"], self.cases[1]["english"])
        self.assertTrue(all(r["status"] == "unchanged" for r in rows[2:]))

    def test_mismatched_or_malformed_inputs_abort_before_inference(self):
        original = load(self.args.source)
        for i, change in enumerate(({"input": "stale"}, {"id": "foreign"}, {"method": "voice"},
                                    {"changed": 2}, {"status": "invalid"}, {"english": ["wrong"]},
                                    {"english": "ab"}, {"english": ["One", "missing break"]})):
            self.args.source = self.root / f"invalid-{i}"
            save(self.args.source, [original[0] | change, *original[1:]])
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_trial()
        for i, rows in enumerate((original[:-1], original + original[:1])):
            self.args.source = self.root / f"coverage-{i}"
            save(self.args.source, rows)
            with self.assertRaises(ValueError):
                self.run_trial()
        self.assertFalse(self.prompts)

    def test_missing_returned_id_aborts(self):
        def incomplete(*args, **kwargs):
            result = self.runner(*args, **kwargs)
            result["answer"]["edits"].pop()
            return result

        with self.assertRaises(ValueError), contextlib.redirect_stdout(io.StringIO()):
            process(self.cases, self.args, incomplete)
        self.assertFalse((self.args.out / "proposals.jsonl").exists())
