"""Read-only chapter review using invented texts and offline structured replies."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import review_data
import change_audit
import coverage_map
import supplement
import cases
import edit
import fidelity
from protocol import compact, digest, load, save

USAGE = dict(input_tokens=2, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=0)


class ReviewDataTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch("inference._exec", self.transcript))
        self.paths = [self.root / name for name in ("input", "chapters.jsonl", "cases.jsonl", "prior", "proposal")]
        self.original, self.books, self.cases, self.control, self.proposal = self.paths
        self.zh = ["他也许回来。", "她低声说道。", "别走。", "她二十四岁。", "天色已晚。"]
        self.english = ["He could return.", "She was 23.", "</script><p>It was late.</p>"]
        self.separators = ["\ufeff\t ", " \r\n\r\n\t", "\n  \r  ", " \r"]
        self.raw = "".join(a + b for a, b in zip(self.separators, [*self.english, ""], strict=True))
        self.original.write_bytes(self.raw.encode())
        save(self.root / "intake.json", [dict(version=1, input=sha256(self.raw.encode()).hexdigest())])
        book = dict(chapter=2, english=self.english, chinese=self.zh)
        save(self.books, [dict(chapter=1, english=["hidden prior"], chinese=["前文。"]), book])
        self.aligned = []
        for focus, (a, b) in zip(cases.pick(book, full=True, breaks=[1]), [(1, 3), (4, 5)], strict=True):
            record = dict(id=focus["id"], first=a, last=b, first_cue=self.zh[a-1], last_cue=self.zh[b-1],
                          confidence="partial" if a == 1 else "clear", note="hidden alignment")
            self.aligned.append(cases.align(focus, self.zh, record, []))
        save(self.cases, self.aligned)
        self.prior = ["He might return.", "She was 24.", self.english[-1]]
        self.revised = ["He will return.", *self.prior[1:]]
        save(self.control, self.version(self.prior, "fourth"))
        save(self.proposal, self.version(self.revised, "witness"))
        self.options = {}
        self.accept = True
        self.omitted = True
        self.unsure = False

    def version(self, lines, method):
        rows = []
        for i, case in enumerate(self.aligned):
            start = case["start"] - 1
            row = edit.render(case, dict(english=lines[start:start + len(case["english"])]), method)
            rows.append(dict(row, withheld=[] if i else ["hidden edit"], prompt="hidden prompt"))
        return rows

    def build(self):
        return review_data.build(*self.paths, **self.options)

    def reject(self, path, change):
        old = path.read_bytes()
        rows = load(path)
        change(rows)
        path.write_text("".join(compact(r) + "\n" for r in rows))
        try:
            with self.assertRaisesRegex(ValueError, "^Check the original"):
                self.build()
        finally:
            path.write_bytes(old)

    def test_layout_untrusted_text_exact_keys_and_no_writes(self):
        def snapshot():
            return [(p, p.stat().st_mtime_ns, p.read_bytes()) for p in sorted(self.root.iterdir())]
        before = snapshot()
        result = self.build()
        self.assertEqual(snapshot(), before)
        self.assertEqual(set(result), {"version", "method", "english", "control", "proposal", "chinese",
                                      "separators", "windows", "flags", "gaps", "checks"})
        self.assertEqual((result["version"], result["method"]), (1, "witness"))
        self.assertEqual(result["separators"], self.separators)
        self.assertEqual(result["english"], self.english)
        self.assertEqual(result["control"], self.prior)
        self.assertEqual(result["proposal"], self.revised)
        self.assertEqual(result["chinese"], self.zh)
        self.assertEqual(result["windows"], [
            dict(start=1, end=1, first=1, last=3, confidence="partial"),
            dict(start=2, end=3, first=4, last=5, confidence="clear"),
        ])
        self.assertEqual(result["checks"], dict(coverage=False, supplement=False, change=False, audit=False))
        self.assertEqual(result["gaps"], [])
        self.assertEqual([(f["start"], f["end"], f["kind"]) for f in result["flags"]],
                         [(1, 1, "alignment"), (1, 1, "withheld"), (2, 3, "continuity")])
        self.assertNotIn("hidden", compact(result))
        self.assertEqual(self.log.getvalue(), "")
        self.paths[-1] = self.control
        same = self.build()
        self.assertEqual(same["proposal"], same["control"])
        self.assertEqual(same["method"], "fourth")

    def test_reject_stale_layout_broken_bindings_and_links(self):
        self.original.write_bytes(self.raw.replace("\r\n", "\n").encode())
        with self.assertRaises(ValueError):
            self.build()
        self.original.write_bytes(self.raw.encode())
        for path in self.paths:
            backup = path.rename(self.root / "saved")
            path.symlink_to(backup)
            with self.assertRaises(ValueError):
                self.build()
            path.unlink()
            backup.rename(path)
        for path in (self.control, self.proposal):
            for change in [
                lambda r: r.pop(), lambda r: r[0].update(id=r[1]["id"]), lambda r: r[0].update(input="wrong"),
                lambda r: r[0].update(changed=True), lambda r: r[0].update(english=["A\nB"]),
                lambda r: r[1].update(status="review"), lambda r: r[0].update(method="mixed"),
                lambda r: [row.update(method="../other") for row in r],
            ]:
                self.reject(path, change)
        self.reject(self.books, lambda r: r[0].update(chapter=2))
        self.reject(self.books, lambda r: r[1]["chinese"].reverse())
        self.reject(self.cases, lambda r: r.reverse())
        self.control.chmod(0o644)
        with self.assertRaises(ValueError):
            self.build()

    def test_endpoint_and_order_checks_with_fresh_digests(self):
        for mutation in [
            lambda r: r[0]["alignment"].pop("first_cue"),
            lambda r: r[1]["alignment"].update(last_cue="wrong"),
            lambda r: r[0]["alignment"].update(id="wrong"),
            lambda r: r[1]["alignment"].update(confidence="uncertain"),
            lambda r: r[1].update(start=1),
            lambda r: r[1].update(before=["wrong"]),
            lambda r: r[0]["chinese"].reverse(),
        ]:
            records = load(self.cases)
            mutation(records)
            for path in (self.control, self.proposal):
                rows = load(path)
                for row, record in zip(rows, records):
                    row["input"] = digest(record)
                path.write_text("".join(compact(r) + "\n" for r in rows))
            self.reject(self.cases, mutation)

    def args(self, name):
        self.options[name] = self.root / name
        return SimpleNamespace(out=self.options[name], model="offline", effort="high", workers=1,
                               retry_failed=0, cases=self.cases, chapters=self.books, proposals=self.proposal,
                               left=self.control, right=self.proposal, batch=1)

    def reply(self, prompt):
        card = json.loads(prompt.rsplit("\n", 1)[1])
        if "focus" in card:
            readings = []
            for n in card["focus"]:
                row = dict(number=n, zh=self.zh[n-1], en="", first=0, last=0, status="uncertain",
                           reason="hidden reading", after=-1)
                if n in (2, 3) and self.omitted:
                    row.update(status="omitted", after=1)
                elif n in (1, 4):
                    index = 1 if n == 1 else 2
                    row.update(first=index, last=index, en=self.revised[index-1],
                               status="present" if n == 1 else "partial")
                readings.append(row)
            return dict(id=card["id"], readings=readings)
        if "candidate" in card:
            return dict(id=card["id"], complete=True, faithful=self.accept, after=1, status="omitted",
                        left="will return", right="She was", reason="The speech is absent.",
                        evidence=[dict(number=i, zh=self.zh[i-1]) for i in (2, 3)])
        return dict(id=card["id"], translation=[dict(number=2, text="She whispered."), dict(number=3, text="Stay.")])

    def transcript(self, args, prompt, schema, timeout):
        events = [dict(type="thread.started"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=compact(self.reply(prompt)))),
                  dict(type="turn.completed", usage=USAGE)]
        return "\n".join(map(compact, events)).encode(), 0

    def coverage(self, injected=False):
        coverage_map.run(self.args("coverage"))
        args = self.args("supplement")
        args.coverage = self.options["coverage"]
        def runner(prompt, schema, out, **kwargs):
            return dict(answer=self.reply(prompt), usage=USAGE, seconds=1, cached=False)
        supplement.run(args, runner if injected else None)

    def test_only_verified_supplements_and_coverage_flags(self):
        self.coverage()
        result = self.build()
        self.assertEqual(result["gaps"], [dict(first=2, last=3, after=1, english=["She whispered.", "Stay."],
                                               reason="The speech is absent.")])
        self.assertEqual(result["checks"], dict(coverage=True, supplement=True, change=False, audit=False))
        self.assertEqual(result["proposal"], self.revised)
        self.assertEqual([f["start"] for f in result["flags"] if f["kind"] == "coverage"], [1, 2, 2])
        self.assertNotIn("hidden", compact(result))
        root = self.options["supplement"]
        for change in [
            lambda r: r[0].update(after=True), lambda r: r[0].update(input="stale"),
            lambda r: r[0].update(reason="different"), lambda r: r[0].update(first=1),
            lambda r: r[0]["english"].reverse(), lambda r: r[0]["english"].pop(),
            lambda r: r[0].update(status="withheld"), lambda r: r.clear(),
        ]:
            self.reject(root / "suggestions.jsonl", change)
        self.reject(root / "inputs.json", lambda r: r[0].update(coverage="stale"))
        self.reject(root / "verify/calls/0000/receipt.json", lambda r: r[0]["answer"].update(left="forged"))
        attempt = root / "verify/calls/0000"
        backup = attempt.rename(self.root / "unused")
        with self.assertRaises(ValueError):
            self.build()
        backup.rename(attempt)
        self.reject(self.options["coverage"] / "coverage.jsonl", lambda r: r[1]["readings"][1].update(after=2))
        self.reject(self.options["coverage"] / "summary.json", lambda r: r[0].update(omitted=0))
        self.paths[-1] = self.control
        with self.assertRaises(ValueError):
            self.build()
        self.paths[-1] = self.proposal
        self.options.pop("coverage")
        with self.assertRaises(ValueError):
            self.build()

    def test_empty_or_withheld_translation_and_missing_check(self):
        self.accept = False
        self.coverage()
        result = self.build()
        self.assertFalse(result["gaps"])
        self.assertTrue(any("translation was withheld" in f["message"] for f in result["flags"]))
        self.options.pop("supplement")
        self.assertFalse(self.build()["checks"]["supplement"])

    def test_no_gap_is_distinct_from_unavailable(self):
        self.omitted = False
        self.coverage()
        result = self.build()
        self.assertTrue(result["checks"]["supplement"])
        self.assertEqual(result["gaps"], [])

    def test_offline_injected_runner_still_binds_verified_wording(self):
        self.coverage(injected=True)
        self.assertEqual(len(self.build()["gaps"]), 1)
        self.reject(self.options["supplement"] / "suggestions.jsonl", lambda r: r[0]["english"].reverse())

    def audit_reply(self, prompt, schema, out, **kwargs):
        cards = json.loads(prompt.rsplit("\n", 1)[1])
        reviews = []
        for card in cards:
            if "original" in card:
                if len(card["original"]) == 1:
                    issue = dict(kind="introduced", category="modality", zh="也许", en="will")
                else:
                    issue = dict(kind="repaired", category="other", zh="二十四", en="23")
                issue.update(severity="material", note="hidden initial finding")
                status = "uncertain" if self.unsure else "complete"
                reviews.append(dict(id=card["id"], status=status, issues=[issue], note="hidden screen"))
            else:
                word = "will" if card["cue"] == "也许" else "23"
                side = next(k for k in ("A", "B") if word in card[k][0])
                reviews.append(dict(id=card["id"], faulty=side, severity="material",
                                    zh=card["cue"], en=word, note="hidden verification"))
                if self.unsure:
                    reviews[-1].update(faulty="uncertain", severity="none")
        return dict(answer=dict(reviews=reviews), usage=USAGE, cached=False, seconds=1)

    def audit(self):
        args = self.args("audit")
        rows, summary = fidelity.process(self.aligned, load(self.proposal), args, self.audit_reply)
        save(args.out / "audit.jsonl", rows)
        save(args.out / "summary.json", [summary])

    def test_unresolved_repair_is_distinct_from_introduced_harm(self):
        self.unsure = True
        self.audit()
        concerns = [f["message"] for f in self.build()["flags"] if f["kind"] == "meaning"]
        self.assertTrue(any("inconclusive" in message for message in concerns))
        self.assertTrue(any("possible repair" in message for message in concerns))
        self.assertFalse(any("Two readings" in message for message in concerns))

    def test_both_audit_baselines_and_verified_repairs(self):
        self.audit()
        change_audit.run(self.args("change"), self.audit_reply)
        result = self.build()
        self.assertEqual(result["checks"], dict(coverage=False, supplement=False, change=True, audit=True))
        concerns = [f for f in result["flags"] if f["kind"] == "meaning"]
        self.assertEqual([f["start"] for f in concerns], [1, 1])
        self.assertTrue(all("how certain" in f["message"] for f in concerns))
        self.assertNotIn("hidden", compact(result))
        self.reject(self.options["change"] / "bindings.jsonl", lambda r: r[1].update(left="stale"))
        self.reject(self.options["change"] / "cases.jsonl", lambda r: r[1].update(chinese=["wrong"]))
        for folder in self.options.values():
            for change in [
                lambda r: r[1].update(input="wrong"), lambda r: r[1].update(proposal="wrong"),
                lambda r: r[0]["issues"][0]["verification"].update(zh="wrong"),
                lambda r: r[0]["issues"][0].update(verdict="dismissed"), lambda r: r.reverse(),
            ]:
                self.reject(folder / "audit.jsonl", change)
