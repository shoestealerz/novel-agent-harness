"""Synthetic bilingual paragraph choices. All model responses are supplied locally."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from accounting import attempts
from edit import publish, render
from inference import _check
from protocol import load, save
from selective import prepare, process, select


def fixture(index=1, method="line"):
    case = {
        "id": f"private-{index}", "chapter": index, "start": 12,
        "english": ["In West Hall, the lamp flickered.", "“Wait.”", "One\nbell.", "Snow."],
        "before": ["He turned."], "after": ["It grew dark."],
        "zh_start": 30, "zh_focus": [31, 33],
        "chinese": ["回头。", "西堂灯颤。", "“且慢。”", "钟声，雪落。", "天黑。"],
        "terms": [["灯", "lamp"]], "alignment": {"note": "private-note"},
    }
    working = render(case, {"english": ["In West Hall, the lamp shook.", *case["english"][1:]]}, "direct")
    candidate = render(case, {"english": [
        "The lamp trembled in West Hall.", "“Hold on.”", "A single\nbell.", "Snow."
    ]}, method)
    working["audit"] = "private-audit"
    candidate.update(withheld=[{"suggestion": "private-suggestion"}], evidence=[{"cue": "private-cue"}],
                     reason="private-reason", score="private-label")
    return case, working, candidate


def decision(n, choice="take", cue="灯颤"):
    return dict(number=n, choice=choice, cue=cue)


class SelectiveTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.args = argparse.Namespace(direct=root / "working", candidate=root / "candidate", out=root / "selected",
                                       batch=2, workers=1, model="synthetic", effort="high")
        self.calls = []
        self.omit = False

    def runner(self, prompt, schema, out, **kwargs):
        cards = json.loads(prompt.splitlines()[-1])
        self.calls.append((prompt, cards))
        edits = [dict(id=card["id"], decisions=[
            decision(3, "uncertain", ""), decision(2, "keep", ""), decision(1),
        ]) for card in reversed(cards)]
        answer = {"edits": edits[1:] if self.omit else edits}
        _check(schema, answer)
        return dict(answer=answer, cached=False, seconds=2,
                    usage=dict(input_tokens=10, cached_input_tokens=4, output_tokens=6, reasoning_output_tokens=2))

    def run_stage(self, triples):
        cases, drafts, candidates = [list(rows) for rows in zip(*triples)]
        save(self.args.direct, reversed(drafts))
        save(self.args.candidate, candidates[1:] + candidates[:1])
        stream = io.StringIO()
        with redirect_stdout(stream):
            results = process(cases, self.args, self.runner)
            publish(self.args, results)
        self.assertNotIn("private-", stream.getvalue())
        self.assertNotIn("West Hall", stream.getvalue())
        return results

    def test_anonymous_batched_choices_and_resume_inventory(self):
        triples = [fixture(i) for i in range(1, 7)]
        triples[2] = (*triples[2][:2], dict(triples[2][1], method="line"))
        rows = self.run_stage(triples)
        self.assertEqual([r["id"] for r in rows], [c["id"] for c, _, _ in triples])
        self.assertEqual([len(cards) for _, cards in self.calls], [2, 2, 1])
        self.assertNotIn("private-", str(self.calls))
        sent = [card["id"] for _, cards in self.calls for card in cards]
        self.assertNotIn(prepare(*triples[2], "line")["id"], sent)
        self.assertEqual(rows[2]["decisions"], [])
        self.assertEqual(rows[2]["english"], triples[2][1]["english"])
        self.assertEqual(load(self.args.out / "usage.json")[0]["calls"], 3)
        self.assertEqual(load(self.args.out / "proposals.jsonl"), rows)
        card = self.calls[0][1][0]
        self.assertEqual([n for n, _ in card["alternatives"]], [1, 2, 3])
        self.assertEqual(card["zh_before"], ["回头。"])
        self.assertEqual(card["zh_after"], ["天黑。"])
        self.assertEqual(card["names_and_terms"], [["灯", "lamp"]])
        self.assertEqual(card["earlier_english"], triples[0][0]["english"])
        for i, (c, w, a) in enumerate(triples):
            self.assertEqual(rows[i]["english"], [a["english"][0], *w["english"][1:]])
            self.assertEqual(rows[i]["method"], "selective")
        self.assertEqual(rows[0]["decisions"], [
            dict(paragraph=12, choice="take", selected="alternative"),
            dict(paragraph=13, choice="keep", selected="working"),
            dict(paragraph=14, choice="uncertain", selected="working"),
        ])
        self.assertEqual(rows[0]["withheld"][0]["reason"], "uncertain")
        self.assertEqual(rows[0]["withheld"][0]["paragraph"], 14)

    def test_all_identical_never_calls_and_accounts_for_zero(self):
        case, working, _ = fixture()
        row, = self.run_stage([(case, working, {**working, "method": "finish"})])
        self.assertFalse(self.calls)
        self.assertEqual(row["english"], working["english"])
        self.assertEqual(row["changed"], 1)  # Compared with the original.
        self.assertEqual(row["decisions"], [])
        self.assertEqual(load(self.args.out / "plan.json")[0]["requests"], [])
        costs, problems = attempts(self.args.out, False)
        self.assertFalse(problems)
        self.assertEqual(costs["calls"], 0)

    def test_verbatim_choices_locks_quotes_and_literal_evidence(self):
        for method in ("line", "splice", "finish"):
            with self.subTest(method=method):
                case, w, a = fixture(method=method)
                a["english"][0] = "The candle shook in South Hall."
                a["english"][1] = "Hold on."
                before = deepcopy((case, w, a))
                card = prepare(case, w, a, method)
                row = select(case, w, card, [decision(1), decision(2, cue="且慢"), decision(3, cue="钟声，雪落")])
                self.assertEqual(row["english"], [*w["english"][:2], a["english"][2], w["english"][3]])
                self.assertEqual(row["evidence"], [dict(paragraph=14, cue="钟声，雪落")])
                self.assertEqual(row["withheld"][0]["missing"], ["West Hall", "lamp"])
                self.assertTrue(row["withheld"][1]["quotation_change"])
                self.assertEqual(row["decisions"][1]["selected"], "working")
                self.assertEqual((case, w, a), before)

    def test_ungrounded_choice_cannot_replace_working_text(self):
        case, w, a = fixture()
        card = prepare(case, w, a, "line")
        for cue in ("天黑", " ", "钟声雪落", "颤。“且"):
            row = select(case, w, card, [decision(1), decision(2, cue="且慢"), decision(3, cue=cue)])
            self.assertTrue(row["withheld"][0]["unsupported"])
            self.assertEqual(row["english"][:2], a["english"][:2])
            self.assertEqual(row["english"][2], w["english"][2])

    def test_exact_decision_coverage(self):
        case, w, a = fixture()
        card = prepare(case, w, a, "line")
        for changes in [[], [decision(1)], [decision(1), decision(2), decision(2)],
                        [decision(1), decision(2), decision(4)], [decision(True), decision(2), decision(3)],
                        [decision(1, "rewrite"), decision(2), decision(3)]]:
            with self.assertRaises(ValueError):
                select(case, w, card, changes)
        self.omit = True
        with self.assertRaises(ValueError):
            self.run_stage([fixture()])

    def test_upstream_validation_precedes_all_requests(self):
        for i, update in enumerate([dict(method="wrong"), dict(method="splice"), dict(id="foreign"),
                                    dict(english=["x"]), dict(input="stale"), dict(status="invalid"),
                                    dict(changed=True), dict(changed=0), dict(status="unchanged"),
                                    dict(english=["One", "Two", "Verse without break", "End"])]):
            with self.subTest(update=update):
                case, w, a = fixture(2)
                self.args.candidate = self.args.out.parent / f"bad-{i}"
                with self.assertRaises(ValueError):
                    self.run_stage([fixture(1), (case, w, {**a, **update})])
        self.args.direct = self.args.out.parent / "bad-working"
        self.args.candidate = self.args.out.parent / "other"
        with self.assertRaises(ValueError):
            self.run_stage([(case, dict(w, method="line"), a)])
        self.assertFalse(self.calls)


if __name__ == "__main__":
    unittest.main()
