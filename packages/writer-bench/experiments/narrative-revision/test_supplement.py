"""Synthetic chapter coverage, optional suggestions and replay with no live inference."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import supplement
from inference import _check
from protocol import DATA_RULE, digest, load, save

USAGE = dict(input_tokens=2, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=0)
EN = ["A bell rang.", "He went outside.", "Night fell."]
ZH = ["钟响。", "传来话声。", "她轻声说。", "他出门。", "天黑了。"]
DEFAULT = [1, ("omitted", 1), ("omitted", 1), 2, 3]


class SupplementTests(unittest.TestCase):
    def setUp(self):
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.calls = []
        self.alter = lambda stage, reply: None
        self.count = 0

    def prepare(self, spec=DEFAULT, en=EN, zh=ZH):
        self.count += 1
        self.calls.clear()
        self.args = SimpleNamespace(coverage=self.root / f"in-{self.count}", out=self.root / f"out-{self.count}",
                                    workers=1, model="offline", effort="high", retry_failed=0)
        self.edition = dict(english=en.copy(), chinese=zh.copy())
        self.rows = []
        for n, item in enumerate(spec, 1):
            status, index = ("present", item) if isinstance(item, int) else item
            mapped = status in ("partial", "present")
            after = index if status == "omitted" else None
            reading = dict(number=n, status=status, zh=zh[n - 1] if status != "uncertain" else "",
                           en=en[index - 1] if mapped else "", first=index if mapped else 0,
                           last=index if mapped else 0, after=after, reason="Hidden judgment.")
            self.rows.append(dict(number=n, input=digest(self.edition), status=status, after=after,
                                  readings=[reading, dict(reading, reason="Hidden second reading.")]))

    def write(self):
        save(self.args.coverage / "edition.json", [self.edition])
        save(self.args.coverage / "coverage.jsonl", self.rows)

    def reply(self, prompt, schema, out, **kwargs):
        _check(schema)
        stage = out.parent.parent.name
        card = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append((stage, prompt, card))
        numbers = range(card["first"], card["last"] + 1)
        if stage == "translate":
            answer = dict(id=card["id"], translation=[dict(number=n, text=f"Line {n}.") for n in numbers])
        else:
            after = self.rows[card["first"] - 1]["after"]
            en = self.edition["english"]
            answer = dict(id=card["id"], status="omitted", after=after, complete=True, faithful=True,
                          left=en[after - 1] if after else "", right=en[after] if after < len(en) else "",
                          evidence=[dict(number=n, zh=self.edition["chinese"][n - 1]) for n in numbers],
                          reason="The voice is missing.")
        self.alter(stage, answer)
        return dict(answer=answer, usage=USAGE, seconds=1, cached=False)

    def trial(self):
        self.write()
        self.summary = supplement.run(self.args, self.reply)
        return load(self.args.out / "suggestions.jsonl")

    def test_one_range_two_independent_calls_no_insertions(self):
        self.prepare()
        self.rows[1]["readings"][1].update(zh="话声", provenance="Hidden record.")
        suggestion, = self.trial()
        self.assertEqual(self.summary, dict(groups=1, paragraphs=2, translations=1, checks=1, proposed=1, withheld=0))
        self.assertEqual(suggestion, dict(first=2, last=3, after=1, input=digest(self.edition), status="proposed",
                                          english=["Line 2.", "Line 3."], reason="The voice is missing."))
        self.assertEqual([s for s, _, _ in self.calls], ["translate", "verify"])
        for stage, prompt, card in self.calls:
            self.assertIn(DATA_RULE, prompt)
            self.assertNotIn("Hidden", prompt)
            self.assertEqual(card["english"], [[n, t] for n, t in enumerate(EN, 1)])
            self.assertEqual(card["chinese"], [[n, t] for n, t in enumerate(ZH, 1)])
            self.assertEqual((card["first"], card["last"]), (2, 3))
        draft, review = [card for _, _, card in self.calls]
        self.assertEqual(draft["after"], 1)
        self.assertNotIn("after", review)
        self.assertNotEqual(draft["id"], review["id"])
        self.assertEqual(review["candidate"], suggestion["english"])
        self.assertEqual(load(self.args.out / "summary.json"), [self.summary])
        self.assertEqual(load(self.args.out / "edition.json"), [self.edition])
        self.assertEqual(load(self.args.coverage / "edition.json"), [self.edition])
        self.assertEqual(load(self.args.coverage / "coverage.jsonl"), self.rows)
        self.assertNotRegex(self.log.getvalue(), "声|bell|Line|Hidden|voice")

    def test_boundaries_and_sparse_checks_keep_original_numbers(self):
        self.prepare([("omitted", 0), 1, ("omitted", 1), 2, ("omitted", 2)], en=EN[:2])
        def alter(stage, reply):
            if stage == "translate" and reply["translation"][0]["number"] == 3:
                reply["translation"].clear()
        self.alter = alter
        rows = self.trial()
        self.assertEqual(self.summary, dict(groups=3, paragraphs=3, translations=3, checks=2, proposed=2, withheld=1))
        self.assertEqual([(r["first"], r["after"], r["english"]) for r in rows],
                         [(1, 0, ["Line 1."]), (3, 1, []), (5, 2, ["Line 5."])])

    def test_no_omissions_even_with_disputed_readings(self):
        self.prepare([("partial", 1), ("note", 0), ("divider", 0), ("uncertain", 0), ("omitted", 1), 3],
                     zh=["啊", "作者的话", "——", "……", "风起。", "天黑了。"])
        self.rows[3]["readings"][1]["zh"] = "……"
        self.rows[4]["readings"][1]["after"] = 2
        self.rows[5]["readings"][1].update(first=2, last=2, en=EN[1])
        for r in self.rows[4:]:
            r.update(status="uncertain", after=None)
        self.write()
        for _ in range(2):
            summary = supplement.run(self.args, self.reply)
            self.assertEqual(set(summary.values()), {0})
        self.assertFalse(self.calls)
        self.assertEqual((self.args.out / "suggestions.jsonl").read_bytes(), b"")
        for phase in ("translate", "verify"):
            self.assertFalse((self.args.out / phase).exists())

    def test_conflicting_locations_held_before_drafting(self):
        for spec in ([1, ("omitted", 2), ("omitted", 2), 2, 3],
                     [1, ("omitted", 1), ("note", 0), ("omitted", 1), 3],
                     [1, ("omitted", 2), ("omitted", 1), 2, 3]):
            self.prepare(spec)
            for row in self.trial():
                self.assertEqual((row["status"], row["english"], row["reason"]),
                                 ("withheld", [], "conflicting_location"))
            self.assertFalse(self.calls)

    def test_revalidate_all_rows_before_requests(self):
        for change in [
            lambda r: r.pop(), lambda r: r.append(r[0]), lambda r: r.reverse(),
            lambda r: r[0].update(number=True), lambda r: r[4].update(input="stale"),
            lambda r: r[1].update(extra=4), lambda r: r[1].update(after=True),
            lambda r: r[1]["readings"].pop(), lambda r: r[1]["readings"][0].update(number=3),
            lambda r: r[1]["readings"][1].update(after=2), lambda r: r[1]["readings"][0].update(after=True),
            lambda r: r[1]["readings"][1].update(zh="声"), lambda r: r[2]["readings"][1].update(zh=ZH[0]),
            lambda r: r[1]["readings"][0].update(reason=" ... "), lambda r: r[0]["readings"][0].update(en=""),
            lambda r: r[4]["readings"][0].update(first=0), lambda r: r[0]["readings"][0].update(last=4),
            lambda r: r[4]["readings"][1].update(en=EN[1]), lambda r: r[3]["readings"][0].update(after=0),
            lambda r: r[1]["readings"][0].update(status="note", after=None),
            lambda r: r[1]["readings"][0].update(en=EN[1], first=2, last=2),
            lambda r: r[2].update(after=4, readings=[dict(a, after=4) for a in r[2]["readings"]]),
        ]:
            self.prepare()
            change(self.rows)
            self.write()
            with self.subTest(i=self.count), self.assertRaises(ValueError):
                supplement.run(self.args, self.reply)
            self.assertFalse(self.calls)
            self.assertFalse(self.args.out.exists())

    def test_edition_binding_and_private_inputs(self):
        for malformed in (dict(chinese=ZH, english=EN), dict(english=EN, chinese=ZH, note="extra"),
                          dict(english=[*EN, "x\ny"], chinese=ZH), dict(english=[*EN, ""], chinese=ZH),
                          dict(english=EN, chinese=[" 雪", *ZH[1:]])):
            self.prepare()
            self.edition = malformed
            for row in self.rows:
                row["input"] = digest(malformed)
            with self.assertRaises(ValueError):
                self.trial()
            self.assertFalse(self.calls)
        for mode in ("symlink", "public", "duplicate", "stale"):
            self.prepare()
            self.write()
            path = self.args.coverage / "edition.json"
            if mode == "symlink":
                path.symlink_to(path.rename(self.args.coverage / "saved"))
            elif mode == "public":
                path.chmod(0o644)
            elif mode == "duplicate":
                path.write_bytes(b'{"english":[],' + path.read_bytes()[1:])
            else:
                path.write_bytes(path.read_bytes().replace(b"bell", b"chime"))
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                supplement.run(self.args, self.reply)
            self.assertFalse(self.calls)

    def test_invalid_translation_stops_before_verification(self):
        for change in [lambda a: a.update(id="wrong"), lambda a: a["translation"].reverse(),
                       lambda a: a["translation"].pop(), lambda a: a["translation"][0].update(number=True),
                       *(lambda a, text=t: a["translation"][0].update(text=text)
                         for t in ("中文", " ", " x", "A\nB", "A\u2028B"))]:
            self.prepare()
            self.alter = lambda stage, a: change(a)
            row, = self.trial()
            self.assertEqual((row["status"], row["reason"], row["english"]),
                             ("withheld", "unavailable_translation", []))
            self.assertEqual(len(self.calls), 1)

    def test_unsupported_checks_never_show_a_translation(self):
        for mutation in [
            dict(id="foreign"), dict(status="present"), dict(status="partial"), dict(complete=False),
            dict(faithful=False), dict(reason=" "), dict(complete=1), dict(after=True), dict(after=2),
            dict(left=""), dict(right=""), dict(left="ell"), dict(right=EN[2]), dict(evidence=[]),
            dict(evidence=[dict(number=2, zh="话声")]), dict(evidence=[dict(number=2, zh="话声")] * 2),
            dict(evidence=[dict(number=2, zh="话声"), dict(number=3, zh="传来")]),
            dict(evidence=[dict(number=2, zh="话声"), dict(number=3, zh="说")]),
        ]:
            self.prepare()
            self.alter = lambda stage, a: a.update(mutation) if stage == "verify" else None
            with self.subTest(change=mutation):
                row, = self.trial()
                self.assertEqual((row["status"], row["english"]), ("withheld", []))
                self.assertEqual(self.summary["checks"], 1)
        self.prepare(en=EN[:2] * 2)
        self.alter = lambda stage, a: None
        row, = self.trial()
        self.assertEqual(row["reason"], "unsupported_neighbors")

    def test_private_receipt_replay_rejects_missing_or_changed_records(self):
        self.prepare()
        self.write()
        cli = self.root / "offline"
        cli.write_text(f"""#!{sys.executable}
