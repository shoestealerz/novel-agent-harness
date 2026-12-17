import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from protocol import digest, save
from transfer import build, passage


class TransferTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.english = self.root / "en.epub"
        self.chinese = self.root / "zh.epub"
        self.key = self.root / "key.jsonl"
        self.rows = []
        with ZipFile(self.english, "w") as en, ZipFile(self.chinese, "w") as zh:
            for n in range(1, 13):
                text = "An <i>old</i> farmer waits. " * 25
                left = (
                    f"<html><body><h1>Chapter {n}: Fog</h1><p>Rain.</p>"
                    f"<p>{text}</p><p>Night.</p></body></html>"
                ).encode()
                right = (
                    f"<html><body><h1>第{n}章 雾</h1><br/>第{n}章 雾<br/>雨。"
                    "<br/><br/>老人。<br/>等候。<br/>夜。<br/>(本章完)</body></html>"
                ).encode()
                en.writestr(f"OEBPS/Text/{n:04}_Chapter_{n}_Fog.xhtml", left)
                zh.writestr(f"OEBPS/Text/{n - 1:04}_{n}_.xhtml", right)
                self.rows.append({
                    "chapter": n, "english": [2, 2], "chinese": [2, 3],
                    "note": "shared boundary" if n == 1 else "",
                    "en_sha256": sha256(left).hexdigest(), "zh_sha256": sha256(right).hexdigest(),
                })
            en.writestr("OEBPS/Text/0041_Chapter_41_Fog.xhtml", b"invalid")
        save(self.key, self.rows)

    def test_replay_and_context(self):
        cases = build(self.english, self.chinese, self.key, digest(self.rows))
        self.assertEqual(len({case["id"] for case in cases}), 12)
        first = cases[0]
        self.assertEqual(first["english"], [("An old farmer waits. " * 25).strip()])
        self.assertEqual(first["before"], ["Rain."])
        self.assertEqual(first["after"], ["Night."])
        self.assertEqual(first["chinese"], ["雨。", "老人。", "等候。", "夜。"])
        self.assertEqual(first["zh_start"], 1)
        self.assertEqual(first["zh_focus"], [2, 3])
        self.assertEqual(first["alignment"]["id"], first["id"])
        self.assertEqual(first["alignment"]["confidence"], "partial")
        self.assertEqual(cases[1]["alignment"]["confidence"], "clear")

    def test_key_and_chapter_locks(self):
        with self.assertRaisesRegex(ValueError, "annotation key"):
            build(self.english, self.chinese, self.key)
        for i, patch in enumerate([{"chapter": 0}, {"chapter": 41}, {"chapter": 2},
                                   {"zh_sha256": self.rows[1]["zh_sha256"]}]):
            key = self.root / f"invalid-{i}.jsonl"
            rows = [self.rows[0] | patch, *self.rows[1:]]
            save(key, rows)
            with self.subTest(i), self.assertRaises(ValueError):
                build(self.english, self.chinese, key, digest(rows))

    def test_bad_interval_or_length(self):
        for patch in [{"english": [0, 1]}, {"chinese": [2, 1]}, {"chinese": [1, 4]}, {"english": [True, 2]}]:
            with self.subTest(patch), self.assertRaisesRegex(ValueError, "range"):
                passage(self.rows[0] | patch, ["a", "b " * 100], ["甲", "乙", "丙"])
        for size in [99, 221]:
            with self.assertRaisesRegex(ValueError, "size"):
                passage(self.rows[0], ["a", "b " * size], ["甲", "乙", "丙"])
