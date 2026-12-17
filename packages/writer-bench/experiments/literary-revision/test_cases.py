import tempfile
import unittest
from pathlib import Path

from cases import align, glossary, job, pick, windows


class Excerpts(unittest.TestCase):
    def setUp(self):
        self.chapter = {"chapter": 10, "english": [(str(n) + " echo " * 42).strip() for n in range(24)]}

    def test_deterministic_halves(self):
        chunks = pick(self.chapter)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks, pick(self.chapter))
        self.assertLessEqual(chunks[0]["start"] + len(chunks[0]["english"]), chunks[1]["start"])
        self.assertNotEqual(chunks[0]["id"], chunks[1]["id"])
        with self.assertRaises(ValueError):
            pick({"chapter": 10, "english": ["short"]})

    def test_full_windows_and_breaks(self):
        lines = self.chapter["english"]
        result = pick(self.chapter, True, [2])
        self.assertEqual([line for c in result for line in c["english"]], lines)
        self.assertEqual(result[0]["english"], lines[:2])
        self.assertEqual(result[1]["before"], lines[:2])
        self.assertEqual(result[-1]["after"], [])
        self.assertEqual(windows(["one", "two two two", "three"], 2), [(0, 2), (2, 3)])
        with self.assertRaises(ValueError):
            windows(["first", " "])

    def test_anchor_and_context(self):
        case = pick(self.chapter)[0]
        source = ["甲", "乙", "丙", "朝钟", "暮鼓", "丁", "戊", "己"]
        proof = {"first": 4, "last": 5, "first_cue": "朝", "last_cue": "鼓"}
        result = align(case, source, proof, [(1, "朝钟", "echo"), (10, "暮鼓", "echo")])
        self.assertEqual(result["zh_start"], 2)
        self.assertEqual(result["chinese"], source[1:-1])
        self.assertEqual(result["terms"], [["朝钟", "echo"]])
        for invalid in ({"first": 0}, {"last": 3}, {"last": 9}, {"last_cue": "甲"}, {"first_cue": ""}):
            with self.assertRaises(ValueError):
                align(case, source, {**proof, **invalid}, [])
        self.assertNotIn('"chapter":10', job(source, [case])[0])

    def test_glossary_excludes_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "terms"
            f.write_text("| 朝钟 | Bell | [EN 1] · [EN 7] | hidden |\n| 日月 | Sun / Moon | [EN 3] | note |")
            self.assertEqual(glossary(f), [(7, "朝钟", "Bell")])
