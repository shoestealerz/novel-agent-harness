"""Synthetic bilingual fixtures. Exercise HTML output without a model or server."""
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from edit import render as proposal
from protocol import save
from reader import publish, render


def passage(start=1, chapter=7):
    return {
        "id": f"{chapter}-{start}", "chapter": chapter, "start": start,
        "english": ["  A blue & green boat. ", "“Two  oars.”\nOne sail."],
        "before": ["Upstream."] if start > 1 else [], "after": [],
        "chinese": ["河水", "一条船", "双桨", "一帆", "入海"],
        "zh_start": 9, "zh_focus": [10, 12],
        "terms": [["双桨", "Two oars"]], "alignment": {"confidence": "partial", "note": "Check the boundary."},
    }


def edit(case, method="sea", line="  A  green boat. "):
    return proposal(case, {"english": [line, "“Two oars.”\nA sail."]}, method)


class Document(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.tags = []
        self.paragraphs = []
        self.current = None
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == "p":
            self.current = ""

    def handle_endtag(self, tag):
        if tag == "p":
            self.paragraphs.append(self.current)
            self.current = None

    def handle_data(self, data):
        if self.current is not None:
            self.current += data


class ReaderTests(unittest.TestCase):
    def test_exact_text_across_marks_and_independent_source_ranges(self):
        c = passage(4)
        a = edit(c)
        b = edit(c, "later method", "\tA <blue> boat & a mast.\u00a0")
        page = render([c], [[a], [b]])
        self.assertIn("English ¶4–5", page)
        self.assertIn("Chinese focus ¶10–12", page)
        self.assertIn("双桨</span> · Two oars", page)
        self.assertIn("Alignment · partial", page)
        self.assertIn("<mark>", page)
        self.assertIn("later method", page)
        expected = [p for row in [a, b] for pair in zip(c["english"], row["english"]) for p in pair]
        expected += ["Upstream.", "一条船", "双桨", "一帆", "河水", "入海", "Check the boundary."]
        self.assertEqual(Document(page).paragraphs, expected)

    def test_sort_chapters_and_match_by_id_with_partial_coverage(self):
        first, last, other = passage(), passage(3), passage(9, 10)
        first["after"] = last["english"]
        cases = [last, other, first]
        rows = [edit(c, line=c["id"]) for c in [other, first, last]]
        page = render(cases, [rows])
        self.assertEqual(page.count("Full chapter"), 1)
        self.assertEqual(page.count("Selected excerpts"), 1)
        self.assertLess(page.index("Chapter 7"), page.index("Chapter 10"))
        doc = Document(page)
        self.assertEqual([s for s in doc.paragraphs if s.startswith(("7-", "10-"))], ["7-1", "7-3", "10-9"])
        self.assertEqual([attr["id"] for tag, attr in doc.tags if tag == "article"], ["c7-p1", "c7-p3", "c10-p9"])
        gap = passage(6)
        self.assertNotIn("Full chapter", render([first, gap], [[edit(first), edit(gap)]]))

    def test_reject_invalid_provenance_and_structure(self):
        c, other = passage(), passage(7)
        row = edit(c)
        for change in [
            {"id": "unknown"}, {"input": "bad"}, {"english": ["one"]},
            {"english": ["first", "no verse break"]}, {"english": ["", "two\nlines"]},
            {"changed": False}, {"changed": 0}, {"status": "unchanged"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                render([c], [[{**row, **change}]])
        for invalid in [[], [[row]], [[row, row]], [[row, edit(other, "different")]]]:
            with self.assertRaises(ValueError):
                render([c, other], invalid)
        with self.assertRaises(ValueError):
            render([c], [[row], [row]])
        overlap = passage(2)
        with self.assertRaises(ValueError):
            render([c, overlap], [[row, edit(overlap)]])
        changed = {**c, "terms": []}
        with self.assertRaises(ValueError):
            render([changed], [[row]])

    def test_status_and_additional_metadata(self):
        c = passage()
        invalid = proposal(c, {"english": []}, "safe")
        self.assertIn("invalid · 0", render([c], [[invalid]]))
        for status in ("withheld", "review", "partial"):
            row = {**edit(c), "status": status, "audit": "hidden-field"}
            page = render([c], [[row]])
            self.assertIn(status + " · 2", page)
            self.assertNotIn("hidden-field", page)

    def test_missing_and_blank_alignment_notes_render_identically(self):
        c = passage()
        del c["alignment"]["note"]
        expected = render([c], [[edit(c)]])
        self.assertNotIn("Alignment note", expected)
        self.assertIn("Alignment · partial", expected)
        for note in ("", "   ", "\n\t\u3000"):
            with self.subTest(note=note):
                c["alignment"]["note"] = note
                self.assertEqual(render([c], [[edit(c)]]), expected)
        c["alignment"]["note"] = "  Keep <this> & that.\n"
        page = render([c], [[edit(c)]])
        self.assertIn("<summary>Alignment note</summary><p>  Keep &lt;this&gt; &amp; that.\n</p>", page)

    def test_optional_note_does_not_relax_text_validation(self):
        c = passage()
        for note in (False, 0, [], {}, None, "\r", "a\rb", " \0 "):
            with self.subTest(note=note), self.assertRaises(ValueError):
                c["alignment"]["note"] = note
                render([c], [[edit(c)]])
        c["alignment"]["note"] = " "
        c["terms"] = [["双桨", " "]]
        with self.assertRaises(ValueError):
            render([c], [[edit(c)]])

    def test_untrusted_names_notes_and_text_are_inert(self):
        attack = '"><img src=x onerror=alert(1)><script>bad()</script></style>'
        c = passage()
        c["english"][0] = attack
        c["terms"] = [[attack, attack]]
        c["alignment"]["note"] = attack
        c["chinese"][1] = attack
        page = render([c], [[edit(c, attack, attack)]])
        doc = Document(page)
        self.assertEqual(doc.paragraphs.count(attack), 4)
        self.assertIn("default-src 'none'", page)
        for tag, attrs in doc.tags:
            self.assertNotIn(tag, {"script", "img", "iframe", "form", "link"})
            self.assertTrue(attrs.get("href", "#").startswith("#"))
            self.assertNotIn("onerror", attrs)

    def test_private_cli_no_overwrite_or_console_text(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            c = passage()
            save(folder / "cases", [c])
            save(folder / "a", [edit(c)])
            save(folder / "b", [edit(c, "variant")])
            path = folder / "out" / "book.html"
            result = subprocess.run([
                sys.executable, "-B", str(Path(__file__).with_name("reader.py")),
                "--cases", folder / "cases", "--proposals", folder / "a",
                "--proposals", folder / "b", "--out", path,
            ], capture_output=True)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertIn("variant", path.read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                publish(path, "replacement")
            (folder / ".git").mkdir()
            with self.assertRaises(ValueError):
                publish(folder / "blocked.html", "no")


if __name__ == "__main__":
    unittest.main()
