"""Synthetic release and draft checks without reading external texts or calling a model."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import discourse
from context_window import context
from inference import InferenceError, _check
from protocol import digest, load, save


def release():
    rows = []
    for i in range(1, 201):
        count = discourse.LENGTHS.get(i, 1)
        raw = "\r\n \n".join(f"  虚构第{i}篇的第{n}行。  " for n in range(1, count + 1))
        rows.append(dict(prompt_id=str(i), ori_text=raw, prompt="hidden instruction",
                         reference_list="hidden standard", Secondary_Domain="hidden domain"))
    return rows[::-1]


class DiscourseTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.args = SimpleNamespace(out=self.root / "trial", workers=1, retry_failed=0,
                                    model="synthetic", effort="high")
        self.texts = discourse.select(release())
        self.requests = []
        self.error = None

    def reply(self, prompt, schema, out, **kwargs):
        _check(schema)
        path = out / "synthetic.json"
        if path.exists():
            return dict(load(path)[0], cached=True)
        self.requests.append(prompt)
        card = json.loads(prompt.rsplit("\n", 1)[-1])
        lines = [dict(number=n, text=f"Invented line {n}." + " Echo." * 45) for n, _ in card["chinese"]]
        answer = dict(id=card["id"], english=lines)
        if self.error == "id":
            answer["id"] = "foreign"
        elif self.error == "reversed":
            lines.reverse()
        elif self.error == "missing":
            lines.pop()
        elif self.error == "number":
            lines[0]["number"] = True
        elif self.error == "duplicate":
            lines[1]["number"] = 1
        elif self.error:
            lines[-1]["text"] = self.error
        result = dict(answer=answer, seconds=1, usage=dict(input_tokens=10, cached_input_tokens=0,
                                                        output_tokens=5, reasoning_output_tokens=1))
        save(path, [result])
        return dict(result, cached=False)

    def test_release_pin_and_nonblank_divisions(self):
        path = self.root / "changed.json"
        path.write_text(json.dumps(release()))
        with self.assertRaisesRegex(ValueError, "Unexpected DiscoX release"):
            discourse.sources(path)
        self.assertEqual(list(self.texts), [26, 79, 1, 51, 86])
        self.assertEqual([len(lines) for lines in self.texts.values()], [28, 24, 4, 11, 12])
        self.assertEqual(self.texts[1], [f"虚构第1篇的第{n}行。" for n in range(1, 5)])
        for patch in (dict(prompt_id="2"), dict(prompt_id="999"), dict(ori_text=" \n"),
                      dict(ori_text=None), dict(ori_text="甲\n乙\n丙\n丁\0")):
            rows = release()
            rows[-1].update(patch)
            with self.subTest(patch), self.assertRaises(ValueError):
                discourse.select(rows)

    def test_private_complete_drafts_and_exact_replay(self):
        chapters, cases = discourse.run(self.texts, self.args, self.reply)
        self.assertEqual([c["chapter"] for c in chapters], list(self.texts))
        self.assertEqual(len(self.requests), 5)
        for prompt, chapter in zip(self.requests, chapters, strict=True):
            self.assertNotIn("hidden", prompt)
            self.assertNotIn("DiscoX", prompt)
            card = json.loads(prompt.rsplit("\n", 1)[-1])
            self.assertEqual(set(card), {"id", "chinese"})
            self.assertRegex(card["id"], r"^[0-9a-f]{20}$")
            self.assertEqual(card["chinese"], [[n, line] for n, line in enumerate(chapter["chinese"], 1)])
            group = [c for c in cases if c["chapter"] == chapter["chapter"]]
            self.assertEqual(group, discourse.aligned(chapter))
            self.assertEqual([line for c in group for line in c["english"]], chapter["english"])
            self.assertEqual(group[0]["before"], [])
            self.assertEqual(group[-1]["after"], [])
            for case in group:
                context(case, chapter)
        self.assertEqual(len({c["id"] for c in cases}), len(cases))
        self.assertNotIn("Invented", self.log.getvalue())
        self.assertNotIn("虚构", self.log.getvalue())
        for filename, expected in (("chapters.jsonl", chapters), ("cases.jsonl", cases)):
            path = self.args.out / filename
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(load(path), expected)
        self.assertEqual(load(self.args.out / "usage.json")[0]["calls"], 5)
        self.assertEqual((chapters, cases), discourse.run(self.texts, self.args, self.reply))
        self.assertEqual(len(self.requests), 5)
        self.texts[51][0] = "改过的原文。"
        with self.assertRaises(ValueError):
            discourse.run(self.texts, self.args, self.reply)
        self.assertEqual(len(self.requests), 5)

    def test_long_lines_are_not_split_or_dropped(self):
        en = [str(n) + " word" * 199 for n in range(7)]
        zh = [f"这里有一行长于十二个字符的占位文字，第{n}行。" for n in range(7)]
        cases = discourse.aligned(dict(chapter=4, english=en, chinese=zh))
        self.assertEqual(len(cases), 7)
        middle = cases[3]
        self.assertEqual(middle["id"], digest(["discourse-1", 4, 3, 4])[:20])
        self.assertEqual((middle["start"], middle["zh_start"], middle["zh_focus"]), (4, 2, [4, 4]))
        self.assertEqual(middle["before"], en[1:3])
        self.assertEqual(middle["after"], en[4:6])
        self.assertEqual(middle["chinese"], zh[1:6])
        self.assertEqual(middle["terms"], [])
        self.assertEqual(middle["alignment"], dict(id=middle["id"], first=4, last=4, confidence="clear",
                         note="", first_cue=zh[3][:12], last_cue=zh[3][-12:]))

    def test_reject_bad_coverage_or_identity_without_partial_results(self):
        for i, error in enumerate(("id", "number", "missing", "reversed", "duplicate", " ", "A\nB", "A\u2028B")):
            self.args.out = self.root / f"failed-{i}"
            self.error = error
            with self.subTest(error), self.assertRaises((InferenceError, ValueError)):
                discourse.run(self.texts, self.args, self.reply)
            self.assertFalse((self.args.out / "chapters.jsonl").exists())
            self.assertFalse((self.args.out / "cases.jsonl").exists())
            self.assertTrue((self.args.out / "usage.json").is_file())

    def test_invalid_pair_or_missing_document(self):
        for patch in ({"chapter": True}, {"english": []}, {"chinese": ["甲", "乙"]},
                      {"english": ["line\n"]}, {"chinese": ["\0"]}, {"english": "text"}):
            with self.subTest(patch), self.assertRaises(ValueError):
                discourse.aligned(dict(chapter=1, english=["One."], chinese=["甲。"]) | patch)
        self.texts.pop(79)
        with self.assertRaises(ValueError):
            discourse.run(self.texts, self.args, self.reply)
        self.assertFalse(self.requests)
