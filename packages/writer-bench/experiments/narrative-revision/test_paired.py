import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from paired import extract, main, read_pair


def document(body):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN"\n'
        '"http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">\n'
        '<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Fixture</title><link/></head>'
        f"<body>{body}</body></html>"
    ).encode()


def left(n):
    return f"OEBPS/Text/{n:04}_Chapter_{n}_Private.xhtml"


def right(n):
    # A gap earlier in the raw edition changes its slot offset.
    return f"OEBPS/Text/{n - 3:04}_{n}_.xhtml"


def en(n):
    return document(
        f"<h1>Chapter {n}: Test</h1><p>One <i>bright</i> day.<br/>\nTwo<br/><br/>lines.</p>"
        "<p>Three &amp; <em>four</em>.</p>"
    )


def zh(n):
    return document(
        f"<h1>第{n}章 例</h1><br/>第{n}章 例<br/><br/>甲。<br/>乙。<br/>(本章完)"
    )


class PairTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.en = self.root / "secret-en.epub"
        self.zh = self.root / "secret-zh.epub"
        self.out = self.root / "out"
        self.books({left(7): en(7)}, {right(7): zh(7)})

    def books(self, english, chinese):
        for path, entries, mode in ((self.en, english, ZIP_STORED), (self.zh, chinese, ZIP_DEFLATED)):
            with ZipFile(path, "w", mode) as archive:
                for name, data in entries.items():
                    archive.writestr(name, data)

    def cli(self, *, end=7, fail=False):
        output, errors = StringIO(), StringIO()
        args = ["--english", str(self.en), "--chinese", str(self.zh), "--start", "7",
                "--end", str(end), "--out", str(self.out)]
        with redirect_stdout(output), redirect_stderr(errors):
            if fail:
                with self.assertRaises(SystemExit):
                    main(args)
                self.assertNotIn("secret", errors.getvalue())
                self.assertNotIn(str(self.root), errors.getvalue())
                self.assertEqual(output.getvalue(), "")
                return
            main(args)
        self.assertEqual(errors.getvalue(), "")
        return json.loads(output.getvalue())

    def test_slots_order_breaks_and_raw_digests(self):
        self.books(
            {left(9): en(9), left(7): en(7), left(8): en(8), "other/0007_Chapter_7_Test.xhtml": b"bad"},
            {right(7): zh(7), right(9): zh(9), "OEBPS/Text/0008_8_bad.xhtml": b"bad"},
        )
        pair = read_pair(self.en, self.zh, 7)
        self.assertEqual(pair, {
            "chapter": 7, "english": ["One bright day.\nTwo\n\nlines.", "Three & four."],
            "chinese": ["甲。", "乙。"],
            "en_sha256": sha256(en(7)).hexdigest(), "zh_sha256": sha256(zh(7)).hexdigest(),
        })
        self.assertEqual(self.cli(end=9), {"chapters": 2, "failed": 1})
        rows = list(map(json.loads, (self.out / "chapters.jsonl").read_bytes().splitlines()))
        inventory = list(map(json.loads, (self.out / "inventory.jsonl").read_bytes().splitlines()))
        self.assertEqual([row["chapter"] for row in rows], [7, 9])
        self.assertEqual(rows[0], {key: pair[key] for key in ("chapter", "english", "chinese")})
        self.assertEqual(inventory, [
            {"chapter": 7, "status": "ok", "en_sha256": pair["en_sha256"], "zh_sha256": pair["zh_sha256"]},
            {"chapter": 8, "status": "zh_missing", "en_sha256": sha256(en(8)).hexdigest()},
            {"chapter": 9, "status": "ok", "en_sha256": sha256(en(9)).hexdigest(),
             "zh_sha256": sha256(zh(9)).hexdigest()},
        ])

    def test_ambiguous_oversized_and_misnumbered(self):
        self.books(
            {left(7): en(7), left(7).replace("Private", "Two"): en(7),
             "OEBPS/Text/0009_Chapter_8_Test.xhtml": en(8), left(9): en(10)},
            {right(7): zh(7), "OEBPS/Text/0008_7_.xhtml": zh(7),
             right(8): b"x" * (256 * 1024 + 1), right(9): zh(10)},
        )
        rows, inventory = extract(self.en, self.zh, 7, 10)
        self.assertEqual(rows, [])
        self.assertEqual([r["status"] for r in inventory], [
            "en_ambiguous+zh_ambiguous", "en_misnumbered+zh_oversized",
            "en_heading+zh_heading", "en_missing+zh_missing",
        ])
        self.assertEqual(set(inventory[0]), {"chapter", "status"})
        self.assertEqual(inventory[2]["zh_sha256"], sha256(zh(10)).hexdigest())
        with self.assertRaisesRegex(ValueError, "^en_ambiguous\\+zh_ambiguous$"):
            read_pair(self.en, self.zh, 7)
        self.assertEqual(self.cli(end=10), {"chapters": 0, "failed": 4})
        self.assertEqual((self.out / "chapters.jsonl").read_bytes(), b"")

    def test_reject_silent_text_loss_or_unverified_boundary(self):
        for data in [
            b"\xff", b"<bad>", b"<!DOCTYPE html [<!ENTITY x 'secret'>]><html/>",
            en(7).replace(b"xhtml11.dtd", b"secret.dtd"),
            document("<h1>Chapter 70: Test</h1><p>secret</p>"),
            document("<h1>Chapter 7: Test</h1><p/>"),
            document("<h1>Chapter 7: Test</h1><p>secret</p>hidden"),
            document("<h1>Chapter 7: Test</h1><script>secret</script>"),
            document("<h1>Chapter 7: Test</h1><p><i><b>secret</b></i></p>"),
            document("<h1>Chapter 7: Test</h1><p>text<br>secret</br></p>"),
            document("<h1>Chapter 7: Test</h1><p>text<img/></p>"),
            en(7).replace(b"</html>", b"<body>secret</body></html>"),
        ]:
            self.books({left(7): data}, {right(7): zh(7)})
            with self.subTest(), self.assertRaisesRegex(ValueError, "^en_(xml|heading|markup|empty)$"):
                read_pair(self.en, self.zh, 7)
        for data in [
            zh(7).replace("第7章 例".encode(), b"secret", 1),
            zh(7).replace("第7章 例<br".encode(), b"secret<br"),
            zh(7).replace("(本章完)".encode(), b"secret"),
            zh(7).replace(b"<br/>", b"<p>secret</p>", 1),
            zh(7).replace(b"<br/>", b"<br>secret</br>", 1),
        ]:
            self.books({left(7): en(7)}, {right(7): data})
            with self.subTest(), self.assertRaisesRegex(ValueError, "^zh_(heading|boundaries|markup)$"):
                read_pair(self.en, self.zh, 7)

    def test_corruption_is_local_and_diagnostics_are_private(self):
        self.books({left(7): en(7), left(8): en(8)}, {right(7): zh(7), right(8): zh(8)})
        self.en.write_bytes(self.en.read_bytes().replace(b"bright", b"secret", 1))
        rows, inventory = extract(self.en, self.zh, 7, 8)
        self.assertEqual([r["chapter"] for r in rows], [8])
        self.assertEqual(inventory[0], {
            "chapter": 7, "status": "en_unreadable", "zh_sha256": sha256(zh(7)).hexdigest(),
        })
        self.en.write_bytes(b"secret")
        self.cli(fail=True)
        self.assertFalse(self.out.exists())
        with self.assertRaisesRegex(ValueError, "^Cannot read the paired archives$"):
            read_pair(self.en, self.zh, 7)

    def test_invalid_range(self):
        for n in (0, -1, True, 7.0, "7"):
            with self.subTest(n), self.assertRaises(ValueError):
                read_pair(self.en, self.zh, n)
        self.cli(end=6, fail=True)
        self.assertFalse(self.out.exists())

    def test_owner_only_and_immutable_replay(self):
        self.cli()
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o700)
        files = list(self.out.iterdir())
        self.assertEqual(len(files), 2)
        self.assertTrue(all(path.stat().st_mode & 0o777 == 0o600 for path in files))
        original = {path: path.read_bytes() for path in files}
        self.cli()
        self.books({left(7): en(7).replace(b"bright", b"grey")}, {right(7): zh(7)})
        self.cli(fail=True)
        self.assertEqual({path: path.read_bytes() for path in files}, original)
        self.books({left(7): en(7)}, {right(7): zh(7)})
        files[0].chmod(0o644)
        self.cli(fail=True)

    def test_refuse_git_or_public_output(self):
        self.out.mkdir()
        self.out.chmod(0o755)
        self.cli(fail=True)
        self.out.chmod(0o700)
        (self.root / ".git").touch()
        self.cli(fail=True)
        self.assertFalse(list(self.out.iterdir()))
