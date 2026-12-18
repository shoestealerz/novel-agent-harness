"""Run the annotation reconciliation on invented panels and private local fixtures."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import concordance
import fidelity
import mqm
from protocol import load, save


def result(answer):
    return dict(answer=answer, seconds=1, usage=dict(input_tokens=10, output_tokens=2,
                                                    cached_input_tokens=0, reasoning_output_tokens=1))


class ConcordanceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.args = SimpleNamespace(panel=self.root / "positive", out=self.root / "run", batch=4,
                                    workers=1, retry_failed=0, model="synthetic", effort="high")
        self.seen = []
        self.failure = None
        self.empty = False

    def prepare(self):
        folder = self.args.panel
        source, target, votes, panel = {}, {}, {}, []
        for n in range(1, 30):
            source[n] = f"第{n}处，水位或升两米。"
            target[n, "first"] = f"At site {n}, the water may rise two metres."
            target[n, "second"] = f"At site {n}, the water will rise ten metres."
            marked = target[n, "second"].replace("will", "<v>will</v>")
            votes[n, "second"] = {
                "hidden-one": [("Accuracy/Mistranslation", "Major", marked)],
                "hidden-two": [("Accuracy/Omission", "Major", target[n, "second"])],
                "hidden-three": [("Accuracy/Omission", "Major", marked.replace("will", ""))],
            }
            if n > 16:
                votes[n, "second"]["hidden-one"].append(("Style/Awkward", "Minor", marked))
            panel.append((n, "first", "second"))
        mqm.write((source, target, votes), panel, folder)
        stage = SimpleNamespace(**{**vars(self.args), "out": folder / "audit-contrast"})
        rows, summary = fidelity.process(load(folder / "cases.jsonl"),
                                         load(folder / "contrast/proposals.jsonl"), stage, self.audit)
        save(stage.out / "audit.jsonl", rows)
        save(stage.out / "summary.json", [summary])

    def audit(self, prompt, schema, out, **kwargs):
        reviews = []
        for card in json.loads(prompt.rsplit("\n", 1)[-1]):
            if out.parent.parent.name == "screen":
                n = int(card["zh_focus"][0][1:].split("处")[0])
                issue = dict(kind="introduced", severity="material", category="modality",
                             zh="或升", en="will", note="hidden explanation")
                issues = [issue] if not self.empty and n in (1, 2, 3, 4, 5, 17, 18) else []
                if not self.empty and n == 1:
                    issues.append(dict(issue, severity="critical", category="other", zh="两米", en="ten"))
                if n == 4:
                    issues.append(dict(issue, severity="minor"))
                reviews.append(dict(id=card["id"], status="uncertain" if n == 17 else "complete",
                                    note="hidden concern", issues=issues))
            else:
                side = "A" if "will" in card["A"][0] else "B"
                reviews.append(dict(id=card["id"], faulty=side, severity="material", zh=card["cue"],
                                    en="ten" if card["cue"] == "两米" else "will", note="hidden verifier"))
        return dict(result({"reviews": reviews}), cached=False)

    def reply(self, prompt, schema, out, **kwargs):
        cache = out / "synthetic.json"
        if cache.exists():
            return dict(load(cache)[0], cached=True)
        cards = json.loads(prompt.rsplit("\n", 1)[-1])
        self.seen.append(cards)
        reviews = []
        for card in cards:
            n = int(card["chinese"][1:].split("处")[0])
            votes = []
            for rater in (1, 2, 3):
                limit = {1: 1, 2: 3, 3: 3, 4: 2, 5: 0, 17: 2, 18: 3}[n]
                decision = "match" if rater <= limit else "different"
                if n == 1 and card["zh"] == "两米":
                    decision = "match" if rater == 2 else "different"
                votes.append(dict(rater=rater, decision=decision,
                                  cue="错误引文" if n == 3 and rater == 3 else "水位",
                                  explanation="  " if n == 4 and rater == 2 else "The findings concern degree."))
            reviews.append(dict(id=card["id"], raters=votes))
        if self.failure == "missing":
            reviews.pop()
        elif self.failure == "order":
            reviews.reverse()
        elif self.failure == "foreign":
            reviews[0]["id"] = "private-foreign"
        elif self.failure == "rater":
            reviews[0]["raters"].reverse()
        data = result({"reviews": reviews})
        save(cache, [data])
        return dict(data, cached=False)

    def test_separate_issues_thresholds_and_replay(self):
        self.prepare()
        summary = concordance.run(self.args, self.reply)
        self.assertEqual(load(self.args.out / "summary.json"), [summary])
        full = summary["positive"]
        self.assertEqual((full["documents"], full["flagged_documents"], full["issues"]), (29, 7, 8))
        self.assertEqual(full["at_least_1"], {"issues": 7, "documents": 6})
        self.assertEqual(full["at_least_2"], {"issues": 4, "documents": 4})
        self.assertEqual(full["at_least_3"], {"issues": 2, "documents": 2})
        self.assertEqual((full["raters"]["uncertain"], full["downgraded"]), (2, 2))
        subset = summary["without_fluency_or_style"]
        self.assertEqual((subset["documents"], subset["at_least_2"]["documents"]), (16, 2))
        self.assertNotIn("hidden", json.dumps(self.seen))
        cards = [card for batch in self.seen for card in batch]
        self.assertEqual(len(cards), 8)
        for batch in self.seen:
            self.assertLessEqual(len(batch), 4)
            self.assertEqual(len({card["chinese"] for card in batch}), len(batch))
        self.assertEqual(set(cards[0]), {"id", "chinese", "reference", "contrast", "category", "zh", "en", "marks"})
        self.assertEqual([rater[0]["spans"] for rater in cards[0]["marks"]], [["will"], [], [""]])
        checks = load(self.args.out / "checks.jsonl")
        self.assertEqual([r["id"] for r in checks], [c["id"] for c in cards])
        self.assertEqual([r["issue_index"] for r in checks[:2]], [0, 1])
        self.assertEqual(checks[3]["raters"][2]["decision"], "match")
        self.assertEqual(checks[3]["raters"][2]["effective"], "uncertain")
        self.assertNotIn("water", self.log.getvalue() + json.dumps(summary))
        self.seen.clear()
        self.assertEqual(concordance.run(self.args, self.reply), summary)
        self.assertFalse(self.seen)
        self.args.batch = 2
        with self.assertRaises(ValueError):
            concordance.run(self.args, self.reply)
        self.assertFalse(self.seen)
        self.assertEqual(load(self.args.out / "summary.json"), [summary])

    def test_zero_eligible_findings(self):
        self.empty = True
        self.prepare()
        summary = concordance.run(self.args, self.reply)
        self.assertEqual(summary["positive"]["issues"], 0)
        self.assertEqual((self.args.out / "checks.jsonl").read_bytes(), b"")
        self.assertFalse(self.seen)

    def test_wrong_response_coverage_stops_publication(self):
        self.prepare()
        for self.failure in ("missing", "order", "foreign", "rater"):
            self.args.out = self.root / self.failure
            with self.subTest(self.failure), self.assertRaises(ValueError):
                concordance.run(self.args, self.reply)
            self.assertFalse((self.args.out / "summary.json").exists())

    def test_reject_changed_bindings_or_annotations_without_requests(self):
        self.prepare()
        for filename, key in (
            ("key.jsonl", "major"), ("key.jsonl", "id"), ("audit-contrast/audit.jsonl", "proposal"),
            ("audit-contrast/audit.jsonl", "input"), ("audit-contrast/summary.json", "passages"),
            ("reference/proposals.jsonl", "method"), ("contrast/proposals.jsonl", "changed"),
        ):
            path = self.args.panel / filename
            data = path.read_bytes()
            rows = load(path)
            rows[0][key] = "hidden"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.subTest(filename, key=key), self.assertRaises(ValueError) as caught:
                concordance.run(self.args, self.reply)
            self.assertNotIn("hidden", str(caught.exception))
            path.write_bytes(data)
        self.assertFalse(self.seen)

    def test_inconsistent_verification_despite_unchanged_counts(self):
        self.prepare()
        path = self.args.panel / "audit-contrast/audit.jsonl"
        rows = load(path)
        first = rows[0]["issues"][0]
        first["verification"]["faulty"] = "neither"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        with self.assertRaises(ValueError):
            concordance.run(self.args, self.reply)
        self.assertFalse(self.seen)
