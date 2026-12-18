"""Synthetic contrastive readings and private replay, without a manuscript or model."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import witness
from edit import publish, render
from inference import _check
from protocol import DATA_RULE, digest, load, save
from test_workshop import example

WORKING = dict(quote="opened", reading="开启了门，未交代方式")
OTHER = dict(quote="pushed open", reading="用力推开了门")
FIX = "He pushed the Blue Gate open."
PROOF = dict(verdict="repair", cue="推开", detail="The verb specifies a pushing motion.")
USAGE = dict(input_tokens=2, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=0)


class WitnessTests(unittest.TestCase):
    def setUp(self):
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.args = witness.parser().parse_args([
            "--cases", str(self.root / "cases"), "--chapters", str(self.root / "chapters"),
            "--draft", str(self.root / "draft"), "--control", str(self.root / "control"),
            "--upstream", "folio", "--out", str(self.root / "out"), "--workers", "1", "--model", "offline",
        ])
        self.calls = []
        self.alter = lambda stage, items: None

    def prepare(self, changed=(True,)):
        self.cases, self.drafts, self.controls, self.chapters = [], [], [], []
        for n, active in enumerate(changed, 1):
            case, chapter, _ = example(n)
            case["english"] = ["hidden early rendering.", "He waited. 密"]
            chapter["english"] = ["Before. 字", *case["english"], "After."]
            chapter["chinese"] = [*case["chinese"], "后来才说清。"]
            work = ["He opened the Blue Gate.", "He waited. 密"]
            other = ["He pushed open the Blue Gate. Spare wording." if active else work[0], work[1]]
            draft = render(case, dict(english=work), "folio")
            draft.update(protected=[dict(number=1, expressions=["He"])], withheld=["hidden draft suggestion"])
            control = render(case, dict(english=other), "fourth")
            control.update(score="hidden control score")
            self.cases.append(case)
            self.drafts.append(draft)
            self.controls.append(control)
            self.chapters.append(chapter)
        save(self.args.draft, reversed(self.drafts))
        save(self.args.control, reversed(self.controls))
        save(self.args.chapters, self.chapters)

    def reply(self, prompt, schema, out, **kwargs):
        _check(schema)
        stage = out.parent.parent.name
        cards = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append((stage, prompt, cards))
        result = []
        for card in cards:
            if stage == "read":
                p = card["passage"][0]
                a, b = (WORKING, OTHER) if "opened" in p["a"] else (OTHER, WORKING)
                result.append(dict(id=card["id"], contrasts=[dict(number=1, a=dict(a), b=dict(b))]))
            else:
                findings = [dict(PROOF, id=c["id"]) for c in card["contrasts"]]
                change = dict(number=1, id=findings[0]["id"], replacement=FIX)
                result.append(dict(id=card["id"], findings=findings, corrections=[change]))
        self.alter(stage, result)
        return dict(answer={"passages": result[::-1]}, seconds=1, cached=False, usage=USAGE)

    def run_trial(self):
        self.args.out = self.root / f"run-{len(self.calls)}"
        return witness.process(self.cases, self.args, self.reply)

    def test_blind_english_then_full_chinese_and_local_repairs(self):
        self.prepare((True, False, True, True))
        self.assertEqual((self.args.batch, self.args.effort), (2, "high"))
        rows = self.run_trial()
        self.assertEqual([s for s, _, _ in self.calls], ["read", "read", "check", "check"])
        sides = set()
        for stage, prompt, cards in self.calls:
            self.assertIn(DATA_RULE, prompt)
            self.assertNotRegex(prompt, "hidden|folio|fourth")
            for card in cards:
                if stage == "read":
                    self.assertIsNone(witness.HAN.search(prompt))
                    self.assertEqual(set(card), {"id", "en_before", "passage", "en_after"})
                    self.assertEqual(card["passage"][1], {"number": 2, "text": "He waited. […]"})
                    sides.add("opened" in card["passage"][0]["a"])
                    continue
                self.assertNotIn("Spare wording", prompt)
                self.assertEqual(card["zh_after"], ["雨落。", "后来才说清。"])
                self.assertEqual(card["english"][0], [1, self.drafts[0]["english"][0]])
                item, = card["contrasts"]
                self.assertEqual(item, dict(id=item["id"], number=1, working=WORKING, other=OTHER))
        self.assertEqual(sides, {True, False})
        self.assertEqual([r["english"][0] for r in rows], [FIX, self.drafts[1]["english"][0], FIX, FIX])
        self.assertEqual(rows[0]["evidence"], [dict(paragraph=2, cue="推开")])
        self.assertEqual(rows[0]["method"], "witness")
        decisions = load(self.args.out / "decisions.jsonl")
        self.assertEqual([d["checked"] for d in decisions], [True, False, True, True])
        self.assertEqual(decisions[1]["proposal"], digest(rows[1]))
        self.assertNotRegex(self.log.getvalue(), "hidden|Gate|推开")

    def test_filter_quotes_readings_and_unpaired_locations(self):
        self.prepare()

        def alter(stage, rows):
            if stage != "read":
                return
            items = rows[0]["contrasts"]
            item = items[0]
            items.extend([dict(item, number=2), dict(item, number=99), dict(item, a=dict(item["a"], quote="")),
                          dict(item, b=dict(item["b"], quote="pen")), deepcopy(item),
                          dict(item, b=dict(item["b"], reading=item["a"]["reading"] + "。")),
                          dict(item, a=dict(item["a"], reading="English only")),
                          dict(item, b=dict(item["b"], reading="长" * 49)),
                          dict(item, a=dict(item["a"], quote="Gate"), b=dict(item["b"], quote="Blue Gate"))])
        self.alter = alter
        self.run_trial()
        row, = load(self.args.out / "contrasts.jsonl")
        self.assertEqual(len(row["accepted"]), 1)
        self.assertEqual([x["reason"] for x in row["discarded"]],
                         ["paragraph", "paragraph", "quote", "quote", "duplicate", "reading", "reading",
                          "reading", "shared_words"])
        self.assertEqual(self.calls[1][2][0]["contrasts"], row["accepted"])

    def test_skip_idle_passages_and_missing_evidence(self):
        self.prepare((False, False))
        rows = witness.process(self.cases, self.args, self.reply)
        self.assertFalse(self.calls)
        self.assertEqual([r["english"] for r in rows], [d["english"] for d in self.drafts])
        self.assertFalse((self.args.out / "read").exists())
        self.args.control = self.root / "different"
        save(self.args.control, [render(c, c, "fourth") for c in self.cases])
        self.alter = lambda stage, rows: rows[0].update(contrasts=[])
        self.run_trial()
        self.assertEqual([r[0] for r in self.calls], ["read"])
        self.assertFalse((self.args.out / "check").exists())
        self.assertEqual(len(load(self.args.out / "decisions.jsonl")), 2)

    def test_masked_character_only_difference_requires_no_reading(self):
        self.prepare()
        self.args.control = self.root / "masked"
        alt = render(self.cases[0], {"english": [self.drafts[0]["english"][0], "He waited. 秘"]}, "fourth")
        save(self.args.control, [alt])
        row, = self.run_trial()
        self.assertEqual(self.calls, [])
        self.assertEqual(row["english"], self.drafts[0]["english"])
        self.assertEqual(load(self.args.out / "inputs.jsonl")[0]["changed"], [])

    def test_only_verified_findings_permit_changes(self):
        self.prepare()
        for finding, correction, flag in [
            (dict(verdict="uncertain"), {}, "unconfirmed"), (dict(verdict="keep"), {}, "unconfirmed"),
            (dict(detail="Fix."), {}, "insufficient_finding"), ({}, dict(number=2), "different_paragraph"),
            (dict(cue="后来"), {}, "unsupported"), (dict(cue="。"), {}, "unsupported"),
            ({}, dict(replacement="She pushed the Blue Gate open."), "missing"),
            ({}, dict(replacement='"He pushed the Blue Gate open."'), "quotation_change"),
        ]:
            def alter(stage, rows):
                if stage == "check":
                    rows[0]["findings"][0].update(finding)
                    rows[0]["corrections"][0].update(correction)
            self.alter = alter
            with self.subTest(flag=flag):
                row, = self.run_trial()
                self.assertEqual(row["english"], self.drafts[0]["english"])
                held, = row["withheld"]
                self.assertEqual(held["cue"], finding.get("cue", PROOF["cue"]))
                self.assertTrue(held.get(flag) or held.get("reason") == flag)

    def test_malformed_coverage_and_corrections_abort(self):
        self.prepare()
        for stage, mutation in [
            ("read", lambda rows: rows.clear()), ("read", lambda rows: rows[0].update(id="foreign")),
            ("read", lambda rows: rows[0]["contrasts"][0].update(number=True)),
            ("check", lambda rows: rows.append(rows[0])), ("check", lambda rows: rows[0]["findings"].clear()),
            ("check", lambda rows: rows[0]["findings"][0].update(id="foreign")),
            ("check", lambda rows: rows[0]["corrections"][0].update(id="foreign")),
            ("check", lambda rows: rows[0]["corrections"][0].update(number=0)),
            ("check", lambda rows: rows[0]["corrections"].extend(rows[0]["corrections"])),
        ]:
            self.alter = lambda current, rows: mutation(rows) if stage == current else None
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                self.run_trial()
            self.assertFalse((self.args.out / "decisions.jsonl").exists())

    def test_invalid_control_and_chapter_before_requests(self):
        self.prepare()
        for i, patch_ in enumerate((dict(input="wrong"), dict(method="folio"), dict(id="foreign"))):
            self.args.control = self.root / f"bad-{i}"
            save(self.args.control, [dict(self.controls[0], **patch_)])
            with self.assertRaises(ValueError):
                self.run_trial()
        self.args.control = self.root / "control"
        self.args.chapters = self.root / "oversized"
        self.chapters[0]["chinese"].append("雪" * 40_000)
        save(self.args.chapters, self.chapters)
        with self.assertRaisesRegex(ValueError, "40,000"):
            self.run_trial()
        self.assertFalse(self.calls)

    def test_replay_synthetic_transcripts_and_missing_records(self):
        self.prepare()
        cli = self.root / "local-only"
        cli.write_text(f"""#!{sys.executable}
