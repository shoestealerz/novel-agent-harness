from unittest import TestCase

from anchored import combine, contains, prepare, protected
from edit import render
from test_edit import fixture


class Bindings(TestCase):
    def test_terms(self):
        self.assertEqual(protected("At Jade Hall.", "The Jade Hall stood.", []), ["Jade Hall"])
        self.assertEqual(protected("School of the West", "School of the West", []), ["School of the West"])
        self.assertEqual(protected("Three", "Three", []), [])
        self.assertEqual(protected("A pale fox", "the pale fox", [["白狐", "pale fox"]]), ["pale fox"])
        self.assertFalse(contains("Misty Gates", "Misty Gate"))

    def test_keep_only_shared_expressions(self):
        self.assertEqual(protected("Pale Moon Gate", "Old Moon Gate", []), [])
        self.assertEqual(protected("A River", "A River", []), [])

    def test_withheld_and_corrected(self):
        case = {**fixture(3), "start": 17, "english": ["By Jade Hall.", "At dawn."]}
        draft = render(case, {"english": ["Outside Jade Hall.", "Dawn."]}, "economy")
        view = prepare(case, draft)
        row = combine(case, draft, view, {"corrections": [
            {"number": 1, "cue": "黄昏", "replacement": "Outside Emerald Hall."},
            {"number": 2, "cue": "黄昏", "replacement": "Dusk."},
        ]})
        self.assertEqual(row["english"], ["Outside Jade Hall.", "Dusk."])
        self.assertEqual(row["withheld"][0]["missing"], ["Jade Hall"])
        self.assertEqual(row["evidence"][0]["paragraph"], 18)
        bad = {"number": 2, "cue": "unrelated", "replacement": "Day."}
        result = combine(case, draft, view, {"corrections": [
            {"number": 1, "cue": "黄昏", "replacement": "At Jade Hall."}, bad,
        ]})
        self.assertEqual(result["english"], ["At Jade Hall.", "Dawn."])
        self.assertEqual(result["withheld"][0]["reason"], "unsupported_cue")
        self.assertNotIn("Day.", result["english"])
        for invalid in [[bad, bad], [{**bad, "number": 0}], [{**bad, "replacement": " "}],
                        [{**bad, "replacement": "A\nB"}]]:
            self.assertEqual(combine(case, draft, view, {"corrections": invalid})["status"], "invalid")
