"""Exercise chapter drift, cross-block runs, source gaps and binding checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import correspondence as cp
from protocol import digest, save


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.en = {}
        self.zh = {}
        self.rows = []
        for i, part in enumerate(("spring", "summer", "autumn", "winter")):
            en = [f"The sound of {part}.", "A bird flew off.", f"Now {part} was past."]
            zh = ["北方" + "春夏秋冬"[i] + "日。", "鸟飞了。", "这季节过去了。"]
            self.en[21+i] = dict(chapter=21+i, status="ok", sha256=digest(en), paragraphs=en)
            self.zh[18+i] = dict(chapter=18+i, status="ok", sha256=digest(zh), paragraphs=zh)
            self.rows.append(dict(chapter=21+i, input=digest(en), status="exact", source=18+i,
                                  source_sha256=digest(zh), radius=8, en_start=en[0], en_end=en[-1],
                                  zh_start=zh[0], zh_end=zh[-1]))

    def test_drift_and_gap(self):
        self.assertEqual(cp.validate(self.en, self.zh, self.rows), [21, 22])
        without_second = [self.rows[0], *self.rows[2:]]
        with self.assertRaises(ValueError):
            cp.validate(self.en, self.zh, without_second)
        self.rows[1] = dict(chapter=22, input=self.en[22]["sha256"], source=None,
                            source_sha256=None, radius=8, status="absent")
        self.assertEqual(cp.validate(self.en, self.zh, self.rows), [])

    def test_changed_evidence_and_repeated_source(self):
        for change in (dict(source=18), dict(input="x"), dict(source_sha256="y"), dict(radius=2),
                       dict(en_end="The other bird."), dict(zh_start="北方"), dict(status="unsupported")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                cp.validate(self.en, self.zh, [self.rows[0], dict(self.rows[1], **change), *self.rows[2:]])
        self.zh[22] = dict(self.zh[18], chapter=22)
        with self.assertRaises(ValueError):
            cp.validate(self.en, self.zh, self.rows)

    def test_partial_or_nonconsecutive_source(self):
        self.zh[22] = dict(self.zh.pop(21), chapter=22)
        self.rows[-1]["source"] = 22
        self.assertEqual(cp.validate(self.en, self.zh, self.rows), [21])
        self.rows[0] = dict(chapter=21, input=self.en[21]["sha256"], source=None,
                            source_sha256=None, radius=8, status="partial")
        self.assertEqual(cp.validate(self.en, self.zh, self.rows), [])

    def test_cross_block_export_and_refuse_overwrite(self):
        with TemporaryDirectory() as name:
            base = Path(name)
            args = SimpleNamespace(english=base / "en", chinese=base / "zh", matches=[], out=base / "out")
            save(args.english, self.en.values())
            save(args.chinese, self.zh.values())
            for rows in (self.rows[:2], self.rows[2:]):
                block = base / str(rows[0]["chapter"])
                args.matches.append(block / "matches.jsonl")
                save(args.matches[-1], rows)
                save(block / "search.json", [dict(english=digest(self.en), chinese=digest(self.zh),
                                                 start=rows[0]["chapter"], end=rows[-1]["chapter"], radius=8)])
            result = cp.run(args)
            self.assertEqual(result, dict(examined=4, exact=4, triples=2, exported=4))
            self.assertEqual(cp.run(args), result)
            chinese = args.out / "22-chinese.txt"
            self.assertEqual(chinese.read_text().splitlines()[0], self.zh[19]["paragraphs"][0])
            chinese.write_bytes(b"another draft")
            with self.assertRaises(ValueError):
                cp.run(args)
            self.assertEqual(chinese.read_bytes(), b"another draft")
