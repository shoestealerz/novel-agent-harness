"""Exercise the transfer diagnostic with a small synthetic release."""

import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from wmt import analyze, distance, encode, prepare, sample, target_span, touched


def fixture(path, source="船<v>已</v>离港。", target="The boat has <v>leave</v> the harbor already."):
    # The reviewed rows are 3 and 2 in the release but 1 and 2 in the MQM file.
    rows = [
        "system\tdoc\tdocSegId\tglobalSegId\trater\tsource\ttarget\tcategory\tseverity\tmetadata",
        "best_wmt_mt\tnews_b:zh-en\t1\t1\tr\t风向变了。\tThe wind has changed its direction.\tNo-error\tNo-error\t{}",
        f"best_wmt_mt\tnews_a:zh-en\t2\t2\tr\t{source}\t{target}\tFluency/Grammar\tmajor\tmeta\t\t\t{{}}",
        f"best_wmt_mt\tnews_a:zh-en\t2\t2\tr\t{source}\t{target}\tSource issue\tminor\t{{}}",
        "best_wmt_mt\tnews_a:zh-en\t1\t3\tr\tignored\tignored\tFound\tHOTW-test\t{}",
        "mid_wmt_mt\tnews_a:zh-en\t1\t3\tr\tignored\tignored\tAccuracy\tminor\t{}",
    ]
    first = "This part is outside the reviewed sample."
    last = "The wind has changed its direction."
    files = {
        "data/zh-en.metadata": ["news\ta", "news\ta", "news\tb"],
        "data/generaltest2023.zh-en.src.zh": ["船。", "船已离港。", "风向变了。"],
        "data/generaltest2023.zh-en.ref.ref-best-wmt.en": [first, "The boat has leave the harbor already.", last],
        "data/generaltest2023.zh-en.ref.ref-best-wmt-edited.en": [first, "The boat has left the harbor already.", last],
        "mqm/mqm_generalMT2023_zhen.tsv": rows,
    }
    with ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr("wmt23_collaborative_collection_release/" + name, "\n".join(content))
    return sha256(path.read_bytes()).hexdigest()


class TransferTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.archive = self.base / "input.zip"
        self.digest = fixture(self.archive)
        self.data = self.base / "out"
        self.manifest = prepare(self.archive, self.data, self.digest, {"news": 1})
        self.tasks = [json.loads(line) for line in (self.data / "tasks.jsonl").read_bytes().splitlines()]
        self.key = json.loads((self.data / "key.json").read_bytes())

    def records(self, field="draft"):
        return [{
            "task": task, "trial": 0, "targetId": "self-test",
            "response": {
                "protocolVersion": 1, "taskId": task["id"],
                "text": self.key[task["id"]][field] if field == "professional" else task["context"][1]["text"],
            },
        } for task in self.tasks]

    def report(self, records):
        path = self.base / "records.jsonl"
        path.write_bytes(b"".join(map(encode, records)))
        return analyze(self.data, path, self.digest)["groups"]

    def test_private_reproducible_reviewed_tasks(self):
        self.assertEqual(prepare(self.archive, self.base / "again", self.digest, {"news": 1}), self.manifest)
        self.assertEqual(self.manifest["reviewed"], 2)
        for path in [self.data, *self.data.iterdir()]:
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.assertEqual({task["metadata"]["chapter"] for task in self.tasks}, {1, 2})
        for task in self.tasks:
            self.assertEqual(task["job"], "revise")
            self.assertEqual(task["authority"], "propose")
            self.assertEqual(task["contextSpec"], {"focusRefs": ["p1"], "dependencyRefs": ["source-zh"]})
            self.assertEqual(task["context"][0]["kind"], "story_state")
            self.assertRegex(task["id"], "^wmt-[0-9a-f]{20}$")
            self.assertNotRegex(json.dumps(task), "news_|outside the reviewed|left|major|Fluency|professional|<v>")
        entry = next(x for x in self.key.values() if x["sourceIssue"])
        self.assertEqual(entry["segment"], 2)
        self.assertEqual(len(entry["errors"]), 1)
        self.assertEqual(entry["errors"][0]["span"], [13, 18])

    def test_bad_release_output_and_alignment(self):
        with self.assertRaisesRegex(ValueError, "digest"):
            prepare(self.archive, self.base / "bad")
        with self.assertRaisesRegex(ValueError, "new directory"):
            prepare(self.archive, self.data, self.digest)
        (self.base / ".git").touch()
        with self.assertRaisesRegex(ValueError, "outside Git"):
            prepare(self.archive, self.base / "bad", self.digest)
        (self.base / ".git").unlink()
        for label, kwargs in [("source", {"source": "不符"}), ("target", {"target": "Wrong text"})]:
            with self.subTest(label), self.assertRaisesRegex(ValueError, label + " mismatch"):
                prepare(self.archive, self.base / "bad", fixture(self.archive, **kwargs), {"news": 1})

    def test_distinct_documents_without_order_dependence(self):
        rows = [
            {"draft": "This is the translated draft in English.", "professional": "Revised", "source": "例",
             "domain": "news", "document": doc, "segment": i}
            for doc in ("a", "b", "c") for i in range(1, 4)
        ]
        rows[0]["professional"] = rows[0]["draft"]
        picked = sample(rows, {"news": 1})
        self.assertEqual(sample(rows[::-1], {"news": 1}), picked)
        self.assertEqual(len({r["document"] for r in picked.values()}), 2)
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            sample(rows[:3], {"news": 1})

    def test_span_mapping_and_edit_units(self):
        self.assertEqual(target_span("go   <v>go</v>", "go go"), [3, 5])
        self.assertEqual(target_span('"A ""<v>B</v>"""', 'A "B"'), [3, 4])
        self.assertIsNone(target_span("<v>A</v>", "A."))
        self.assertIsNone(target_span("A<v></v>", "A"))
        self.assertEqual(touched("sing", "sting", [[0, 4], [1, 4], [0, 1]]), {0})
        self.assertEqual(touched("ship", "sip", [[1, 2], [2, 4]]), {0})
        self.assertEqual(distance("Go  now.", "go now!"), 2)
        self.assertEqual(distance("Go.", ""), 2)

    def test_control_and_reference_replay(self):
        identity = self.report(self.records()[::-1])
        self.assertEqual(identity["kept"]["unchanged"], 1)
        self.assertEqual(identity["all"]["meanDistanceReduction"], 0)
        self.assertEqual(identity["changed"]["outputTouched"], 0)
        oracle = self.report(self.records("professional"))
        self.assertEqual(oracle["all"]["exactProfessional"], 2)
        self.assertEqual(oracle["changed"]["bothTouched"], 1)
        self.assertEqual(oracle["draftSeverity/major"]["closer"], 1)
        self.assertEqual(oracle["all"]["sourceIssues"], 1)
        self.assertEqual(oracle["all"]["outputDistance"], 0)

    def test_failures_stay_in_denominator(self):
        records = self.records()
        records[0]["response"]["metadata"] = {"status": "incomplete"}
        records[1]["response"]["text"] = "First.\nSecond."
        counts = self.report(records)["all"]
        self.assertEqual((counts["scheduled"], counts["scored"], counts["incomplete"], counts["unaligned"]),
                         (2, 0, 1, 1))
        self.assertIsNone(counts["meanDistanceReduction"])
        records[0]["error"] = "private error"
        del records[0]["response"]
        self.assertEqual(self.report(records)["all"]["executionError"], 1)

    def test_spurious_edit_is_not_an_exact_match(self):
        records = self.records()
        for record in records:
            record["response"]["text"] += " Really?"
        totals = self.report(records)
        self.assertEqual(totals["kept"]["exactProfessional"], 0)
        self.assertEqual(totals["kept"]["farther"], 1)
        self.assertEqual(totals["all"]["meanDistanceReduction"], -2)
        self.assertEqual(totals["changed"]["outputTouched"], 0)

    def test_no_cross_run_or_key_mismatch(self):
        records = self.records()
        for bad in (records[:1], records + records, [records[0], dict(records[1], trial=1)],
                    [records[0], dict(records[1], targetId="other")]):
            with self.assertRaises(ValueError):
                self.report(bad)
        bad = self.records()
        bad[0]["response"]["taskId"] = bad[1]["task"]["id"]
        with self.assertRaisesRegex(ValueError, "response identity"):
            self.report(bad)
        records[0]["task"]["prompt"] = "changed"
        with self.assertRaises(ValueError):
            self.report(records)
        (self.data / "key.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "Modified"):
            self.report(records)


if __name__ == "__main__":
    unittest.main()
