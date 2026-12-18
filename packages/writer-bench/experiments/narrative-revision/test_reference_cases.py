"""Check the public bilingual fixtures, answer coordinates and isolation of the readings."""
from copy import deepcopy
import json
import unittest

import reference_cases


# Independent spot checks on the intended links, including asymmetric paragraph breaks.
# Chinese and clean English at the first and second mentions, then the changed claim.
LINKS = [
    ("铜漏", "water clock", "炉边那只漏", "drops of water", "hourglass"),
    ("亲姐姐", "elder sister", "阮掌院", "mother’s sister", "father’s sister"),
    ("穿花", "Threading the Blossoms", "躲剑的步法", "sidestepping a blade", "sword cut"),
    ("左前爪", "left forepaw", "石狐的断处", "left forepaw", "right forepaw"),
    ("不许敲", "someone barked", "小道童麦穗", "Maisui", "Martial Uncle Wei barked"),
    ("半个时辰", "before South Peak", "雨夜里", "in the rain", "just before the rain"),
    ("陆家老三", "third of the Lu siblings", "唯一的女儿", "only daughter", "third son"),
    ("准许还乡", "free to go home", "归", "release", "certifying her death"),
    ("丹楼盘给", "handed over", "期满还楼", "lease", "sold the family’s elixir tower outright"),
    ("白瓷雀哨", "white porcelain", "陶伯临别时", "porcelain bird whistle", "silver bird whistle"),
    ("九岁", "was nine", "正式做了", "officially become lord", "took office as lord"),
    ("学着鲁铎的嗓音", "imitation of Lu Duo", "码头边那声", "memory of shouting", "Lu Duo shouting"),
]


class ReferenceCasesTests(unittest.TestCase):
    def setUp(self):
        self.rows = reference_cases.samples()
        self.scenes = json.loads(reference_cases.FILE.read_text(encoding="utf-8"))

    def test_contract_and_language_specific_positions(self):
        self.assertEqual(len(self.rows), 36)
        self.assertEqual(self.rows, json.loads(json.dumps(self.rows)))
        self.assertEqual([(r["scene"], r["variant"]) for r in self.rows],
                         [(i, v) for i in range(1, 13) for v in ("clean", "variant", "error")])
        cross = 0
        for row in self.rows:
            self.assertEqual(set(row), {"scene", "edition", "variant", "first", "second", "target"})
            edition = row["edition"]
            self.assertEqual(set(edition), {"english", "chinese", "control", "previous"})
            self.assertEqual(len(edition["control"]), len(edition["english"]))
            for key in ("english", "chinese"):
                self.assertGreaterEqual(len(edition[key]), 8)
            for point in (row["first"], row["second"]):
                self.assertEqual(set(point), {"previous", "en", "zh"})
                self.assertIs(type(point["previous"]), bool)
            self.assertIs(row["second"]["previous"], False)
            if row["first"]["previous"]:
                self.assertEqual(set(edition["previous"]), {"english", "chinese"})
                cross += 1
            else:
                self.assertIsNone(edition["previous"])
                for key in ("en", "zh"):
                    self.assertGreaterEqual(row["second"][key] - row["first"][key], 4)
        self.assertEqual(cross, 18)
        self.assertTrue(any(r["first"]["en"] != r["first"]["zh"] for r in self.rows))
        self.assertTrue(any(r["second"]["en"] != r["second"]["zh"] for r in self.rows))

    def test_exactly_one_paragraph_changes_and_control_stays_clean(self):
        first_targets = 0
        for i in range(0, 36, 3):
            clean, variant, error = self.rows[i:i + 3]
            number = error["target"]
            self.assertIsNone(clean["target"])
            self.assertIsNone(variant["target"])
            self.assertIs(type(number), int)
            if error["first"]["previous"]:
                self.assertEqual(number, error["second"]["en"])
            else:
                self.assertEqual(number, error["first"]["en"])
                first_targets += 1
            control = clean["edition"]["english"]
            for row in (clean, variant, error):
                edition = row["edition"]
                self.assertEqual(edition["control"], control)
                self.assertEqual(edition["previous"], clean["edition"]["previous"])
                self.assertEqual(edition["chinese"], clean["edition"]["chinese"])
                self.assertEqual((row["first"], row["second"]), (clean["first"], clean["second"]))
                changes = [n for n, (a, b) in enumerate(zip(control, edition["english"], strict=True), 1) if a != b]
                self.assertEqual(changes, [] if row is clean else [number])
            self.assertEqual(len({row["edition"]["english"][number - 1] for row in (clean, variant, error)}), 3)
        self.assertEqual(first_targets, 6)

    def test_literal_cues_at_both_ends(self):
        for i, (zh1, en1, zh2, en2, fault) in enumerate(LINKS):
            clean, variant, error = self.rows[i * 3:i * 3 + 3]
            with self.subTest(scene=i + 1):
                for name, zh, en in (("first", zh1, en1), ("second", zh2, en2)):
                    point = clean[name]
                    chapter = clean["edition"]["previous"] if point["previous"] else clean["edition"]
                    self.assertIn(zh, chapter["chinese"][point["zh"] - 1])
                    self.assertIn(en, chapter["english"][point["en"] - 1])
                n = error["target"] - 1
                self.assertIn(fault, error["edition"]["english"][n])
                for row in (clean, variant):
                    self.assertNotIn(fault, row["edition"]["english"][n])

    def test_independent_copies(self):
        clean, variant, error = self.rows[3:6]
        before = deepcopy(self.rows)
        clean["edition"]["control"].clear()
        self.assertTrue(clean["edition"]["english"])
        clean["edition"]["previous"]["chinese"].clear()
        clean["edition"]["chinese"].clear()
        clean["first"].clear()
        self.assertEqual([variant, error], before[4:6])
        self.assertEqual(reference_cases.samples(), before)

    def test_reject_leaks_bad_positions_and_identical_text(self):
        for patch in (
            dict(scene=True), dict(scene=2), dict(answer="error"), dict(target=True), dict(target=8),
            dict(first=dict(previous=0, en=1, zh=1)), dict(first=dict(previous=True, en=1, zh=1)),
            dict(second=dict(previous=False, en=4, zh=8)), dict(second=dict(previous=False, en=8, zh=99)),
            dict(second=dict(previous=True, en=8, zh=8)), dict(variant=self.scenes[0]["error"]),
            dict(error=self.scenes[0]["clean"][0]), dict(variant=" "), dict(error=["another reading"]),
            dict(clean=["line"] * 7), dict(chinese=["字"] * 7), dict(chinese=["字" * 5001] * 8),
            dict(error="word" * 20_000), dict(variant="two\nparagraphs"),
        ):
            with self.subTest(keys=list(patch)), self.assertRaises(ValueError):
                reference_cases._expand([dict(self.scenes[0], **patch), *self.scenes[1:]])
        for patch in (dict(previous=None), dict(target=1), dict(previous=dict(english=[], chinese=["字"])),
                      dict(previous=dict(**self.scenes[1]["previous"], scene=2))):
            with self.subTest(keys=list(patch)), self.assertRaises(ValueError):
                reference_cases._expand([self.scenes[0], dict(self.scenes[1], **patch), *self.scenes[2:]])
        with self.assertRaises(ValueError):
            reference_cases._expand(self.scenes[1:])
        with self.assertRaises(ValueError):
            reference_cases._expand([self.scenes[0], dict(self.scenes[0], scene=2), *self.scenes[2:]])
        with self.assertRaises(ValueError):
            reference_cases._object([("scene", 1), ("scene", 2)])
