"""Synthetic tests. No real books are required or opened."""

import json
import os
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from import_epubs import (
    CorpusError,
    chinese_heading,
    import_epubs,
    member_number,
    paragraphs,
    read_edition,
)


def chapter(heading, content):
    return (
        '<html xmlns="http://www.w3.org/1999/xhtml">'
        f"<body><h1>{heading}</h1>{content}</body></html>"
    ).encode()


def fixtures(directory):
    english = {
        f"OEBPS/Text/{n:04d}_Chapter_{n}_item.xhtml": chapter(
            "Untitled" if n == 7 else f"Chapter {n}", f"<p>Test {n}</p>"
        )
        for n in range(1, 701)
    }
    edited = {
        f"OEBPS/ch{n}.xhtml": chapter(f"Chapter {n}", f"<p>Pair {n}</p>")
        for n in range(1595, 1655)
    }
    slots = [*range(1, 48), *range(49, 62)]
    raw = {
        f"OEBPS/RawUpdate/chapter-{slot:04d}.xhtml": chapter(
            chinese_heading(n), f"<p>甲{n}</p><p>乙</p>"
        )
        for n, slot in enumerate(slots, 1595)
    }

    paths = {}
    digests = {}
    for source, entries in {"ri": english, "ml_en": edited, "ml_zh": raw}.items():
        paths[source] = directory / f"{source}.epub"
        digests[source] = sha256(b"".join(sha256(x).digest() for x in entries.values())).hexdigest()
        with ZipFile(paths[source], "w") as archive:
            for name, data in reversed(entries.items()):
                archive.writestr(name, data)
            archive.writestr("OEBPS/nav.xhtml", b"SKIP-ME")
            if source == "ri":
                archive.writestr("OEBPS/Text/0701_Chapter_701_item.xhtml", b"SKIP-ME")
            if source == "ml_en":
                archive.writestr("OEBPS/ch1655.xhtml", b"SKIP-ME")
            if source == "ml_zh":
                archive.writestr("OEBPS/RawUpdate/chapter-0048.xhtml", b"SKIP-ME")
                archive.writestr("OEBPS/RawUpdate/chapter-0062.xhtml", b"SKIP-ME")
        # Spoil CRCs of excluded members. Any attempt to read one now fails.
        path = paths[source]
        path.write_bytes(path.read_bytes().replace(b"SKIP-ME", b"INVALID"))
    return paths, digests


class CorpusTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def test_boundaries_order_and_reproducibility(self):
        paths, editions = fixtures(self.directory)
        with ZipFile(paths["ri"]) as book, self.assertRaises(BadZipFile):
            book.read("OEBPS/Text/0701_Chapter_701_item.xhtml")
        output = self.directory / "corpus"
        manifest = import_epubs(paths, output, editions)
        self.assertEqual(manifest, json.loads((output / "manifest.json").read_bytes()))
        self.assertEqual(manifest, import_epubs(paths, self.directory / "again", editions))
        self.assertEqual(manifest["sources"]["ml_zh"]["alignmentReview"], [1646])
        self.assertEqual(manifest["sources"]["ml_zh"]["paragraphs"], 120)
        self.assertEqual(manifest["sources"]["ri"]["selectedSha256"], editions["ri"])
        if os.name == "posix":
            self.assertEqual(output.stat().st_mode & 0o077, 0)
            for file in output.iterdir():
                self.assertEqual(file.stat().st_mode & 0o077, 0)
        for split, start, end, first, last in [
            ("development", 1, 490, 1595, 1630),
            ("validation", 491, 560, 1631, 1642),
            ("sealed", 561, 700, 1643, 1654),
        ]:
            data = (output / (split + ".jsonl")).read_bytes()
            info = manifest["splits"][split]
            self.assertEqual(info["sha256"], sha256(data).hexdigest())
            rows = [json.loads(line) for line in data.splitlines()]
            self.assertEqual(info["records"], len(rows))
            expected = [
                dict(corpus="ri", split=split, chapter=n, english=[f"Test {n}"])
                for n in range(start, end + 1)
            ] + [
                dict(corpus="ml", split=split, chapter=n, english=[f"Pair {n}"], chinese=[f"甲{n}", "乙"])
                for n in range(first, last + 1)
            ]
            self.assertEqual(rows, expected)

    def test_heading_notes_and_inline_markup(self):
        data = chapter(
            "Chapter 2",
            "<nav><p>Page</p></nav><p>A <em>red</em> &amp; blue<br/>boat.</p>"
            "<p>新</p><div class='notes'><p>Metadata</p></div>",
        )
        self.assertEqual(paragraphs(data, "ri", 2), ["A red & blue\nboat.", "新"])

    def test_alignment_anomaly(self):
        for slot, number in [(47, 1641), (48, None), (49, 1642), (53, 1646), (61, 1654), (62, None)]:
            path = f"OEBPS/RawUpdate/chapter-{slot:04d}.xhtml"
            self.assertEqual(member_number("ml_zh", path), number)
        self.assertEqual(chinese_heading(1600), "第一千六百章")
        self.assertEqual(chinese_heading(1609), "第一千六百零九章")
        self.assertEqual(chinese_heading(1610), "第一千六百一十章")
        self.assertEqual(chinese_heading(1646), "第一千六百四十六章")
        with self.assertRaisesRegex(CorpusError, "inconsistent"):
            paragraphs(chapter("第1646章", "<p>甲</p>"), "ml_zh", 1646)

    def test_structural_failures_do_not_expose_text(self):
        for data in [
            b"\xff", b"<undisclosed>", b"<!DOCTYPE x [<!ENTITY x 'undisclosed'>]>",
            chapter("Chapter 8", "<p>undisclosed</p>"),
            chapter("Chapter 9", "undisclosed"), chapter("Chapter 9", "<p> </p>"),
            chapter("Chapter 9", "<p><script>undisclosed</script></p>"),
            chapter("Chapter 9", "<p>one</p><section>undisclosed</section>"),
            chapter("Chapter 9", "<nav><p>undisclosed</p></nav>"),
        ]:
            with self.assertRaises(CorpusError) as result:
                paragraphs(data, "ri", 9)
            self.assertNotIn("undisclosed", str(result.exception))

    def test_duplicate_missing_oversized_and_conflicting_ids(self):
        path = self.directory / "test.epub"
        for error, items in [
            ("duplicate", {"0001_Chapter_1_x": b"a", "0001_Chapter_1_y": b"b"}),
            ("missing", {"0002_Chapter_2_x": b"a"}),
            ("oversized", {"0001_Chapter_1_x": b"a" * 65537}),
            ("conflicting", {"0001_Chapter_701_x": b"a"}),
        ]:
            with ZipFile(path, "w") as archive:
                for name, data in items.items():
                    archive.writestr(f"OEBPS/Text/{name}.xhtml", data)
            with self.assertRaisesRegex(CorpusError, error):
                read_edition(path, "ri", "")

    def test_wrong_edition_does_not_publish(self):
        paths, _ = fixtures(self.directory)
        output = self.directory / "rejected"
        with self.assertRaisesRegex(CorpusError, "registered edition"):
            import_epubs(paths, output)
        self.assertFalse(output.exists())

    def test_refuse_overwrite_and_checkout_including_symlink(self):
        with self.assertRaisesRegex(CorpusError, "new directory"):
            import_epubs({}, self.directory)
        checkout = self.directory / "checkout"
        checkout.mkdir()
        (checkout / ".git").touch()
        link = self.directory / "alias"
        link.symlink_to(checkout, target_is_directory=True)
        with self.assertRaisesRegex(CorpusError, "outside Git"):
            import_epubs({}, link / "corpus")
        self.assertFalse((checkout / "corpus").exists())


if __name__ == "__main__":
    unittest.main()