import json, sys
c = json.loads(sys.stdin.read().rsplit("\\n", 1)[1])
if "candidate" in c:
    answer = dict(id=c["id"], status="omitted", after=1, complete=True, faithful=True,
                  left="bell rang", right="went outside", reason="The speech is missing.",
                  evidence=[dict(number=i, zh=c["chinese"][i-1][1]) for i in (2,3)])
else:
    answer = dict(id=c["id"], translation=[dict(number=i, text="A line.") for i in (2,3)])
print(json.dumps(dict(type="thread.started")))
print(json.dumps(dict(type="turn.started")))
print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(answer)))))
print(json.dumps(dict(type="turn.completed", usage={USAGE!r})))
""")
        cli.chmod(0o700)
        with patch.dict(os.environ, LITERARY_CODEX_BIN=str(cli)):
            first = supplement.run(self.args)
            cli.unlink()
            self.assertEqual(first["proposed"], 1)
            self.assertEqual(first, supplement.run(self.args))
            for name in ("inputs.json", "edition.json", "suggestions.jsonl", "translate/usage.json",
                         "verify/plan.json", "verify/calls/0000/receipt.json"):
                path = self.args.out / name
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                backup = path.rename(self.args.out / "saved")
                with self.subTest(missing=name), self.assertRaises(ValueError):
                    supplement.run(self.args)
                backup.rename(path)
            self.rows[0]["readings"][0].update(reason="Changed reading.")
            self.args.coverage = self.root / "changed"
            self.write()
            with self.assertRaises(ValueError):
                supplement.run(self.args)
