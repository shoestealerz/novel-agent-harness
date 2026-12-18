import unittest

from repair_cases import samples


class RepairCasesTest(unittest.TestCase):
    def assert_chapter(self, chapter, minimum):
        for language, paragraphs in chapter.items():
            if language == "previous":
                continue
            self.assertIsInstance(paragraphs, list)
            self.assertGreaterEqual(len(paragraphs), minimum)
            self.assertTrue(all(isinstance(p, str) and p.strip() for p in paragraphs))
            limit = 40_000 if language == "chinese" else 80_000
            self.assertLessEqual(sum(map(len, paragraphs)), limit)

    def test_editions_and_coordinates(self):
        readings = samples()
        self.assertEqual(
            [(r["scene"], r["variant"]) for r in readings],
            [(i, v) for i in range(1, 9) for v in ("error", "variant")],
        )
        for reading in readings:
            with self.subTest(scene=reading["scene"], variant=reading["variant"]):
                self.assertEqual(set(reading), {
                    "scene", "variant", "edition", "first", "second", "target",
                })
                edition = reading["edition"]
                self.assertEqual(set(edition), {"english", "chinese", "control", "previous"})
                self.assertEqual(len(edition["control"]), len(edition["english"]))
                self.assertIs(type(reading["target"]), int)
                previous = edition["previous"]
                if previous is not None:
                    self.assertEqual(set(previous), {"english", "chinese"})
                    self.assert_chapter(previous, 1)
                self.assert_chapter(edition, 6)
                for link in (reading["first"], reading["second"]):
                    self.assertEqual(set(link), {"previous", "en", "zh"})
                    self.assertIs(type(link["previous"]), bool)
                    chapter = previous if link["previous"] else edition
                    for key, language in (("en", "english"), ("zh", "chinese")):
                        self.assertIs(type(link[key]), int)
                        self.assertIn(link[key], range(1, len(chapter[language]) + 1))

    def test_answer_key(self):
        # Each row gives first (chapter, en, zh), second (en, zh), target.
        expected = [
            (True, 2, 2, 5, 5, 5),
            (False, 2, 2, 6, 6, 2),
            (True, 3, 3, 4, 4, 4),
            (False, 2, 2, 6, 6, 6),
            (False, 1, 2, 5, 6, 1),
            (True, 2, 2, 3, 3, 3),
            (False, 1, 1, 7, 6, 7),
            (True, 3, 3, 6, 6, 6),
        ]
        for reading in samples():
            first, second = reading["first"], reading["second"]
            self.assertFalse(second["previous"])
            self.assertEqual(first["previous"], reading["edition"]["previous"] is not None)
            self.assertEqual(
                (first["previous"], first["en"], first["zh"],
                 second["en"], second["zh"], reading["target"]),
                expected[reading["scene"] - 1],
            )

    def test_only_target_changes_and_control_groups_are_separate(self):
        readings = samples()
        for error, variant in zip(readings[::2], readings[1::2], strict=True):
            with self.subTest(scene=error["scene"]):
                for key in ("scene", "first", "second", "target"):
                    self.assertEqual(error[key], variant[key])
                a, b = error["edition"], variant["edition"]
                self.assertEqual(a["chinese"], b["chinese"])
                self.assertEqual(a["previous"], b["previous"])
                target = error["target"] - 1
                self.assertNotEqual(a["english"][target], b["english"][target])
                for i, pair in enumerate(zip(a["english"], b["english"], strict=True)):
                    if i != target:
                        self.assertEqual(*pair)
                        self.assertEqual(a["control"][i], pair[0])
                        self.assertEqual(b["control"][i], pair[1])
                if error["scene"] <= 4:
                    self.assertEqual(a["control"], b["control"])
                    self.assertNotIn(
                        a["control"][target], (a["english"][target], b["english"][target])
                    )
                else:
                    self.assertEqual(a["control"], a["english"])
                    self.assertEqual(b["control"], b["english"])

    def test_mutating_one_reading_does_not_change_its_partner_or_control(self):
        readings = samples()
        item = readings[0]
        item["first"]["en"] = 99
        item["edition"]["previous"]["english"].clear()
        item["edition"]["chinese"].clear()
        item["edition"]["english"].clear()
        fresh = samples()
        self.assertEqual(readings[1:], fresh[1:])
        self.assertEqual(item["edition"]["control"], fresh[0]["edition"]["control"])
