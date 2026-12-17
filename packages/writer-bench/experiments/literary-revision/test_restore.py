from unittest import TestCase

from edit import render
from restore import apply, card
from test_edit import fixture


class RestoreTests(TestCase):
    def setUp(self):
        self.c = fixture(4)
        self.d = render(self.c, {"english": ["Evening fell.", "Two\nlines."]}, "economy")
        self.change = {"number": 1, "cue": "黄昏", "replacement": "Twilight fell."}

    def test_only_working_draft(self):
        view = card(self.c, self.d)
        self.assertEqual(view["english"][0], (1, "Evening fell."))
        self.assertNotIn("Dusk fell.", str(view))
        with self.assertRaises(ValueError):
            card(self.c, {**self.d, "input": "foreign"})

    def test_bounded_edits(self):
        result = apply(self.c, self.d, {"corrections": [self.change]})
        self.assertEqual(result["english"], ["Twilight fell.", "Two\nlines."])
        self.assertEqual(result["evidence"], [{"paragraph": 1, "cue": "黄昏"}])
        self.assertTrue(apply(self.c, self.d, {"corrections": []})["english"] == self.d["english"])

    def test_duplicate_unsupported_or_bad_layout(self):
        for changes in [[self.change] * 2, [{**self.change, "number": 7}], [{**self.change, "cue": "左"}],
                        [{**self.change, "replacement": "Extra\nline"}]]:
            result = apply(self.c, self.d, {"corrections": changes})
            self.assertEqual(result["status"], "invalid")
            self.assertEqual(result["english"], self.c["english"])
