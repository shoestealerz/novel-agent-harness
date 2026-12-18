"""Synthetic extraction of separately numbered editions with no text outside fixtures."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZIP_BZIP2, ZIP_DEFLATED, ZipFile, ZipInfo

import editions
from protocol import load
from test_paired import en, left, right, zh


class EditionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.en = self.root / "private-en.epub"
        self.zh = self.root / "private-zh.epub"
        self.out = self.root / "result"
        with ZipFile(self.en, "w") as book:
            book.writestr(left(9), en(9))
            book.writestr(left(7), en(7))
        with ZipFile(self.zh, "w", ZIP_DEFLATED) as book:
            book.writestr(right(24), zh(24))
            book.writestr(right(23), zh(23))
            book.writestr(right(7), b"ignored")

    def cli(self, *, fail=False, first="7", last="24"):
        stdout, stderr = StringIO(), StringIO()
        args = ["--english", str(self.en), "--chinese", str(self.zh), "--out", str(self.out),
                "--en-start", first, "--en-end", "9", "--zh-start", "23", "--zh-end", last]
        with redirect_stdout(stdout), redirect_stderr(stderr):
            if fail:
                with self.assertRaises(SystemExit):
                    editions.main(args)
                self.assertEqual(stdout.getvalue(), "")
                self.assertNotIn(str(self.root), stderr.getvalue())
                self.assertNotIn("private-", stderr.getvalue())
                return
            editions.main(args)
        self.assertEqual(stderr.getvalue(), "")
        return json.loads(stdout.getvalue())

    def test_disjoint_ranges_original_bytes_and_divisions(self):
        self.assertEqual(self.cli(), {"english": {"ok": 2, "failed": 1}, "chinese": {"ok": 2, "failed": 0}})
        english = load(self.out / "english.jsonl")
        self.assertEqual([r["chapter"] for r in english], [7, 8, 9])
        self.assertEqual(english[0], dict(chapter=7, status="ok", sha256=sha256(en(7)).hexdigest(),
                                          paragraphs=["One bright day.\nTwo\n\nlines.", "Three & four."]))
        self.assertEqual(english[1], {"chapter": 8, "status": "missing"})
        self.assertEqual(load(self.out / "chinese.jsonl"), [
            dict(chapter=n, status="ok", sha256=sha256(zh(n)).hexdigest(), paragraphs=["甲。", "乙。"])
            for n in (23, 24)
        ])
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o700)
        self.assertTrue(all(p.stat().st_mode & 0o777 == 0o600 for p in self.out.iterdir()))

    def test_duplicate_numbers_markup_and_invalid_boundaries_are_local(self):
        with ZipFile(self.zh, "a") as book:
            book.writestr("OEBPS/Text/0035_23_.xhtml", zh(23))
            book.writestr(right(25), zh(26))
            book.writestr(right(26), zh(26).replace("(本章完)".encode(), b"private-tail"))
            book.writestr(right(27), zh(27).replace(b"<br/>", b"<p>private-note</p>", 1))
            book.writestr(right(28), b"<private-incomplete>")
            book.writestr(right(29), b" " * (256 * 1024 + 1))
        rows = editions.extract(self.zh, "zh", 23, 29)
        self.assertEqual([r["status"] for r in rows],
                         ["ambiguous", "ok", "heading", "boundaries", "markup", "xml", "oversized"])
        self.assertTrue(all(set(r) == {"chapter", "status"} for r in rows if r["status"] != "ok"))
        self.assertNotIn("private-", json.dumps(rows))

    def test_unsafe_duplicate_and_corrupt_members(self):
        link = ZipInfo(left(11))
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with ZipFile(self.en, "a") as book:
            with self.assertWarns(UserWarning):
                book.writestr(left(7), en(7))
            book.writestr("OEBPS/Text/0009_Chapter_10_Private.xhtml", en(10))
            book.writestr(link, en(11))
            book.writestr(left(12).replace("Private", "Private\\name"), en(12))
            book.writestr(left(13), en(13), compress_type=ZIP_BZIP2)
            book.writestr("../" + left(14), en(14))
        self.en.write_bytes(self.en.read_bytes().replace(b"bright", b"secret", 1))
        rows = editions.extract(self.en, "en", 7, 14)
        self.assertEqual([r["status"] for r in rows], [
            "ambiguous", "missing", "unreadable", "misnumbered", "unsupported", "unsupported",
            "unsupported", "missing",
        ])
        self.assertTrue(all(set(row) == {"chapter", "status"} for row in rows))
        self.zh.write_bytes(b"private-archive")
        self.cli(fail=True)
        self.assertFalse(self.out.exists())

    def test_inclusive_limit_and_reversed_or_invalid_ranges(self):
        self.assertEqual(len(editions.extract(self.en, "en", 7, 126)), 120)
        self.assertEqual(len(editions.extract(self.zh, "zh", 23, 23)), 1)
        for a, b in [(0, 2), (-1, 4), (True, 3), (3, 2), (3, 123), (3, 3.0)]:
            with self.subTest(a, b=b), self.assertRaises(ValueError):
                editions.extract(self.en, "en", a, b)
        self.cli(fail=True, first="private-invalid")
        self.cli(fail=True, last="143")
        self.assertFalse(self.out.exists())

    def test_private_immutable_resume_and_changed_member_with_identical_text(self):
        self.cli()
        original = {p: p.read_bytes() for p in self.out.iterdir()}
        self.cli()
        with ZipFile(self.zh, "w") as book:
            book.writestr(right(23), zh(23) + b"\n")
            book.writestr(right(24), zh(24))
        self.cli(fail=True)
        self.assertEqual({p: p.read_bytes() for p in self.out.iterdir()}, original)
        (self.out / "english.jsonl").unlink()
        self.cli(fail=True)
        self.assertFalse((self.out / "english.jsonl").exists())

    def test_reject_linked_public_or_tracked_outputs(self):
        self.out.mkdir(mode=0o700)
        path = self.out / "english.jsonl"
        path.symlink_to("missing")
        self.cli(fail=True)
        path.unlink()
        self.out.chmod(0o755)
        self.cli(fail=True)
        self.out.chmod(0o700)
        (self.root / ".git").touch()
        self.cli(fail=True)
        self.assertFalse(list(self.out.iterdir()))
