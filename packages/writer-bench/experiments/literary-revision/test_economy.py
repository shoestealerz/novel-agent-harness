import json
import unittest

from economy import apply_changes, request
from test_edit import fixture


class EconomyTests(unittest.TestCase):
    def test_preserve_unmentioned(self):
        c = fixture(3)
        r = apply_changes(c, {"changes": [{"number": 1, "replacement": "Dusk."}]})
        self.assertEqual(r["english"], ["Dusk.", "Two\nlines."])
        self.assertEqual(r["changed"], 1)
        self.assertEqual(c["english"][0], "Dusk fell.")
        self.assertEqual(apply_changes(c, {"changes": []})["status"], "unchanged")

    def test_fail_closed(self):
        c = fixture(2)
        line = {"number": 1, "replacement": "Twilight."}
        for changes in [[line, line], [line, {"number": 4}], [{"number": 0}],
                        [{"number": 1, "replacement": " "}], [{"number": 2, "replacement": "lost verse"}]]:
            row = apply_changes(c, {"changes": changes})
            self.assertEqual(row["status"], "invalid")
            self.assertEqual(row["english"], c["english"])

    def test_local_addresses(self):
        c = {**fixture(2), "start": 94}
        data = json.loads(request([c])[0].splitlines()[-1])
        self.assertEqual(data[0]["english"][0], [1, "Dusk fell."])
        self.assertNotIn("start", data[0])