import json, sys
c, = json.loads(sys.stdin.read().rsplit("\\n", 1)[1])
if "passage" in c:
    a,b = ({WORKING!r}, {OTHER!r}) if "opened" in c["passage"][0]["a"] else ({OTHER!r}, {WORKING!r})
    row = dict(id=c["id"], contrasts=[dict(number=1, a=a, b=b)])
else:
    key = c["contrasts"][0]["id"]
    row = dict(id=c["id"], findings=[dict({PROOF!r}, id=key)], corrections=[dict(id=key, number=1, replacement={FIX!r})])
print(json.dumps(dict(type="thread.started")))
print(json.dumps(dict(type="turn.started")))
print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(dict(passages=[row]))))))
print(json.dumps(dict(type="turn.completed", usage={USAGE!r})))
""")
        cli.chmod(0o700)
        with patch.dict(os.environ, LITERARY_CODEX_BIN=str(cli)):
            rows = witness.process(self.cases, self.args)
            publish(self.args, rows)
            cli.unlink()
            self.assertEqual(rows, witness.process(self.cases, self.args))
            for name in ("inputs", "contrasts", "decisions"):
                path = self.args.out / f"{name}.jsonl"
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                backup = path.rename(self.args.out / "saved")
                with self.assertRaises(ValueError):
                    witness.process(self.cases, self.args)
                backup.rename(path)
            self.args.control = self.root / "changed"
            save(self.args.control, [dict(self.controls[0], score="different")])
            with self.assertRaises(ValueError):
                witness.process(self.cases, self.args)
            self.args.control = self.root / "control"
            (self.args.out / "check/calls/0000/receipt.json").unlink()
            with self.assertRaises(RuntimeError):
                witness.process(self.cases, self.args)
