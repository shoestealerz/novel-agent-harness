"""Synthetic drift, repeated names, missing members and immutable locator replay."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import locate
from inference import InferenceError, _check
from protocol import DATA_RULE, compact, digest, load, save

EN = [
    ("Mira rolled the copper coin.", "Mira set the lamp down."),
    ("Mira opened the eastern gate.", "Mira crossed the river at dawn."),
    ("Mira folded the raincoat.", "Mira could smell burning pine."),
]
ZH = [("明妍滚动铜钱。", "明妍放下油灯。"), ("明妍推开东门。", "明妍天明渡河。"), ("明妍折起雨衣。", "明妍闻见松烟。")]
USAGE = dict(input_tokens=3, output_tokens=2, cached_input_tokens=0, reasoning_output_tokens=0)


def member(n, excerpts):
    lines = [excerpts[0], "。" * 500 + "secret middle" + "。" * 500, excerpts[1]]
    return dict(chapter=n, paragraphs=lines, status="ok", sha256=digest(["member", n, lines]))


def absent(q):
    return dict(id=q["id"], source="", status="absent", en_start="", en_end="", zh_start="", zh_end="")


class LocateTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.args = locate.parser().parse_args([
            "--english", str(self.root / "english"), "--chinese", str(self.root / "chinese"),
            "--start", "205", "--end", "207", "--out", str(self.root / "out"),
            "--workers", "1", "--model", "synthetic",
        ])
        self.en = [member(n, lines) for n, lines in enumerate(EN, 205)]
        self.zh = [member(205, (ZH[0][0], ZH[1][1])), member(206, (ZH[1][0], ZH[0][1])),
                   *(member(n, lines) for n, lines in enumerate(ZH, 207))]
        self.requests = []
        self.alter = lambda packet, matches: None
        self.index = 0

    def prepare(self):
        self.index += 1
        self.args.english = self.root / f"en-{self.index}"
        self.args.chinese = self.root / f"zh-{self.index}"
        self.args.out = self.root / f"out-{self.index}"
        save(self.args.english, self.en)
        save(self.args.chinese, self.zh)

    def reply(self, prompt, schema, out, **kwargs):
        packet = json.loads(prompt.rsplit("\n", 1)[1])
        self.requests.append((prompt, packet))
        _check(schema)
        matches = []
        for q in packet["english"]:
            start, end = q["start"].splitlines()[0], q["end"].splitlines()[-1]
            zh_start, zh_end = ZH[EN.index((start, end))]
            item = absent(q)
            for c in packet["chinese"]:
                if c["id"] in q["eligible"] and c["start"].startswith(zh_start) and c["end"].endswith(zh_end):
                    item.update(status="exact", source=c["id"], en_start=start, en_end=end,
                                zh_start=zh_start, zh_end=zh_end)
                    break
            matches.append(item)
        self.alter(packet, matches)
        return dict(answer={"matches": matches[::-1]}, usage=USAGE, cached=False, seconds=1)

    def run_search(self):
        self.prepare()
        return locate.run(self.args, self.reply)

    def test_real_drift_needs_both_edges_and_anonymous_candidates(self):
        self.assertEqual((self.args.radius, self.args.batch, self.args.effort), (18, 3, "high"))
        rows = self.run_search()
        self.assertEqual([r["source"] for r in rows], [207, 208, 209])
        self.assertEqual(load(self.args.out / "matches.jsonl"), rows)
        self.assertEqual((self.args.out / "matches.jsonl").stat().st_mode & 0o777, 0o600)
        for i, row in enumerate(rows):
            self.assertEqual(row, dict(chapter=i+205, status="exact", source=i+207, radius=18,
                                       input=self.en[i]["sha256"], source_sha256=self.zh[i+2]["sha256"],
                                       en_start=EN[i][0], en_end=EN[i][1], zh_start=ZH[i][0], zh_end=ZH[i][1]))
        (prompt, packet), = self.requests
        self.assertIn(DATA_RULE, prompt)
        self.assertNotRegex(prompt, "secret|chapter|sha256|jsonl|205|206|207|208|209")
        self.assertNotRegex(self.log.getvalue(), "Mira|明妍|secret|205")
        self.assertEqual(set(packet), {"english", "chinese"})
        for field, length in [("english", 450), ("chinese", 240)]:
            ids = [v["id"] for v in packet[field]]
            self.assertEqual(ids, sorted(ids))
            for card in packet[field]:
                self.assertRegex(card["id"], r"^[a-p]{16}$")
                self.assertEqual(len(card["start"]), length)
                self.assertEqual(len(card["end"]), length)
        self.assertEqual(rows, self.run_search())
        self.assertEqual(self.requests[0], self.requests[1])

    def test_limited_excerpts_and_short_chapters(self):
        lines = ["The tide is turning.", "A gust blew the sail.", "The rowers went home."]
        text = "\n".join(lines)
        self.assertEqual(locate.edges(lines, 25), (text[:25], text[-25:]))
        self.assertTrue(locate.supported(lines, lines[0], lines[-1], 450))
        for a, b in [(lines[-1], lines[0]), (lines[0], lines[0]), ("The tide", lines[-1]),
                     ("The tide is turning.\nA gust", lines[-1]), (None, lines[-1])]:
            self.assertFalse(locate.supported(lines, a, b, 450))
        self.assertFalse(locate.supported(["The tide is turning now."], "The tide is", "is turning now", 450))
        self.assertTrue(locate.supported(list(ZH[0]), *ZH[0], 240))
        self.assertFalse(locate.supported(list(ZH[0]), "明妍", ZH[0][1], 240))

    def test_partial_unknown_out_of_radius_and_unsupported_quotes(self):
        self.args.radius = 2
        def change(packet, matches):
            first = next(m for m in matches if m["en_start"] == EN[0][0])
            # A real id present for another English item, but +4 from this one.
            remote = next(c["id"] for c in packet["chinese"] if c["start"].startswith(ZH[2][0]))
            first.update(source=remote, zh_start=ZH[2][0], zh_end=ZH[2][1])
            next(m for m in matches if m["en_start"] == EN[1][0]).update(status="partial")
            next(m for m in matches if m["en_start"] == EN[2][0]).update(zh_end=ZH[0][1])
        self.alter = change
        rows = self.run_search()
        self.assertEqual([r["status"] for r in rows], ["unsupported", "partial", "unsupported"])
        for row in rows:
            self.assertIsNone(row["source"])
            self.assertIsNone(row["source_sha256"])
            self.assertFalse(set(locate.CUES).intersection(row))
        for change in [dict(zh_start="。"), dict(en_end="Mira"), dict(zh_end=""), dict(en_start="unseen"),
                       dict(en_start=EN[0][1]), dict(source="foreign"), dict(source=""), dict(status="absent")]:
            self.alter = lambda packet, matches: [m.update(change) for m in matches if m["en_start"] == EN[0][0]]
            with self.subTest(change):
                self.assertEqual(self.run_search()[0]["status"], "unsupported")

    def test_duplicate_edge_pair_is_ambiguous(self):
        self.zh.append(member(210, ZH[0]))
        rows = self.run_search()
        self.assertEqual(rows[0]["status"], "unsupported")
        evidence = load(self.args.out / "evidence.jsonl")
        self.assertEqual(evidence[0]["checks"][0]["assessment"], "ambiguous_source")
        self.assertEqual(rows[1]["status"], "exact")

    def test_missing_records_and_never_guess(self):
        self.en[1] = dict(chapter=206, status="missing")
        self.zh[-1] = dict(chapter=209, status="heading")
        rows = self.run_search()
        self.assertEqual([r["status"] for r in rows], ["exact", "missing", "absent"])
        self.assertIsNone(rows[1]["input"])
        self.assertIsNone(rows[2]["source"])
        self.zh = [dict(chapter=205, status="unreadable")]
        rows = self.run_search()
        self.assertEqual([r["status"] for r in rows], ["absent", "missing", "absent"])
        self.assertEqual(len(self.requests), 1)
        self.assertFalse((self.args.out / "plan.json").exists())

    def test_capped_split_search_checks_every_candidate_and_vetoes_uncertainty(self):
        self.args.end = self.args.start
        self.args.radius = 60
        self.zh = [member(i, ZH[0] if i == 207 else ZH[1]) for i in range(155, 246)]
        self.assertEqual(self.run_search()[0]["source"], 207)
        self.assertEqual([len(p["chinese"]) for _, p in self.requests], [45, 45, 1])
        self.assertEqual(len({c["id"] for _, p in self.requests for c in p["chinese"]}), len(self.zh))
        def partial(packet, matches):
            if matches[0]["status"] == "absent":
                matches[0].update(status="partial")
        self.alter = partial
        self.assertEqual(self.run_search()[0]["status"], "unsupported")

    def test_malformed_queries_and_records_fail_closed(self):
        for alter in (lambda p, rows: rows.pop(), lambda p, rows: rows.append(rows[0]),
                      lambda p, rows: rows[0].update(id="foreign"),
                      lambda p, rows: rows[0].update(status="guessed")):
            self.alter = alter
            with self.assertRaises((ValueError, InferenceError)):
                self.run_search()
            self.assertFalse((self.args.out / "matches.jsonl").exists())
        self.requests.clear()
        for bad in [dict(chapter=True), dict(chapter=206), dict(status="mystery"), dict(sha256="invalid"),
                    dict(paragraphs=[]), dict(paragraphs=["Chapter 205: hidden"]),
                    dict(paragraphs=["第205章 hidden"]), dict(filename="hidden")]:
            original = self.en[0]
            self.en[0] = dict(original, **bad)
            with self.subTest(bad), self.assertRaises(ValueError):
                self.run_search()
            self.en[0] = original
        for name, bad in [("radius", 0), ("batch", 0), ("start", 204), ("end", 208), ("end", 204)]:
            original = getattr(self.args, name)
            setattr(self.args, name, bad)
            with self.assertRaises(ValueError):
                self.run_search()
            setattr(self.args, name, original)
        self.assertFalse(self.requests)

    def test_synthetic_receipts_replay_and_redacted_errors(self):
        self.prepare()
        cli = self.root / "local-only"
        cli.write_text(f"""#!{sys.executable}
import json, sys
payload = json.loads(sys.stdin.read().rsplit("\\n", 1)[1])
matches = [dict(id=q["id"], source="", status="absent", en_start="", en_end="", zh_start="", zh_end="")
           for q in payload["english"]]
print(json.dumps(dict(type="thread.started")))
print(json.dumps(dict(type="turn.started")))
print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(dict(matches=matches))))))
print(json.dumps(dict(type="turn.completed", usage={USAGE!r})))
""")
        cli.chmod(0o700)
        with patch.dict(os.environ, LITERARY_CODEX_BIN=str(cli)):
            rows = locate.run(self.args)
            cli.unlink()
            self.assertEqual(rows, locate.run(self.args))
            self.en[0]["paragraphs"][1] += "Different middle."
            original = self.args.english
            self.args.english = self.root / "altered"
            save(self.args.english, self.en)
            with self.assertRaises(ValueError):
                locate.run(self.args)
            self.args.english = original
            (self.args.out / "calls/0000/receipt.json").unlink()
            with self.assertRaises(RuntimeError):
                locate.run(self.args)
        stderr = StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit):
            locate.parser().parse_args(["--start", "secret-english"])
        self.assertNotIn("secret", stderr.getvalue())
