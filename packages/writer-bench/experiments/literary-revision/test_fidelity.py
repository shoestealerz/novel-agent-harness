import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from edit import render
from fidelity import process
from inference import _check
from protocol import load


def fixture(i):
    case = {
        "id": f"private-{i}", "chapter": i, "english": ["Might Lin return?", "He was a duke."],
        "before": [], "after": [], "chinese": ["大雨。", "林或归。", "他是侯爵。", "又一年。"],
        "zh_focus": [2, 3], "zh_start": 1, "terms": [], "alignment": {"secret": "private-alignment"},
    }
    proposal = render(case, {"english": ["Lin will return.", "He was a marquis."]}, "private-editor")
    return case, proposal


NEW = dict(kind="introduced", severity="material", category="modality",
           zh="或归", en="will", note="Return is only possible.")
FIX = dict(kind="repaired", severity="critical", category="rank",
           zh="侯爵", en="duke", note="The earlier rank was too high.")


def verify(card):
    wrong = "will" if card["cue"] == "或归" else "duke"
    side = next(k for k in ("A", "B") if wrong in " ".join(card[k]))
    return dict(faulty=side, severity="material", zh=card["cue"], en=wrong, note="Unsupported wording.")


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.args = argparse.Namespace(out=Path(temp.name) / "trial", batch=5, workers=1, model="test", effort="high")
        self.calls = []
        self.issues = [NEW, FIX]
        self.status = "complete"
        self.check = verify
        self.omit = None

    def runner(self, prompt, schema, out, **kwargs):
        stage = out.parent.parent.name
        cards = json.loads(prompt.splitlines()[-1])
        self.calls.append((stage, cards))
        reviews = []
        for card in reversed(cards):
            if stage == "screen":
                review = dict(status=self.status, note="private-screen-note", issues=self.issues)
            else:
                review = self.check(card)
            reviews.append(dict(review, id=card["id"]))
        answer = {"reviews": [] if self.omit == stage else reviews}
        _check(schema, answer)
        return dict(answer=answer, cached=False, seconds=1,
                    usage=dict(input_tokens=2, output_tokens=3, cached_input_tokens=0, reasoning_output_tokens=1))

    def audit(self, *pairs):
        cases, proposals = zip(*(pairs or [fixture(1)]))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = process(list(cases), list(reversed(proposals)), self.args, self.runner)
        self.assertNotIn("private", output.getvalue())
        return result

    def test_blind_verification_and_coverage(self):
        rows, summary = self.audit(*(fixture(i) for i in range(1, 8)))
        self.assertEqual([r["id"] for r in rows], [f"private-{i}" for i in range(1, 8)])
        self.assertEqual(summary["confirmed_material_introduced"], 7)
        self.assertEqual(summary["confirmed_material_repaired"], 7)
        self.assertEqual(summary["complete"], 7)
        self.assertEqual(summary["checks"], 14)
        self.assertNotIn("private", json.dumps(self.calls))
        self.assertNotIn("private", json.dumps(summary))
        self.assertEqual(load(self.args.out / "screen/usage.json")[0]["calls"], 2)
        self.assertEqual(load(self.args.out / "verify/usage.json")[0]["calls"], 4)
        self.assertEqual([len(cards) for _, cards in self.calls], [5, 2, 5, 2, 5, 2])
        expected = {"id", "cue", "category", "A", "B", "zh_before", "zh_focus", "zh_after",
                    "names_and_terms", "before", "after"}
        self.assertTrue(all(set(card) == expected for stage, cards in self.calls if stage == "verify"
                            for card in cards))
        self.assertEqual({issue["revision_side"] for row in rows for issue in row["issues"]}, {"A", "B"})
        self.assertEqual(rows[0]["screen"]["note"], "private-screen-note")
        self.assertEqual(rows[0]["issues"][0]["verification"]["note"], "Unsupported wording.")

    def test_checks_of_one_passage_are_separate(self):
        rows, _ = self.audit()
        self.assertEqual([stage for stage, cards in self.calls], ["screen", "verify", "verify"])
        self.assertEqual(rows[0]["issues"][1]["verdict"], "confirmed")

    def test_screen_only_and_uncertainty(self):
        self.issues = [dict(NEW, severity="minor"), dict(FIX, kind="pre_existing", en="marquis")]
        self.status = "uncertain"
        rows, summary = self.audit()
        self.assertEqual(summary["unresolved"], 1)
        self.assertEqual(summary["checks"], 0)
        self.assertEqual(summary["pre_existing"]["critical"], 1)
        self.assertEqual(rows[0]["issues"][0]["verdict"], "screen_only")
        self.assertFalse((self.args.out / "verify").exists())

    def test_unverifiable_cues_and_checks(self):
        self.issues = [dict(NEW, zh="大雨"), dict(NEW, en="fabricated"), dict(NEW, note=" "), FIX]
        self.check = lambda c: dict(verify(c), zh="或归")
        _, summary = self.audit()
        self.assertEqual(summary["verdicts"], {"unsupported": 4})
        self.assertEqual(summary["checks"], 1)
        self.assertEqual(summary["unresolved"], 1)
        self.assertEqual(summary["confirmed_material_repaired"], 0)

    def test_conflicting_verdicts_are_not_confirmations(self):
        self.issues = [NEW, FIX]
        self.check = lambda c: (dict(verify(c), severity="minor") if c["cue"] == "或归"
                                else dict(verify(c), faulty="neither", severity="none", en=""))
        _, summary = self.audit()
        self.assertEqual(summary["verdicts"], {"downgraded": 1, "dismissed": 1})
        self.assertEqual(summary["confirmed_material_introduced"], 0)
        self.assertEqual(summary["confirmed_material_repaired"], 0)
        self.assertEqual(summary["unresolved"], 1)

    def test_opposite_or_unresolved(self):
        self.check = lambda c: (dict(verify(c), faulty="both", en=c["A"][0]) if c["cue"] == "或归"
                                else dict(verify(c), faulty="uncertain", severity="none", en=""))
        _, summary = self.audit()
        self.assertEqual(summary["verdicts"], {"disputed": 1, "uncertain": 1})

    def test_explicit_fallback_and_unchanged(self):
        a, b, c = [fixture(i)[0] for i in range(3)]
        invalid = render(a, {"english": []}, "test")
        withheld = dict(render(b, b, "test"), status="withheld")
        rows, summary = self.audit((a, invalid), (b, withheld), (c, render(c, c, "test")))
        self.assertEqual([row["status"] for row in rows], ["invalid", "withheld", "unresolved"])
        self.assertEqual(summary["verdicts"], {"inconsistent": 1, "unsupported": 1})
        self.assertEqual(summary["checks"], 0)
        self.assertEqual(len(self.calls[0][1]), 1)

    def test_case_mismatch_before_calls(self):
        case, proposal = fixture(2)
        for change in ({"id": "other"}, {"input": "stale"}, {"english": []}, {"english": "ab"},
                       {"english": [None, None]}, {"status": "invalid"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.audit((case, proposal | change))
        self.assertFalse(self.calls)

    def test_missing_answer_fails_closed(self):
        for stage in ("screen", "verify"):
            self.args.out = self.args.out / stage
            self.omit = stage
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                self.audit()
            self.assertTrue((self.args.out / stage / "usage.json").exists())
