"""Synthetic correspondence and replay tests. No model or book is used."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import sample
from cases import align, job, pick
from inference import InferenceError
from protocol import load, private_dir, save, trials


def chapter(n):
    return {
        "chapter": n,
        "english": [f"Test {n} {i}" + " echo" * 140 for i in range(4)],
        "chinese": [f"{n} 甲。", "乙。", "丙。", "丁。"],
    }


class SampleTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(redirect_stdout(StringIO()))
        self.args = SimpleNamespace(
            out=self.root / "run", start=41, end=74, count=12, split="development",
            workers=1, retry_failed=0, model="synthetic", effort="high",
        )
        self.requests = []
        self.changes = {}

    def reply(self, prompt, schema, out, **kwargs):
        cache = out / "synthetic.json"
        if cache.exists():
            return dict(load(cache)[0], cached=True)
        data = json.loads(prompt.rsplit("\n", 1)[-1])
        n = int(data["chapter"][0][1].split()[0])
        self.requests.append((n, out.parent.parent.name, out.name))
        if self.changes.get(n) == "transport":
            raise RuntimeError("Private test failure")
        records = []
        for i, focus in enumerate(data["focuses"]):
            start = i * 2
            records.append(dict(
                id=focus["id"], first=start + 1, last=start + 2,
                first_cue=data["chapter"][start][1], last_cue=data["chapter"][start + 1][1],
                confidence="clear", note="",
            ))
        records[1].update(self.changes.get(n, {}))
        result = dict(answer={"matches": records[::-1]}, seconds=1,
                      usage=dict(input_tokens=10, cached_input_tokens=0, output_tokens=2, reasoning_output_tokens=1))
        save(cache, [result])
        return dict(result, cached=False)

    def test_reuse_exact_development_requests_and_preserve_case_shape(self):
        rows = {n: chapter(n) for n in range(40, 58) if n != 51}
        expected = [*range(41, 51), 53, 54]
        self.changes[41] = {"confidence": "partial", "note": "Shared boundary"}
        block = private_dir(private_dir(self.args.out) / "blocks") / "0000"
        stage = SimpleNamespace(**{**vars(self.args), "out": block})
        answers = trials(stage, [job(rows[n]["chinese"], pick(rows[n])) for n in expected], self.reply)
        self.assertEqual([n for n, _, _ in self.requests], expected)
        self.requests.clear()
        result = sample.run(list(reversed(rows.values())), self.args, self.reply)
        self.assertFalse(self.requests)
        self.assertEqual(result, load(self.args.out / "cases.jsonl"))
        self.assertEqual([c["chapter"] for c in result], [n for n in expected for _ in range(2)])
        self.assertEqual(result[1], align(pick(rows[41])[1], rows[41]["chinese"], answers[0]["matches"][0], []))
        selection = load(self.args.out / "selection.jsonl")
        self.assertEqual([r["chapter"] for r in selection], list(range(41, 55)))
        self.assertEqual([r["status"] for r in selection[10:12]], ["excluded", "missing_previous"])
        self.assertEqual(selection[0]["partial"], 1)
        self.assertEqual(result, sample.run(list(rows.values()), self.args, self.reply))
        self.assertFalse(self.requests)
        with self.assertRaises(InferenceError):
            sample.resume("synthetic", {}, block / "calls/0000")

    def test_fill_only_the_shortfall_and_check_both_endpoints(self):
        self.args.count = 3
        self.changes = {41: {"first_cue": "丁。"}, 42: {"confidence": "uncertain"}, 44: {"last": 99}}
        cases = sample.run([chapter(n) for n in range(40, 48)], self.args, self.reply)
        self.assertEqual([c["chapter"] for c in cases], [43, 43, 45, 45, 46, 46])
        self.assertEqual(self.requests, [
            (41, "0000", "0000"), (42, "0000", "0001"), (43, "0000", "0002"),
            (44, "0001", "0000"), (45, "0001", "0001"), (46, "0002", "0000"),
        ])
        selection = load(self.args.out / "selection.jsonl")
        self.assertEqual([r["status"] for r in selection],
                         ["unverified", "uncertain", "selected", "unverified", "selected", "selected"])
        self.assertEqual([(r["chapter"], f'{r["block"]:04}', f'{r["request"]:04}') for r in selection],
                         self.requests)

    def test_exhaustion_includes_absent_last_chapter_and_never_publishes_short_cases(self):
        self.args.end = 46
        rows = [chapter(n) for n in (41, 42, 44, 45)]
        rows[1]["english"] = ["Short."]
        with self.assertRaises(sample.InsufficientSample):
            sample.run(rows, self.args, self.reply)
        selection = load(self.args.out / "selection.jsonl")
        self.assertEqual([r["status"] for r in selection],
                         ["missing_previous", "no_windows", "missing", "missing_previous", "selected", "missing"])
        self.assertFalse((self.args.out / "cases.jsonl").exists())
        self.assertEqual(self.requests, [(45, "0000", "0000")])

    def test_custom_novel_accepts_chapter_51(self):
        self.args.split = "custom"
        self.args.start, self.args.end, self.args.count = 51, 52, 2
        rows = [chapter(n) for n in (52, 50, 51)]
        cases = sample.run(rows, self.args, self.reply)
        self.assertEqual([c["chapter"] for c in cases], [51, 51, 52, 52])
        rows[1]["english"][0] = "Changed predecessor"
        with self.assertRaises(ValueError):
            sample.run(rows, self.args, self.reply)

    def test_stop_on_schema_identity_or_transport_error(self):
        self.args.count = 1
        for i, failure in enumerate([{"first": True}, {"id": "alien"}, {"confidence": "low"}, "transport"]):
            self.args.out = self.root / f"attempt-{i}"
            self.changes = {41: failure}
            self.requests.clear()
            with self.subTest(i), self.assertRaises((ValueError, RuntimeError)):
                sample.run([chapter(n) for n in (40, 41, 42)], self.args, self.reply)
            self.assertEqual(self.requests, [(41, "0000", "0000")])
            self.assertTrue((self.args.out / "blocks/0000/plan.json").is_file())
            self.assertFalse((self.args.out / "cases.jsonl").exists())

    def test_reject_invalid_sources_or_settings_before_any_requests(self):
        for rows in ([chapter(41)] * 2, [chapter(True)], [dict(chapter(41), chinese=[" "])]):
            with self.assertRaises(ValueError):
                sample.run(rows, self.args, self.reply)
        for change in (dict(split="unknown"), dict(count=0), dict(retry_failed=5),
                       dict(start=40), dict(end=75), dict(start=73, end=72), dict(count=13)):
            args = SimpleNamespace(**{**vars(self.args), **change})
            with self.subTest(change), self.assertRaises(ValueError):
                sample.run([chapter(40), chapter(41)], args, self.reply)
        self.assertFalse(self.requests)
        self.assertFalse(self.args.out.exists())
