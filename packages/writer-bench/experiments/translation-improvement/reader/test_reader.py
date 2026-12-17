"""Offline tests using only invented dialogue."""

import json
from pathlib import Path
import re
import stat
import tempfile
import unittest

import reader


def record(target, index=0, start=1, chapter=1, coverage="full", source="阁下，请留步。"):
    uid = f"demo-{chapter}-p{start}-{start + 1}"
    refs = [f"p{start}", f"p{start + 1}"]
    lines = ["“Wait,” he said.", "The gate was closed."]
    context = [{"kind": "manuscript", "ref": ref, "text": line} for ref, line in zip(refs, lines)]
    if source:
        context.insert(0, {"kind": "story_state", "ref": "source-zh", "text": source})
    task = {
        "id": uid, "job": "revise", "authority": "propose", "context": context,
        "contextSpec": {"focusRefs": refs, "dependencyRefs": ["source-zh"] if source else []},
        "metadata": {"chapter": chapter, "split": "development", "corpus": "demo",
                     "index": index, "chunks": 2, "coverage": coverage},
    }
    response = {"taskId": uid, "text": "\n".join(lines), "metadata": {"strategy": target}}
    return {"targetId": target, "trial": 0, "task": task, "response": response}


class Reader(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.first = [record("identity"), record("identity", 1, 3)]
        self.second = [record("direct"), record("direct", 1, 3)]
        self.second[0]["response"]["text"] = "“Halt,” he said.\nThe gate was closed."

    def write_runs(self, *runs):
        paths = []
        for i, rows in enumerate(runs):
            path = self.folder / f"run-{i}.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            paths.append(path)
        return paths

    def test_three_targets_chapter_order_and_reordered_files(self):
        self.first.append(record("identity", chapter=3, coverage="sample", source=""))
        self.second.insert(0, record("direct", chapter=3, coverage="sample", source=""))
        third = [record("sparse", 1, 3), record("sparse", chapter=3, coverage="sample", source=""), record("sparse")]
        result = reader.compare(self.write_runs(self.first[::-1], self.second, third))
        full, excerpt = result["chapters"]
        self.assertEqual((full["chapter"], excerpt["chapter"]), (1, 3))
        self.assertEqual([p["start"] for p in full["windows"]], [1, 3])
        self.assertEqual(result["targets"], ("identity", "direct", "sparse"))
        self.assertEqual(excerpt["coverage"], "sample")
        self.assertFalse(excerpt["source"])
        self.assertTrue(full["source"])
        self.assertEqual(full["windows"][0]["versions"][0]["diffs"], [None, None])

    def test_diff_reconstructs_both_texts(self):
        first = "“Wait,  wait!” he said. <The gate> & 雨"
        second = "‘Wait!’ she said,  雨."
        spans = reader.difference(first, second)
        self.assertEqual("".join(part[0] for part in spans), first)
        self.assertEqual("".join(part[-1] for part in spans), second)
        self.assertIsNone(reader.difference(first, first))

    def test_reject_different_material_or_ids(self):
        for bad in ([], [self.second[0]], [self.second[0]] * 2, self.first, [self.first[0], self.second[1]]):
            with self.assertRaises(ValueError):
                reader.compare(self.write_runs(self.first, bad))
        for field, value in (("trial", 1), ("error", "failed")):
            self.second[0][field] = value
            with self.assertRaises(ValueError):
                reader.compare(self.write_runs(self.first, self.second))
            self.second[0] = record("direct")
        self.second[0]["task"]["context"][1]["text"] += " Another line."
        with self.assertRaisesRegex(ValueError, "contents differ"):
            reader.compare(self.write_runs(self.first, self.second))
        self.second[0] = record("direct")
        self.second[0]["response"]["taskId"] = "different"
        with self.assertRaisesRegex(ValueError, "mismatch"):
            reader.compare(self.write_runs(self.first, self.second))

    def test_reject_disordered_or_inconsistent_windows(self):
        for kwargs in ({"index": 0, "start": 3}, {"index": 1, "start": 4}, {"index": 1, "start": 2},
                       {"index": 2, "start": 3}, {"index": 1, "start": 3, "source": "Other"}):
            with self.assertRaises(ValueError):
                reader.compare(self.write_runs(*([record(t), record(t, **kwargs)] for t in ("a", "b"))))
        for row in (self.first[1], self.second[1]):
            row["task"]["contextSpec"]["focusRefs"].reverse()
        with self.assertRaisesRegex(ValueError, "paragraph order"):
            reader.compare(self.write_runs(self.first, self.second))

    def test_missing_window_remains_visible_as_partial_input(self):
        result = reader.compare(self.write_runs(self.first[1:], self.second[1:]))
        chapter = result["chapters"][0]
        self.assertEqual((chapter["chunks"], len(chapter["windows"])), (2, 1))
        self.assertEqual(chapter["windows"][0]["start"], 3)

    def test_unaligned_and_invalid_status_never_disguised_as_real_edits(self):
        draft = ["one", "two"]
        for status, text in (("unaligned", "one\ntwo"), ("edited", "combined"), ("incomplete", ""), ("edited", "one\n ")):
            v = reader.proposal(draft, {"metadata": {"status": status}, "text": text})
            self.assertNotIn("diffs", v)
            self.assertEqual(v["block"], text)
        for status in ("invalid", "withheld", "partial"):
            v = reader.proposal(draft, {"metadata": {"status": status}, "text": "one\ntwo"})
            self.assertEqual(v["status"], status)
        with self.assertRaises(ValueError):
            reader.proposal(draft, {"metadata": {"status": "invalid"}, "text": "three\nfour"})

    def test_inert_text_private_file_and_no_overwrites(self):
        trap = "</ScRiPt><img src=x onerror=alert(1)> & \u2028"
        for row in self.first + self.second:
            row["task"]["context"][0]["text"] = trap
            row["task"]["metadata"]["secret"] = "hidden-variable"
            row["response"]["artifacts"] = {"data": {"raw": "rejected-original"}}
        self.second[0]["response"]["text"] = trap + "\nLine"
        paths = self.write_runs(self.first, self.second)
        before = [p.read_bytes() for p in paths]
        out = self.folder / "reading.html"
        reader.write_reader(paths, out)
        page = out.read_text(encoding="utf-8")
        self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
        self.assertNotIn("<img", page)
        self.assertNotIn("hidden-variable", page)
        self.assertNotIn("rejected-original", page)
        self.assertNotIn("innerHTML", page)
        self.assertEqual(page.count("</script>"), 2)
        self.assertIn(reader.checksum(reader.SCRIPT), page)
        raw = re.search(r'application/json">(.*?)</script>', page, re.S).group(1)
        self.assertEqual(json.loads(raw)["chapters"][0]["source"], trap)
        with self.assertRaises(FileExistsError):
            reader.write_reader(paths, out)
        with self.assertRaises(ValueError):
            reader.write_reader(paths, self.folder / "book.epub")
        (self.folder / ".git").touch()
        with self.assertRaisesRegex(ValueError, "outside Git"):
            reader.write_reader(paths, self.folder / "other.html")
        self.assertEqual([p.read_bytes() for p in paths], before)


if __name__ == "__main__":
    unittest.main()
