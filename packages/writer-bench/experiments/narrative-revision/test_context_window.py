"""Synthetic evidence for bounded bilingual context. No manuscript or model access."""
from copy import deepcopy
import unittest

import bootstrap
from cases import align
from context_window import context


def focus(chapter, first, last, start, end):
    excerpt = {
        "id": "synthetic", "chapter": chapter["chapter"], "start": start,
        "english": chapter["english"][start - 1:end],
        "before": chapter["english"][max(0, start - 3):start - 1], "after": chapter["english"][end:end + 2],
    }
    proof = {
        "first": first, "last": last, "first_cue": chapter["chinese"][first - 1],
        "last_cue": chapter["chinese"][last - 1],
    }
    return align(excerpt, chapter["chinese"], proof, [])


def size(result):
    return (sum(len(p) for k in ("zh_before", "zh_after", "en_before", "en_after") for p in result[k])
            + sum(len(s) for pair in result["prior_terms"] for s in pair))


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.chapter = {
            "chapter": 3, "chinese": ["远", "晨\n雨", "近", "茶色", "暖", "响", "晚", "凉"],
            "english": ["  Far  ", "Morning\nrain.", "Tea.", "A bell.", "Night."],
        }
        self.case = focus(self.chapter, 4, 5, 3, 3)

    def test_asymmetric_original_windows_and_no_metadata(self):
        case = self.case | {"before": ["foreign"], "after": ["foreign"], "terms": [["foreign", "foreign"]]}
        saved = deepcopy((case, self.chapter))
        self.assertEqual(case["zh_start"], 2)
        result = context(case, self.chapter)
        self.assertEqual(result, {
            "zh_before": ["远", "晨\n雨", "近"], "zh_after": ["响", "晚", "凉"],
            "en_before": ["  Far  ", "Morning\nrain."], "en_after": ["A bell.", "Night."],
            "prior_terms": [],
        })
        result["zh_before"].clear()
        self.assertEqual((case, self.chapter), saved)

    def test_priority_and_skipping_over_gaps(self):
        row = dict(chapter=1, chinese=["先", "次", "前", "中", "后", "末"], english=["A", "B", "C", "D"])
        passage = focus(row, 4, 4, 2, 3)
        self.assertEqual(context(passage, row, budget=4), {
            "zh_before": ["次", "前"], "zh_after": ["后", "末"], "en_before": [], "en_after": [],
            "prior_terms": [],
        })
        self.assertEqual(context(passage, row, budget=6)["en_after"], ["D"])
        row["chinese"][2] = "一" * 100
        self.assertEqual(context(focus(row, 4, 4, 2, 3), row, budget=8), {
            "zh_before": [], "zh_after": ["后", "末"], "en_before": ["A"], "en_after": ["D"],
            "prior_terms": [],
        })

    def test_contiguous_whole_neighbors_for_all_small_ranges_and_budgets(self):
        row = dict(chapter=1, chinese=["早", "云☁", "晨\n雨", "暮"], english=["🕊", "Wait.", " No "])
        for first in range(1, 5):
            for last in range(first, 5):
                for start in range(1, 4):
                    for end in range(start, 4):
                        passage = focus(row, first, last, start, end)
                        for budget in range(21):
                            result = context(passage, row, budget=budget)
                            self.assertLessEqual(size(result), budget)
                            for key, original, a, b in (
                                ("zh", row["chinese"], first - 1, last), ("en", row["english"], start - 1, end)
                            ):
                                before, after = result[key + "_before"], result[key + "_after"]
                                self.assertEqual(before, original[a - len(before):a])
                                self.assertEqual(after, original[b:b + len(after)])

    def test_default_budget_counts_characters_and_indexes_repeated_lines(self):
        row = dict(chapter=1, english=["Echo.", "Echo.", "Echo."], chinese=["雨" * 3000, "雨", "晚"])
        passage = focus(row, 2, 2, 2, 2)
        self.assertEqual(size(context(passage, row)), 3000)
        result = context(passage, row, budget=3011)
        self.assertEqual((result["en_before"], result["en_after"]), (["Echo."], ["Echo."]))

    def test_bad_case_or_chapter_is_rejected_even_at_zero_budget(self):
        for patch in [
            dict(chapter=2), dict(chapter=3.0), dict(start=0), dict(start=True), dict(start=2),
            dict(english=["changed"]), dict(english=[]), dict(english="Tea."), dict(zh_start=2.0),
            dict(zh_start=1), dict(zh_focus=[4]), dict(zh_focus=[5, 4]), dict(zh_focus=[1, 2]),
            dict(zh_focus=[4, 8]), dict(zh_focus=[4, 5.0]), dict(zh_focus="45"),
            dict(chinese=["changed", *self.case["chinese"][1:]]),
            dict(chinese=[*self.case["chinese"][:2], "changed", *self.case["chinese"][3:]]),
        ]:
            with self.subTest(patch), self.assertRaises(ValueError):
                context(self.case | patch, self.chapter, budget=0)
        for chapter in [None, {}, self.chapter | {"chapter": True}, self.chapter | {"chinese": [""]},
                        self.chapter | {"english": [None, *self.chapter["english"][1:]]}]:
            with self.subTest(chapter), self.assertRaises(ValueError):
                context(self.case, chapter)

    def test_conflicting_literal_endpoints_do_not_leak_an_omitted_focus_line(self):
        for patch in [
            dict(zh_focus=[4, 4]), dict(alignment={"first": 4.0}), dict(alignment={"last_cue": "晚"}),
            dict(alignment={"first_cue": " "}), dict(alignment={"last_cue": None}),
        ]:
            with self.subTest(patch), self.assertRaises(ValueError):
                context(self.case | patch, self.chapter)
        self.assertEqual(context(self.case, self.chapter),
                         context(self.case | {"alignment": {"note": "private"}}, self.chapter))

    def test_budget_and_predecessor_validation(self):
        for amount in [-1, True, 1.0, None, "3000"]:
            with self.subTest(amount), self.assertRaises(ValueError):
                context(self.case, self.chapter, budget=amount)
        for patch in [dict(chapter=n) for n in (1, 3, 4, 2.0, True)] + [
            dict(chapter=2, english=None), dict(chapter=2, chinese=[" \n"]), dict(chapter=2, english=[]),
        ]:
            with self.subTest(patch), self.assertRaises(ValueError):
                context(self.case, self.chapter, self.chapter | patch, budget=0)


