"""Synthetic registration, document checks and offline transitions with no external data."""
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import criteria
import discourse
from edit import render
from inference import InferenceError, _check
from protocol import DATA_RULE, compact, digest, load, save
from test_discourse import release

USAGE = dict(input_tokens=10, cached_input_tokens=0, output_tokens=5, reasoning_output_tokens=1)


def synthetic():
    data = release()
    for row in data:
        n = int(row["prompt_id"])
        if n not in criteria.POINTS:
            continue
        row["prompt"] = "翻译，中文翻译成英文。hidden instructions"
        row["Secondary_Domain"] = "小说" if n in (26, 79) else "散文"
        row["reference_list"] = "\n".join(f"考点 {i}：核对第{i}处灯的位置。"
                                          for i in range(1, criteria.POINTS[n] + 1))
    return data


class CriteriaTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.data = synthetic()
        self.chapters = [dict(chapter=n, chinese=zh, english=[
            f"An old lantern stood near the window at the end of hall {i}." for i in range(len(zh))
        ]) for n, zh in discourse.select(self.data).items()]
        self.cases = [case for document in self.chapters for case in discourse.aligned(document)]
        self.original = [render(case, case, "original") for case in self.cases]
        self.proposals = [dict(render(case, {"english": [
            line.replace("old", "brass") for line in case["english"]
        ]}, "privateeditor"), withheld=["hidden comment"]) for case in self.cases]
        self.raw = compact(self.data).encode()
        self.enterContext(patch.object(discourse, "RELEASE", sha256(self.raw).hexdigest()))
        self.requests = []
        self.bad = None
        self.index = 0

    def files(self, *, raw=None, chapters=None, cases=None, proposals=None, method="privateeditor"):
        self.index += 1
        folder = self.root / str(self.index)
        folder.mkdir(mode=0o700)
        args = SimpleNamespace(data=folder / "data", chapters=folder / "chapters", cases=folder / "cases",
                               proposals=folder / "proposals", out=folder / "result", method=method,
                               workers=1, model="synthetic", effort="high", retry_failed=0)
        args.data.write_bytes(self.raw if raw is None else raw)
        save(args.chapters, reversed(self.chapters if chapters is None else chapters))
        save(args.cases, reversed(self.cases if cases is None else cases))
        save(args.proposals, reversed(self.proposals if proposals is None else proposals))
        return args

    def reply(self, prompt, schema, out, **kwargs):
        self.requests.append(prompt)
        card = json.loads(prompt.rsplit("\n", 1)[1])
        original = "old lantern" in card["english"][0]
        checks = [dict(id=point["id"], verdict=criteria.LABELS[(i // 3 if original else i) % 3],
                       zh="虚构", en="lantern", reason="The location is explicit.")
                  for i, point in enumerate(card["criteria"])]
        answer = dict(id=card["id"], checks=checks)
        if self.bad:
            self.bad(answer)
        checks.reverse()
        _check(schema)
        return dict(answer=answer, cached=False, seconds=1, usage=USAGE)

    def test_only_one_assembled_version_per_request(self):
        args = self.files()
        self.assertGreater(len(self.cases), 5)
        summary = criteria.run(args, self.reply)
        self.assertEqual(len(self.requests), 5)
        for chapter, prompt in zip(self.chapters, self.requests, strict=True):
            self.assertIn(DATA_RULE, prompt)
            for value in ("privateeditor", "hidden", "old lantern", "chapter", "DiscoX"):
                self.assertNotIn(value, prompt)
            card = json.loads(prompt.rsplit("\n", 1)[1])
            self.assertEqual(set(card), {"id", "english", "chinese", "criteria"})
            self.assertEqual(card["chinese"], chapter["chinese"])
            self.assertEqual(card["english"], [line.replace("old", "brass") for line in chapter["english"]])
            self.assertEqual(len(card["criteria"]), criteria.POINTS[chapter["chapter"]])
        self.assertEqual(summary["fiction"]["total"], dict(n=27, met=9, missed=9, uncertain=9, unsupported=0))
        self.assertEqual([d["n"] for d in summary["essays"]["documents"]], [5, 14, 7])
        self.assertEqual(load(args.out / "summary.json"), [summary])
        self.assertEqual((args.out / "checks.jsonl").stat().st_mode & 0o777, 0o600)
        self.assertNotRegex(compact(summary) + self.log.getvalue(), "privateeditor|hidden|lantern|虚构|考点|id")

    def test_invalid_versions_and_mapping_fail_before_calls(self):
        case, *rest = self.cases
        proposal, *others = self.proposals
        chapter = self.chapters[0]
        for kwargs in [
            dict(raw=self.raw + b" "), dict(method="other"), dict(method=""), dict(chapters=self.chapters[1:]),
            dict(chapters=[*self.chapters, chapter]),
            dict(chapters=[dict(chapter, chinese=chapter["chinese"][::-1]), *self.chapters[1:]]),
            dict(cases=rest), dict(cases=[*rest, case, case]), dict(proposals=others),
            dict(proposals=self.proposals + [proposal]), dict(proposals=self.original),
            dict(method="original", proposals=[dict(p, method="original") for p in self.proposals]),
            *(dict(cases=[dict(case, **bad), *rest]) for bad in (
                dict(zh_focus=[1, 2]), dict(start=2), dict(chapter=True),
                dict(chinese=case["chinese"][::-1]), dict(english=case["english"][::-1]))),
            *(dict(proposals=[dict(proposal, **bad), *others]) for bad in (
                dict(input="stale"), dict(method="original"), dict(changed=True), dict(status="invalid"),
                dict(english=["Wrong."]), dict(id="other"))),
        ]:
            with self.subTest(index=self.index), self.assertRaises(ValueError):
                criteria.run(self.files(**kwargs), self.reply)
        self.assertFalse(self.requests)

    def test_bad_criterion_layout(self):
        for value in (None, "考点 2：重复", "考点 1：", "无编号"):
            data = deepcopy(self.data)
            row = next(r for r in data if r["prompt_id"] == "26")
            lines = row["reference_list"].splitlines()
            row["reference_list"] = "\n".join([value, *lines[1:]] if value else lines[1:])
            raw = compact(data).encode()
            with patch.object(discourse, "RELEASE", sha256(raw).hexdigest()), self.assertRaises(ValueError):
                criteria.run(self.files(raw=raw), self.reply)
        self.assertFalse(self.requests)

    def test_unsupported_evidence_stays_in_denominator(self):
        def invalidate(answer):
            for point, change in zip(answer["checks"], [
                dict(en="absent text"), dict(zh="。"), dict(en="ant"), dict(reason="Yes."), dict(zh="missing"),
            ]):
                point.update(change, verdict="met")
        self.bad = invalidate
        args = self.files()
        summary = criteria.run(args, self.reply)
        records = load(args.out / "checks.jsonl")
        for row in records:
            self.assertEqual([r["flags"] for r in row["results"][:5]],
                             [["en"], ["zh"], ["en"], ["reason"], ["zh"]])
            self.assertTrue(all(r["status"] == "uncertain" for r in row["results"][:5]))
        self.assertEqual(summary["fiction"]["total"]["unsupported"], 10)
        self.assertEqual(summary["essays"]["total"]["unsupported"], 15)

    def test_incomplete_corrupt_or_misidentified_judgments(self):
        for self.bad in (lambda a: a.update(id="other"), lambda a: a["checks"].pop(),
                         lambda a: a["checks"][0].update(id=a["checks"][1]["id"]),
                         lambda a: a["checks"][0].update(verdict="almost")):
            args = self.files()
            with self.assertRaises((ValueError, InferenceError)):
                criteria.run(args, self.reply)
            self.assertFalse((args.out / "checks.jsonl").exists())
            self.assertTrue((args.out / "usage.json").is_file())

    def test_offline_matrix_and_tampering(self):
        a, b = self.files(proposals=self.original, method="original"), self.files()
        for args in (a, b):
            criteria.run(args, self.reply)
        report = criteria.compare(a.out / "checks.jsonl", b.out)
        self.assertEqual(report["fiction"]["documents"][0]["matrix"], [[1, 1, 1]] * 3)
        self.assertEqual(report["fiction"]["total"], dict(n=27, matrix=[[3, 3, 3]] * 3,
                                                         repairs=3, losses=3, unresolved=15))
        self.assertEqual(report["essays"]["total"]["n"], 26)
        self.assertEqual(report["essays"]["documents"][0]["matrix"], [[1, 1, 1], [1, 1, 0], [0, 0, 0]])
        reverse = criteria.compare(b.out, a.out)
        self.assertEqual(reverse["essays"]["documents"][0]["matrix"], [[1, 1, 0], [1, 1, 0], [1, 0, 0]])
        self.assertNotRegex(compact(report), "privateeditor|hidden|lantern|虚构|考点|id")
        with self.assertRaises(ValueError):
            criteria.compare(a.out, a.out)
        for i, alter in enumerate((
            lambda r: r.update(method="other"), lambda r: r.update(draft="a" * 64),
            lambda r: r["card"]["criteria"][0].update(text="考点1：不同"),
            lambda r: r["results"][0].update(status="uncertain"),
            lambda r: r["answer"]["checks"].pop(),
            lambda r: r.update(chapter=79),
        )):
            rows = load(b.out / "checks.jsonl")
            record = rows[0]
            alter(record)
            record.pop("sha256")
            record["sha256"] = digest(record)
            folder = self.root / f"tampered-{i}"
            save(folder / "checks.jsonl", rows)
            save(folder / "summary.json", load(b.out / "summary.json"))
            with self.subTest(i=i), self.assertRaises(ValueError):
                criteria.compare(a.out, folder)
        (b.out / "summary.json").write_text("{}")
        with self.assertRaises(ValueError):
            criteria.compare(a.out, b.out)

    def test_receipts_replay_without_an_executable(self):
        cli = self.root / "local-only"
        cli.write_text(f"""#!{sys.executable}
import json, sys
card = json.loads(sys.stdin.read().rsplit("\\n", 1)[1])
checks = [dict(id=p["id"], verdict="missed", zh="虚构", en="lantern", reason="A detail is missing.")
          for p in card["criteria"]]
answer = dict(id=card["id"], checks=checks)
print(json.dumps(dict(type="thread.started")))
print(json.dumps(dict(type="turn.started")))
print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(answer)))))
print(json.dumps(dict(type="turn.completed", usage={USAGE!r})))
""")
        cli.chmod(0o700)
        args = self.files()
        with patch.dict(os.environ, LITERARY_CODEX_BIN=str(cli)):
            result = criteria.run(args)
            cli.unlink()
            self.assertEqual(result["fiction"]["total"]["missed"], 27)
            self.assertEqual(criteria.run(args), result)
            self.assertEqual(load(args.out / "usage.json")[0]["calls"], 5)
            (args.out / "calls/0001/receipt.json").unlink()
            with self.assertRaises(RuntimeError):
                criteria.run(args)
