"""Offline transfer tests using a synthetic, local 120-document suite."""
import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from edit import render
import external
from protocol import compact, load, save


class ExternalTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.data = self.root / "data"
        self.run = self.root / "run"
        self.cases = self.run / "cases.jsonl"
        self.proposals = self.run / "proposals.jsonl"
        self.out = self.run / "score"
        self.draft = "A boat came into the harbor."
        tasks = []
        key = {}
        for n in range(120):
            name = f"private-id-{n}"
            tasks.append(external.wmt.task(name, dict(source="船到港了。", draft=self.draft, chapter=n + 1)))
            key[name] = {
                "professional": self.draft if n < 60 else "A boat came into the harbor!",
                "domain": "private-domain", "sourceIssue": False,
                "errors": [{"span": [1, 2], "severity": "minor", "category": "private-annotation"}],
            }
        save(self.data / "tasks.jsonl", tasks)
        self.task_hash = sha256((self.data / "tasks.jsonl").read_bytes()).hexdigest()
        self.enterContext(patch.object(external, "TASKS_SHA256", self.task_hash))
        # Neither the manifest nor the evaluation key exists during preparation.
        self.assertEqual(external.prepare(self.data, self.run), {"documents": 120})
        self.rows = load(self.cases)
        save(self.data / "key.json", [key])
        self.key_hash = sha256((self.data / "key.json").read_bytes()).hexdigest()
        self.enterContext(patch.object(external, "KEY_SHA256", self.key_hash))
        self.manifest = dict(version=1, selected=120, archive=external.wmt.ARCHIVE_SHA256,
                             sha256={"tasks.jsonl": self.task_hash, "key.json": self.key_hash})
        save(self.data / "manifest.json", [self.manifest])

    def score(self, rows):
        save(self.proposals, rows)
        return external.score(self.data, self.cases, self.proposals, self.out)

    def test_cases_are_blind_and_identical_on_replay(self):
        external.prepare(self.data, self.run)
        text = self.cases.read_text()
        for secret in ("private-", "harbor!", "professional", "wmt-", "severity"):
            self.assertNotIn(secret, text)
        self.assertEqual(len({r["id"] for r in self.rows}), 120)
        self.assertEqual(len({r["chapter"] for r in self.rows}), 120)
        for row in self.rows:
            self.assertEqual(row["english"], [self.draft])
            self.assertEqual(row["chinese"], ["船到港了。"])
            self.assertEqual(row["zh_focus"], [1, 1])
            self.assertEqual(row["before"] + row["after"] + row["terms"], [])
        self.assertEqual(self.cases.stat().st_mode & 0o777, 0o600)

    def test_original_and_frozen_punctuation_distance(self):
        baseline = self.score([render(c, c, "original") for c in reversed(self.rows)])
        self.assertEqual(baseline["kept"]["unchanged"], 60)
        self.assertEqual(baseline["changed"]["draftDistance"], 60)
        self.assertEqual(baseline["changed"]["outputDistance"], 60)
        self.assertEqual(baseline["all"]["exactProfessional"], 60)
        self.assertEqual(baseline["all"]["equalDistance"], 120)
        path = self.out / "records.jsonl"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(len(load(path)), 120)
        self.assertEqual(external.wmt.analyze(self.data, path)["groups"]["all"]["scored"], 120)

    def test_local_fallback_and_withheld_stay_visible(self):
        text = {"english": ["A boat came into the harbor!"]}
        rows = [render(case, text, "line") for case in self.rows]
        rows[0] = render(self.rows[0], {"english": []}, "line")
        rows[1] = render(self.rows[1], self.rows[1], "line") | {"status": "withheld"}
        summary = self.score(rows)
        self.assertEqual(summary["kept"]["scheduled"], 60)
        self.assertEqual(summary["kept"]["incomplete"], 1)
        self.assertEqual(summary["kept"]["fallback"], 1)
        self.assertEqual(summary["kept"]["farther"], 58)
        self.assertEqual(summary["changed"]["closer"], 60)
        self.assertEqual(summary["changed"]["exactProfessional"], 60)
        self.assertEqual(summary["all"]["outputDistance"], 58)

    def test_modified_key_even_with_updated_manifest(self):
        path = self.data / "key.json"
        path.write_bytes(path.read_bytes() + b" ")
        self.manifest["sha256"]["key.json"] = sha256(path.read_bytes()).hexdigest()
        (self.data / "manifest.json").write_text(compact(self.manifest))
        with self.assertRaises(ValueError):
            self.score([render(c, c, "direct") for c in self.rows])
        self.assertFalse(self.out.exists())

    def test_modified_tasks_and_cases(self):
        self.rows[0]["english"][0] = "Another sentence."
        self.cases.write_text("".join(compact(r) + "\n" for r in self.rows))
        with self.assertRaises(ValueError):
            self.score([render(c, c, "direct") for c in self.rows])
        (self.data / "tasks.jsonl").write_text("{}")
        with self.assertRaises(ValueError):
            external.prepare(self.data, self.run)

    def test_missing_mixed_stale_or_modified_control(self):
        rows = [render(c, c, "direct") for c in self.rows]
        versions = [rows[:-1], rows + rows[:1], [rows[0] | {"method": "line"}, *rows[1:]],
                    [rows[0] | {"input": "stale"}, *rows[1:]],
                    [render(c, c, "private-label") for c in self.rows],
                    [render(c, {"english": ["Altered."]}, "original") for c in self.rows]]
        for i, items in enumerate(versions):
            self.proposals = self.run / f"attempt-{i}.jsonl"
            with self.subTest(i), self.assertRaises(ValueError):
                self.score(items)
        self.assertFalse(self.out.exists())

    def test_cli_numeric_aggregates_only(self):
        save(self.proposals, [render(c, c, "refine") for c in self.rows])
        argv = ["external.py", "score", "--data", str(self.data), "--out", str(self.out),
                "--cases", str(self.cases), "--proposals", str(self.proposals)]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()) as output:
            external.main()
        data = json.loads(output.getvalue())
        self.assertEqual(set(data), {"all", "kept", "changed"})
        self.assertEqual(load(self.out / "summary.json"), [data])
        for metrics in data.values():
            self.assertEqual(set(metrics), set(external.METRICS))
            self.assertTrue(all(type(v) is int for v in metrics.values()))
        for private in ("private-", str(self.root), self.draft, "refine", "船"):
            self.assertNotIn(private, output.getvalue())
