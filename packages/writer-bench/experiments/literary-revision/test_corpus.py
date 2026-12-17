import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from corpus import CorpusError, import_epubs, paragraphs


def fixture(folder, language, *, swap=False, missing=False, duplicate=False):
    english = language == "english"
    package = "EPUB/content.opf" if english else "EPUB/book.opf"
    path = folder / (language + ".epub")
    digest = sha256()
    with ZipFile(path, "w") as archive:
        archive.writestr("META-INF/container.xml", (
            f'<container><rootfiles><rootfile full-path="{package}"/></rootfiles></container>'
        ))
        manifest, spine = [], []
        for i, number in enumerate(range(1567, 1595), 1):
            tens, units = divmod(number - 1500, 10)
            title = f"第一千五百{'六七八九'[tens - 6]}十{' 一二三四五六七八九'[units].strip()}章"
            href = f"text/ch{i:03}.xhtml" if english else f"chapter-{number}.xhtml"
            manifest.append(f'<item id="s{i}" href="{href}"/>')
            spine.append(f'<itemref idref="s{i}"/>')
            if missing and number == 1594:
                continue
            body = f"<h1>{title}</h1><p>灯熄了。{number}</p>"
            if english:
                body = (
                    f"<section><h1>Chapter {number} — Night</h1>"
                    "<p>The <em>lamp</em> went out.</p><hr/>"
                    "<blockquote><p>One<br/>\ntwo<br/>three</p></blockquote></section>"
                )
            data = f'<html xmlns="http://www.w3.org/1999/xhtml"><body>{body}</body></html>'.encode()
            archive.writestr("EPUB/" + href, data)
            digest.update(sha256(data).digest())
        if swap:
            spine[0], spine[1] = spine[1], spine[0]
        if duplicate:
            manifest.append(manifest[0])
        # An out-of-scope chapter must never be parsed, even if it precedes the OPF.
        extra = "text/ch029.xhtml" if english else "chapter-1595.xhtml"
        archive.writestr("EPUB/" + extra, b"\xff")
        archive.writestr(package, (
            f'<package><manifest>{"".join(reversed(manifest))}<item id="extra" href="{extra}"/>'
            f'</manifest><spine>{"".join(spine)}<itemref idref="extra"/></spine></package>'
        ))
    return path, digest.hexdigest()


class CorpusTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / "corpus"

    def build(self, **options):
        english, left = fixture(self.folder, "english")
        chinese, right = fixture(self.folder, "chinese", **options)
        return import_epubs(english, chinese, self.output, {"english": left, "chinese": right})

    def test_splits_and_manifest(self):
        manifest = self.build()
        self.assertEqual(manifest, json.loads((self.output / "manifest.json").read_bytes()))
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o700)
        for file in self.output.iterdir():
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
        for split, first, last in [("development", 1567, 1576), ("qualification", 1577, 1582), ("final", 1583, 1594)]:
            data = (self.output / f"{split}.jsonl").read_bytes()
            self.assertEqual(sha256(data).hexdigest(), manifest["splits"][split]["sha256"])
            rows = list(map(json.loads, data.splitlines()))
            self.assertEqual([row["chapter"] for row in rows], list(range(first, last + 1)))
            for row in rows:
                self.assertEqual(row["split"], split)
                self.assertEqual(row["english"], ["The lamp went out.", "One\ntwo\nthree"])
                self.assertEqual(row["chinese"], [f"灯熄了。{row['chapter']}"])
        self.assertEqual(manifest["sources"]["english"]["chapters"][0]["breaksAfter"], [1])
        self.assertNotIn("lamp", json.dumps(manifest))
        with self.assertRaisesRegex(CorpusError, "new directory"):
            self.build()

    def test_reject_invalid_structure_before_publication(self):
        for option in ["swap", "missing", "duplicate"]:
            with self.subTest(option), self.assertRaises(CorpusError):
                self.build(**{option: True})
            self.assertFalse(self.output.exists())

    def test_wrong_edition(self):
        english, _ = fixture(self.folder, "english")
        chinese, _ = fixture(self.folder, "chinese")
        with self.assertRaisesRegex(CorpusError, "registered edition"):
            import_epubs(english, chinese, self.output)
        self.assertFalse(self.output.exists())

    def test_refuse_git_through_symlink(self):
        (self.folder / ".git").touch()
        link = self.folder / "alias"
        link.symlink_to(self.folder)
        with self.assertRaisesRegex(CorpusError, "outside Git"):
            import_epubs(None, None, link / "corpus")

    def test_reject_wrong_heading_and_non_paragraph_content(self):
        for fragment in [
            "<p/>", "<p> </p>", "private", "<script>private</script>", "<em>private</em>",
            "<p><a>private</a></p>", "<hr>private</hr>", "<h1>Chapter 1567</h1>",
        ]:
            with self.subTest(fragment), self.assertRaises(CorpusError) as error:
                paragraphs(
                    f"<html><body><h1>Chapter 1567</h1><p>Test</p>{fragment}</body></html>".encode(),
                    "english", 1567,
                )
            self.assertNotIn("private", str(error.exception))
        for data in [
            b"<html><body><h1>Chapter 15670</h1><p>private</p></body></html>",
            b"<!DOCTYPE html [<!ENTITY a 'private'>]><html/>",
            b"<malformed>", b"\xff",
        ]:
            with self.subTest(data), self.assertRaises(CorpusError):
                paragraphs(data, "english", 1567)
