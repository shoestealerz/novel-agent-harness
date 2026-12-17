from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cases import align, pick
from chapter import prepare, write_copy
from edit import render


class ChapterTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.en = self.root / "source.txt"
        self.zh = self.root / "raw.txt"
        self.out = self.root / "private" / "review.txt"
        self.raw = "\ufeff\t\r\n  “Don’t\twait.”  \r\n\t\n\u3000I'm here.\t\r\n\r\tI'm here.  "
        self.en.write_bytes(self.raw.encode())
        self.zh.write_bytes("\ufeff\u3000“别等。”\r\n\n我来了。\n".encode())
        self.chapter = prepare(self.en, self.zh)
        self.cases = pick(self.chapter, full=True, breaks=[1, 2])
        self.rows = [render(case, case, "draft") for case in self.cases]

    def test_round_trip_with_unequal_paragraph_counts(self):
        self.assertEqual(self.chapter, {
            "chapter": 1, "split": "custom", "english": ["“Don’t\twait.”", "I'm here.", "I'm here."],
            "chinese": ["“别等。”", "我来了。"],
        })
        focus, = pick(self.chapter, full=True)
        case = align(focus, self.chapter["chinese"], {
            "id": focus["id"], "first": 1, "last": 2, "first_cue": "别等", "last_cue": "来了",
            "confidence": "clear", "note": "",
        }, [])
        write_copy(self.en, [case], [render(case, case, "original")], self.out)
        self.assertEqual(self.out.read_bytes(), self.raw.encode())
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.out.parent.stat().st_mode & 0o777, 0o700)

    def test_match_repeated_paragraphs_by_index_and_unordered_ids(self):
        self.rows[2] = render(self.cases[2], {"english": ["“I’m already here.”"]}, "draft")
        write_copy(self.en, self.cases[::-1], self.rows[1:] + self.rows[:1], self.out)
        self.assertEqual(self.out.read_bytes(), self.raw.replace("\tI'm here.", "\t“I’m already here.”").encode())
        self.assertEqual(self.en.read_bytes(), self.raw.encode())

    def test_reject_invalid_inputs(self):
        for bad in [b"", b" \t\n", b"\xff", b"a\x00b", "a\ufeffb".encode(), "a\u2028b".encode()]:
            self.zh.write_bytes(bad)
            with self.subTest(bad), self.assertRaises(ValueError):
                prepare(self.en, self.zh)

    def test_reject_incomplete_or_mismatched_layout(self):
        cases = self.cases
        for group in [
            [], cases[:-1], cases[1:], cases[:1] + cases[2:], cases + cases[:1],
            *[[cases[0] | patch, *cases[1:]] for patch in [
                {"chapter": True}, {"chapter": 2}, {"start": True}, {"start": 2},
                {"id": cases[2]["id"]}, {"english": []}, {"english": ["Different."]}, {"after": []},
            ]],
        ]:
            with self.subTest(group), self.assertRaises(ValueError):
                write_copy(self.en, group, [render(c, c, "draft") for c in group], self.out)
        self.en.write_bytes(self.raw.replace("Don’t", "Do").encode())
        with self.assertRaises(ValueError):
            write_copy(self.en, cases, self.rows, self.out)
        self.assertFalse(self.out.exists())

    def test_reject_bad_proposals_without_publishing(self):
        rows = self.rows
        bad = [
            {"input": "stale"}, {"id": "foreign"}, {"method": "other"}, {"changed": False},
            {"status": "invalid"}, {"status": "withheld"}, {"status": "edited"}, {"english": []},
        ]
        for line in ["", " x", "x\t", "x\ny", "x\ry", "x\0y", "x\u2029y", "\ufeffx"]:
            bad.append({"english": [line], "status": "edited", "changed": 1})
        for group in [rows[1:], rows + rows[:1], *[[rows[0] | patch, *rows[1:]] for patch in bad]]:
            with self.subTest(group), self.assertRaises(ValueError):
                write_copy(self.en, self.cases, group, self.out)
        self.assertFalse(self.out.exists())

    def test_never_overwrite_or_export_to_git(self):
        link = self.root / "alias"
        link.symlink_to(self.en)
        for destination in [self.en, self.zh, link]:
            original = destination.read_bytes()
            with self.assertRaises(FileExistsError):
                write_copy(self.en, self.cases, self.rows, destination)
            self.assertEqual(destination.read_bytes(), original)
        (self.root / ".git").touch()
        with self.assertRaises(ValueError):
            write_copy(self.en, self.cases, self.rows, self.out)
        self.assertFalse(self.out.exists())