class PriorUsageTests(unittest.TestCase):
    def setUp(self):
        self.previous = {
            "chapter": 2, "chinese": ["紫杉谷下雪。", "风起。", "她去了紫杉谷。"],
            "english": ["Yew Vale lay under snow.", "The wind rose.", "She left for Yew Vale."],
        }
        self.chapter = dict(chapter=3, chinese=["朝向紫杉谷。"], english=["He knew Yew Vale’s paths."])

    def terms(self, previous=None, chapter=None, budget=3000):
        row = chapter or self.chapter
        result = context(focus(row, 1, 1, 1, 1), row, previous or self.previous, budget=budget)
        self.assertLessEqual(size(result), budget)
        return result["prior_terms"]

    def test_only_locally_supported_lexical_pair_fits_as_a_unit(self):
        expected = [["紫杉谷", "Yew Vale"]]
        self.assertEqual(self.terms(), expected)
        self.assertEqual(self.terms(budget=109), [])
        self.assertEqual(self.terms(budget=110), expected)
        row = self.chapter
        self.assertEqual(context(focus(row, 1, 1, 1, 1), row)["prior_terms"], [])
        row = {**row, "chinese": [*row["chinese"], "雪" * 101]}
        self.assertEqual(self.terms(chapter=row, budget=110), [])

    def test_rank_repeated_evidence_before_weaker_mentions(self):
        prior = {
            "chapter": 2, "chinese": ["紫杉谷下雪。", "灰湖升烟。", "我们去了紫杉谷。", "梦回灰湖。", "紫杉谷没有雪。"],
            "english": ["Yew Vale lay under snow.", "Ash Lake was misty.", "We returned to Yew Vale.",
                        "She dreamed of Ash Lake.", "Yew Vale thawed."],
        }
        row = dict(chapter=3, chinese=["灰湖离紫杉谷不远。"], english=["Ash Lake lies near Yew Vale."])
        self.assertEqual(self.terms(prior, row), [["紫杉谷", "Yew Vale"], ["灰湖", "Ash Lake"]])
        self.assertEqual(self.terms(prior, row, budget=110), [["紫杉谷", "Yew Vale"]])

    def test_no_hint_from_absent_partial_or_neighbor_only_mentions(self):
        for patch in [
            dict(chinese=["他来了。", "朝向紫杉谷。"]), dict(english=["Wind.", "Yew Vale."]),
            dict(english=["Yew Valley."]), dict(english=["Yew Vale Hall."]),
            dict(chinese=["朝向紫杉谷，紫杉谷。"]),
        ]:
            with self.subTest(patch):
                self.assertEqual(self.terms(chapter=self.chapter | patch), [])
        row = self.chapter | dict(chinese=["朝向紫杉", "谷。"])
        self.assertEqual(context(focus(row, 1, 2, 1, 1), row, self.previous)["prior_terms"], [])

    def test_no_guess_from_singletons_duplicates_or_unmatched_positions(self):
        for patch in [
            dict(chinese=["紫杉谷下雪。", "风起。", "她走了。"]),
            dict(english=["Yew Vale.", "Wind.", "Yew Vale."]),
            dict(chinese=["紫杉谷。", "晴。", "紫杉谷。"]),
            dict(english=["Yew Vale and Yew Vale.", "Wind.", "She left."]),
            dict(chinese=["紫杉谷下雪。", "她去了紫杉谷。", "风起。"]),
            dict(english=["Yew Vale lay under snow.", "Yew Vale froze.", "She left for Yew Vale."]),
            dict(english=["Yew fell.", "Wind.", "She left for Yew."]),
            dict(chinese=["紫杉谷主下雪。", "风起。", "她去见紫杉谷主。"]),
        ]:
            with self.subTest(patch):
                self.assertEqual(self.terms(self.previous | patch), [])

    def test_competitors_in_either_language_disqualify_even_when_not_local(self):
        for patch in [
            dict(english=["Yew Vale and Ash Lake.", "Wind.", "Ash Lake lies beyond Yew Vale."]),
            dict(chinese=["紫杉谷和灰湖。", "风起。", "灰湖以东是紫杉谷。"]),
        ]:
            with self.subTest(patch):
                self.assertEqual(self.terms(self.previous | patch), [])

    def test_boundaries_filter_correlated_fragments(self):
        for prior, local in [
            (["今日下雨。", "风起。", "今日无雪。"], "今日。"),
            (["她走到了紫杉谷。", "风起。", "他走到了紫杉谷。"], "我们走到了紫杉谷。"),
        ]:
            with self.subTest(prior):
                self.assertEqual(self.terms(self.previous | dict(chinese=prior),
                                            self.chapter | dict(chinese=[local])), [])

    def test_different_paragraph_counts_need_close_separated_mentions(self):
        prior = self.previous | {
            "chinese": ["紫杉谷下雪。", "风" * 80, "她去了紫杉谷。"],
            "english": ["Yew Vale lay under snow.", "Wind. " * 12, "Snow. " * 12, "She left for Yew Vale."],
        }
        self.assertEqual(self.terms(prior), [["紫杉谷", "Yew Vale"]])
        prior["chinese"] = ["风" * 80, "紫杉谷下雪。", "她去了紫杉谷。"]
        self.assertEqual(self.terms(prior), [])
