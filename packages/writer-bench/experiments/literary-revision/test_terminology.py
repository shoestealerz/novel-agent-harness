"""Synthetic chapter fragments for the independent terminology diagnostic."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from edit import render
from protocol import load, save
from terminology import inspect_terms, summarize


def pair(old, new, start=1, chapter=1, **extra):
    case = dict(id=f"private-{chapter}-{start}", chapter=chapter, start=start, english=[old], **extra)
    return case, render(case, {"english": [new]}, "synthetic")


def inspect(*pairs):
    cases, rows = zip(*pairs)
    return inspect_terms(list(cases), list(reversed(rows)))


class TermTests(unittest.TestCase):
    def test_repeated_across_gaps_but_not_chapters(self):
        first = pair("She found Lake Vireo.", "She found it.")
        last = pair("Lake Vireo glittered.", "Lake Vireo glittered.", 30)
        other = pair("Lake Vireo glittered.", "Lake Vireo glittered.", chapter=2)
        self.assertEqual(summarize(inspect(first, other))["flags"], 0)
        records = inspect(first, last)
        self.assertEqual(summarize(records)["recurrent"], 1)
        flag, = records[0]["flags"]
        self.assertEqual(flag["occurrences"], 2)
        self.assertEqual(flag["cautions"], ["pronoun"])
        self.assertEqual(flag["candidates"], [])

    def test_context_counted_once_and_different_spelling(self):
        a = pair("Dawn.", "Dawn.", after=["They found Lake Vireo."])
        b = pair("They found Lake Vireo.", "They found it.", 2)
        self.assertEqual(summarize(inspect(a, b))["flags"], 0)
        c = pair("At Lake Vireo.", "By Lake Vireo.", 7)
        result = inspect(b, a, c)
        self.assertEqual(result[0]["flags"][0]["occurrences"], 2)
        self.assertEqual(result[0]["flags"][0]["paragraph"], 2)

    def test_original_to_final_even_without_second_pass_change(self):
        case, proposal = pair("Use the Sable Wing Technique.", "Use the Silver Wing Technique.")
        proposal["evidence"] = []
        flag, = inspect((case, proposal))[0]["flags"]
        self.assertEqual(flag["term"], "Sable Wing Technique")
        self.assertEqual(flag["candidates"], ["Silver Wing Technique"])
        self.assertEqual(flag["kind"], "possible_substitution")

    def test_mixed_case_glossary_and_literal_substitute(self):
        example = pair("He held the outer flame.", "He held the embers.", terms=[["外焰", "outer flame"]])
        flag, = inspect(example)[0]["flags"]
        self.assertTrue(flag["supplied_term"])
        self.assertEqual(flag["candidates"], ["embers"])

    def test_repeated_name_with_substitution_in_one_paragraph(self):
        row, = inspect(pair("Where was Mu Ling? Mu Ling waved.", "Where was Mu Ling? Bo Yi waved."))
        flag, = row["flags"]
        self.assertEqual(flag["term"], "Mu Ling")
        self.assertEqual(flag["occurrences"], 2)
        self.assertEqual(flag["candidates"], ["Bo Yi"])

    def test_cautions_and_typography(self):
        speech = pair("“Elder Qiu will know.”", "“He will know.”")
        result = summarize(inspect(speech))
        self.assertEqual((result["speech"], result["pronoun"]), (1, 1))
        for old, new in [
            ("The Lion’s Eye Sect arrived.", "Here came the lion's eye sect."),
            ("He knew the Path of the White Thorn.", "The Path of the White Thorn was familiar."),
            ("It was a Sky‑Fire Pill.", "It was a Sky Fire Pill."),
            ("“You Are Here!”", "“You made it!”"),
            ("She left Black Hill.", "She left."),
        ]:
            with self.subTest(old):
                self.assertEqual(inspect(pair(old, new))[0]["flags"], [])

    def test_inconsistent_input_and_unavailable_proposal(self):
        case, row = pair("Inside the Amber Hall.", "Inside.")
        for change in [{"id": "other"}, {"input": "other"}, {"english": []}]:
            with self.subTest(change), self.assertRaises(ValueError):
                inspect((case, row | change))
        with self.assertRaises(ValueError):
            inspect((case, row), pair("Night.", "Dusk.", 2, before=["Wind."]))
        invalid = render(case, {"english": []}, "synthetic")
        self.assertEqual(inspect((case, invalid))[0]["status"], "unavailable")

    def test_cli_only_prints_counts(self):
        case, proposal = pair("The Blue Seal broke.", "The Red Seal broke.")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            save(root / "cases.jsonl", [case])
            save(root / "proposals.jsonl", [proposal])
            result = subprocess.run([
                sys.executable, "-B", str(Path(__file__).with_name("terminology.py")),
                "--cases", root / "cases.jsonl", "--proposals", root / "proposals.jsonl", "--out", root / "check",
            ], capture_output=True, text=True, check=True)
            self.assertNotIn("Seal", result.stdout + result.stderr)
            self.assertNotIn("private", result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout), load(root / "check/summary.json")[0])
            private = root / "check/terminology.jsonl"
            self.assertEqual(load(private)[0]["flags"][0]["term"], "Blue Seal")
            self.assertEqual(private.stat().st_mode & 0o777, 0o600)
