"""Synthetic locator transcripts, disjoint runs, and immutable private correspondence checks."""
from contextlib import redirect_stderr
from io import StringIO
import json
from types import SimpleNamespace
from unittest.mock import patch

import pair_runs
import locate
import sample
from cases import pick
from protocol import compact, digest, load, save
from test_evidence import Study, TOKENS
from test_locate import absent


def edition(numbers, english, failures):
    result = {}
    for n in numbers:
        if n in failures:
            result[n] = dict(chapter=n, status="heading")
            continue
        if english:
            paragraphs = [f"Mira lit the small lamp {n}.", "road " * 164 + "north.",
                          "stone " * 164 + "south.", f"The shutters closed at dusk {n}."]
        else:
            paragraphs = [f"点亮小灯笼{n}。", "雨落。", f"黄昏紧闭门窗{n}。"]
        result[n] = dict(chapter=n, status="ok", sha256=digest(["member", n, paragraphs]),
                         paragraphs=paragraphs)
    return result


class PairRunTests(Study):
    def search(self, first=111, last=195, *, pairs=None, failures=(), unavailable=(), retries=0):
        numbers = range(first, last + 1)
        self.en, self.zh = edition(numbers, True, failures), edition(numbers, False, unavailable)
        self.pairs = pairs if pairs is not None else {n: n + 4 for n in range(first, first + 5)}
        self.ids = {locate._card(row, 450)["id"]: n for n, row in self.en.items() if row["status"] == "ok"}
        self.args = pair_runs.parser().parse_args([
            "--english", str(self.root / "en"), "--chinese", str(self.root / "zh"),
            "--matches", str(self.root / "search" / "matches.jsonl"), "--out", str(self.root / "out")])
        save(self.args.english, self.en.values())
        save(self.args.chinese, self.zh.values())
        args = locate.parser().parse_args([
            "--english", str(self.args.english), "--chinese", str(self.args.chinese),
            "--start", str(first), "--end", str(last), "--workers", "1", "--out", str(self.args.matches.parent)])
        for limit in range(retries):
            self.failure = True
            args.retry_failed = limit
            with self.assertRaises(RuntimeError):
                locate.run(args)
        self.failure = False
        args.retry_failed = retries
        self.rows = locate.run(args)
        self.enterContext(patch("inference._exec", side_effect=AssertionError("unexpected model call")))

    def transcript(self, args, prompt, schema, timeout):
        if self.failure:
            return b"", 1
        packet = json.loads(prompt.rsplit("\n", 1)[1])
        answers = []
        for query in packet["english"]:
            n = self.ids[query["id"]]
            m = self.pairs.get(n)
            answer = absent(query)
            if m == "partial":
                answer.update(status="partial")
            elif m == "unsupported":
                answer.update(status="exact", source="foreign")
            elif m is not None:
                en, zh = self.en[n]["paragraphs"], self.zh[m]["paragraphs"]
                answer.update(status="exact", source=locate._card(self.zh[m], 240)["id"],
                              en_start=en[0], en_end=en[-1], zh_start=zh[0], zh_end=zh[-1])
            answers.append(answer)
        answer = compact(dict(matches=answers[::-1]))
        events = [dict(type="thread.started"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=answer)),
                  dict(type="turn.completed", usage=TOKENS)]
        return "\n".join(map(compact, events)).encode(), 0

    def test_shift_changes_holes_and_actual_sampler_predecessors(self):
        pairs = {}
        for start, end, shift in [(111, 113, 0), (114, 116, 1), (117, 120, 2), (121, 123, 3),
                                  (124, 126, 4), (128, 130, 4), (193, 195, -2)]:
            pairs.update({n: n + shift for n in range(start, end + 1)})
        pairs.update({131: "partial", 132: "unsupported"})
        self.search(pairs=pairs, failures={127}, unavailable={135})
        result = pair_runs.run(self.args)
        self.assertEqual(result, dict(examined=85, exact=22, runs=5, selected=15, candidates=10,
                                      exclusions=dict(same_number=3, shift_gap=2, short_run=2, missing=1,
                                                      absent=60, partial=1, unsupported=1)))
        mapping = load(self.args.out / "mapping.jsonl")
        self.assertEqual([r["chapter"] for r in mapping], list(self.en))
        rows = {r["chapter"]: r for r in mapping}
        self.assertEqual(rows[111], dict(chapter=111, source=111, status="excluded", reason="same_number"))
        self.assertEqual(rows[127], dict(chapter=127, source=None, status="excluded", reason="missing"))
        self.assertEqual([rows[n]["reason"] for n in range(121, 125)],
                         ["shift_gap", "short_run", "short_run", "context"])
        starts = [114, 118, 124, 128, 193]
        self.assertEqual([r["chapter"] for r in mapping if r["reason"] == "context"], starts)
        chapters = load(self.args.out / "chapters.jsonl")
        config = SimpleNamespace(split="confirmation", start=112, end=195, count=32, workers=1, retry_failed=0)
        index = sample.validate(chapters, config)
        self.assertEqual(list(index), [n + i for n in starts for i in range(3)])
        for n, row in index.items():
            self.assertEqual(row, dict(chapter=n, english=self.en[n]["paragraphs"],
                                       chinese=self.zh[pairs[n]]["paragraphs"]))
        selection = []
        eligible = list(sample.candidates(index, config, selection))
        self.assertEqual([row["chapter"] for row, _, _ in eligible],
                         [r["chapter"] for r in mapping if r["reason"] == "candidate"])
        for row, windows, _ in eligible:
            n = row["chapter"]
            self.assertEqual(rows[n - 1]["source"] + 1, rows[n]["source"])
            self.assertEqual(windows, pick(dict(chapter=n, english=self.en[n]["paragraphs"])))

    def test_continuation_allows_verified_zero_shift(self):
        self.search(259, 378, pairs={n: n for n in range(259, 379)})
        self.assertEqual(pair_runs.run(self.args), dict(examined=120, exact=120, runs=1, selected=120,
                                                       candidates=119, exclusions={}))
        rows = load(self.args.out / "mapping.jsonl")
        self.assertEqual([r["reason"] for r in rows[:2]], ["context", "candidate"])
        self.assertEqual(rows[-1]["chapter"], 378)

    def test_no_possible_comparison_needs_no_inference(self):
        self.search(pairs={}, unavailable=range(111, 196))
        self.assertFalse((self.args.matches.parent / "plan.json").exists())
        expected = dict(examined=85, exact=0, runs=0, selected=0, candidates=0, exclusions=dict(absent=85))
        self.assertEqual(pair_runs.run(self.args), expected)
        self.assertEqual((self.args.out / "chapters.jsonl").read_bytes(), b"")
        self.args.offline = True
        self.assertEqual(pair_runs.run(self.args), expected)
        save(self.args.matches.parent / "usage.json", [dict(fake=True)])
        with self.assertRaises(ValueError):
            pair_runs.run(self.args)

    def test_order_duplicate_and_evidence_rejections(self):
        self.search()
        for change in [dict(source=115), dict(source=114), dict(radius=19), dict(source_sha256=digest("wrong")),
                       dict(input=digest("wrong")), dict(en_start="fabricated"), dict(zh_end="。")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                pair_runs.select(self.en, self.zh, [self.rows[0], dict(self.rows[1], **change), *self.rows[2:]])
        for rows in [self.rows[1:], self.rows[:-1], self.rows[::-1], [self.rows[0], *self.rows],
                     [self.rows[0], *self.rows[2:]]]:
            with self.assertRaises(ValueError):
                pair_runs.select(self.en, self.zh, rows)
        duplicate = dict(self.zh)
        duplicate[119] = dict(duplicate[115], chapter=119)
        with self.assertRaises(ValueError):
            pair_runs.select(self.en, duplicate, self.rows)

    def test_unregistered_search(self):
        self.search(112, 195)
        with self.assertRaises(ValueError):
            pair_runs.run(self.args)
        self.assertFalse(self.args.out.exists())

    def test_even_plausible_alternate_matches_require_exact_saved_answers(self):
        self.search()
        folder = self.args.matches.parent
        for path, change in (
            (self.args.english, dict(paragraphs=[self.en[111]["paragraphs"][0], "Other body.",
                                                self.en[111]["paragraphs"][-1]])),
            (self.args.chinese, dict(sha256=digest("different"))),
            (self.args.matches, dict(en_start="Mira lit the small lamp")),
            (folder / "search.json", dict(end=194)),
            (folder / "search.json", dict(batch=2)),
            (folder / "search.json", dict(targets={})),
            (folder / "evidence.jsonl", dict(checks=[])),
            (folder / "plan.json", dict(model="different")),
            (folder / "usage.json", dict(calls=0)),
            (folder / "calls/0000/receipt.json", dict(request_sha256=digest("stale"))),
        ):
            with self.subTest(file=path.name, changed=list(change)):
                original = path.read_bytes()
                data = load(path)
                data[0].update(**change)
                if path.name == "receipt.json":
                    data[0].pop("sha256")
                    data[0]["sha256"] = digest(data[0])
                path.write_text("".join(compact(row) + "\n" for row in data))
                if path == self.args.matches:
                    pair_runs.select(self.en, self.zh, data)
                with self.assertRaisesRegex(ValueError, "^Invalid or incomplete private correspondence records$"):
                    pair_runs.run(self.args)
                self.assertFalse(self.args.out.exists())
                path.write_bytes(original)
        (folder / "calls/0000/receipt.json").unlink()
        with self.assertRaises(ValueError):
            pair_runs.run(self.args)

    def test_replay_retries_no_writes_and_existing_immutable_files(self):
        self.search(retries=4)
        self.args.offline = True
        with self.assertRaises(ValueError):
            pair_runs.run(self.args)
        self.assertFalse(self.args.out.exists())
        self.args.offline = False
        expected = pair_runs.run(self.args)
        self.assertEqual(expected["candidates"], 4)
        self.assertEqual(pair_runs.run(self.args), expected)
        self.args.offline = True
        snapshot = {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in self.root.rglob("*") if p.is_file()}
        with patch("pair_runs.save", side_effect=AssertionError("unexpected write")):
            self.assertEqual(pair_runs.run(self.args), expected)
        self.assertEqual(snapshot, {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in snapshot})
        for path in self.args.out.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            path.write_bytes(b"{}\n")
            for self.args.offline in (True, False):
                with self.assertRaises(ValueError):
                    pair_runs.run(self.args)
                self.assertEqual(path.read_bytes(), b"{}\n")
            path.write_bytes(snapshot[path][1])
        binding = self.args.out / "bindings.json"
        binding.unlink()
        with self.assertRaises(ValueError):
            pair_runs.run(self.args)
        self.assertFalse(binding.exists())
        binding.write_bytes(snapshot[binding][1])
        binding.chmod(0o600)
        chapters = self.args.out / "chapters.jsonl"
        chapters.unlink()
        self.args.offline = True
        with self.assertRaises(ValueError):
            pair_runs.run(self.args)
        self.assertFalse(chapters.exists())
        self.args.offline = False
        self.assertEqual(pair_runs.run(self.args), expected)
        self.assertEqual(chapters.read_bytes(), snapshot[chapters][1])

    def test_private_files_and_safe_errors(self):
        self.search()
        folder = self.args.matches.parent
        for path in (self.args.english, self.args.chinese, self.args.matches, folder / "search.json",
                     folder / "evidence.jsonl", folder / "calls/0000/receipt.json"):
            with self.subTest(file=path.name):
                path.chmod(0o644)
                with self.assertRaises(ValueError):
                    pair_runs.run(self.args)
                path.chmod(0o600)
        with patch.object(self.args, "english", self.root / "alias"):
            self.args.english.symlink_to(self.root / "en")
            with self.assertRaises(ValueError):
                pair_runs.run(self.args)
        self.args.out.mkdir(mode=0o700)
        path = self.args.out / "chapters.jsonl"
        path.symlink_to(self.root / "private-missing")
        with self.assertRaises(ValueError):
            pair_runs.run(self.args)
        self.assertFalse((self.args.out / "mapping.jsonl").exists())
        self.assertFalse((self.root / "private-missing").exists())
        error = StringIO()
        with redirect_stderr(error), self.assertRaises(SystemExit):
            pair_runs.parser().parse_args(["--english", "private-word"])
        self.assertNotIn("private-word", error.getvalue())
