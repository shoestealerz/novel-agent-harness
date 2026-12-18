"""Compare synthetic blinded readers and reconstruct both directions."""
import json
from unittest.mock import patch

import comparison
import edit
import evaluate
from protocol import compact, save
from test_evidence import Study


class Comparisons(Study):
    def setUp(self):
        super().setUp()
        self.cases = [dict(id=f"private-{i}", chapter=i // 2 + 1, english=[f"old {i}"], chinese=[f"字{i}"],
                           zh_start=1, zh_focus=[1, 1], alignment={"confidence": "partial" if i == 1 else "clear"})
                      for i in range(6)]
        self.a = [edit.render(case, case, "control") for case in self.cases]
        self.b = [edit.render(c, {"english": [f"new longer {i}" if i == 1 else f"new {i}" if i else "old 0"]},
                              "candidate") for i, c in enumerate(self.cases)]
        self.files = [self.root / k for k in ("cases", "left", "right")]
        for path, rows in zip(self.files, (self.cases, self.a[::-1], self.b)):
            save(path, rows)

    def review(self, name, model, reverse=False):
        base = self.root / name
        self.args.model = model
        a, b = (self.b, self.a) if reverse else (self.a, self.b)
        for rubric in ("prose", "fidelity"):
            self.args.out = base / "-".join((rubric, a[0]["method"], b[0]["method"]))
            self.args.rubric = rubric
            evaluate.review(self.args, self.cases, a, b)
        return base

    def test_both_and_reverse(self):
        first = self.review("primary", "model-one")
        second = self.review("secondary", "model-two")
        opposite = self.review("opposite", "model-one", reverse=True)
        with patch("inference._exec", side_effect=AssertionError("unexpected call")):
            r = comparison.compare(*self.files, first, second)
            reverse = comparison.compare(self.files[0], self.files[2], self.files[1], opposite)
        self.assertNotIn("private", compact(r))
        self.assertNotIn("model-", compact(r))
        self.assertEqual(r["agreement"]["prose"]["both_win"], 2)
        self.assertEqual(r["primary"]["cross_rubric"]["opposed"], 1)
        self.assertEqual(r["primary"]["prose"]["alignment"]["partial"]["right"], 1)
        self.assertEqual(r["primary"]["prose"]["length"]["longer"]["right"], 1)
        self.assertEqual(r["primary"]["prose"]["chapter_net_sign"], dict(positive=2, negative=0, zero=1))
        self.assertEqual(r["changes"]["changed_passages"], 5)
        self.assertEqual((r["changes"]["removed_words"], r["changes"]["inserted_words"]), (5, 6))
        self.assertEqual(r["changes"]["left_words"], reverse["changes"]["right_words"])
        self.assertEqual(reverse["primary"]["prose"]["length"]["shorter"]["left"], 1)
        self.assertEqual(r["primary"]["prose"]["net"], -reverse["primary"]["prose"]["net"])

    def test_repeated_model_or_mismatched_role(self):
        first = self.review("primary", "model-one")
        second = self.review("secondary", "model-one")
        for other in (first, second):
            with self.assertRaises(ValueError):
                comparison.compare(*self.files, first, other)
        with self.assertRaises(ValueError):
            comparison.compare(self.files[0], self.files[2], self.files[1], first)

    def test_reject_altered_ballot(self):
        first = self.review("primary", "model-one")
        path = first / "prose-control-candidate" / "summary.json"
        summary = json.loads(path.read_bytes())
        summary["net"] = 1
        path.write_text(compact(summary))
        with self.assertRaises(ValueError):
            comparison.compare(*self.files, first)

    def test_explicit_opposition(self):
        result = comparison._matrix(dict(a="left", b="abstain"), dict(a="right", b="disagreement"))
        self.assertEqual(result["opposed"], 1)
        self.assertEqual(result["table"]["abstain"]["disagreement"], 1)
        with self.assertRaises(ValueError):
            comparison._matrix(dict(a="right"), dict(a="identical"))
