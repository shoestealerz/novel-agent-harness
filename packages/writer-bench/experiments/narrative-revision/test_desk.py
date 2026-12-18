"""The portable review should preserve original whitespace and treat every line as data."""
from html.parser import HTMLParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import desk


def sample():
    return {
        "version": 1, "method": "council",
        "english": [
            "At the time the ferry came, Qin was already waiting at the end of the pier.",
            "“Any news coming down from North Peak?” he made an inquiry.",
            "The ferryman shook his head.",
            "Underneath the bridge, water was the colour of iron.",
            "“Then I think perhaps we ought to turn around.”",
            "Behind them, the bell rang again.",
        ],
        "control": [
            "By the time the ferry came, Qin was waiting at the end of the pier.",
            "“Any news from North Peak?” he asked.",
            "The ferryman shook his head.",
            "Below the bridge, the water was the color of iron.",
            "“Then perhaps we should turn back.”",
            "Behind them, the bell rang again.",
        ],
        "proposal": [
            "When the ferry came, Qin was already waiting at the end of the pier.",
            "“Any word from North Peak?” he asked.",
            "The ferryman shook his head.",
            "Under the bridge the water was the color of iron.",
            "“Then perhaps we should turn back.”",
            "Behind them, the bell rang again.",
        ],
        "chinese": ["渡船来时，秦早已候在码头尽头。", "“北峰有消息么？”他问。", "船夫摇了摇头。",
                    "桥下，水色如铁。", "这回连灯都灭了。", "“那我们还是回去吧。”", "身后又响了一声钟。"],
        "separators": ["\ufeff  ", "\r\n\r\n", "\n", "\t\n ", "\n\n", "\n", "\r\n"],
        "windows": [dict(start=1, end=3, first=1, last=3, confidence="clear"),
                    dict(start=4, end=6, first=4, last=7, confidence="partial")],
        "flags": [dict(start=4, end=6, kind="coverage", message="A sentence may be missing.")],
        "gaps": [dict(first=5, last=5, after=4, english=["This time even the lamp had gone out."],
                      reason="Both readers found the missing detail.")],
        "checks": dict(coverage=True, supplement=True, audit=True, change=True),
    }


class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.data = {}
        self.policy = ""

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == "meta" and "http-equiv" in dict(attrs):
            self.policy = dict(attrs)["content"]

    def handle_data(self, data):
        if self.tags and self.tags[-1][0] in ("script", "style") and data.strip():
            tag, attrs = self.tags[-1]
            self.data[attrs.get("id", tag)] = data


class ReviewTests(unittest.TestCase):
    def test_inert_data_and_restrictive_policy(self):
        payload = sample()
        attack = '</script><img src="https://example.invalid/"> & @@style@@\u2028'
        payload["proposal"][0] = attack
        payload["flags"][0]["message"] = attack
        page = desk.render(payload)
        parser = Scripts()
        parser.feed(page)
        self.assertEqual(json.loads(parser.data["data"])["chapter"], payload)
        self.assertFalse(any(tag == "img" for tag, _ in parser.tags))
        self.assertEqual(sum(tag == "script" for tag, _ in parser.tags), 2)
        self.assertNotIn("<", parser.data["data"])
        self.assertIn("default-src 'none'", parser.policy)
        self.assertNotIn("unsafe-", parser.policy)
        for name in ("style", "script"):
            self.assertIn(desk._hash(parser.data[name]), parser.policy)
        for api in ("innerHTML", "localStorage", "fetch(", ".eval("):
            self.assertNotIn(api, parser.data["script"])

    def test_diff_preserves_spacing_and_spelling(self):
        for a, b in [("By way of the gate.", "At the gate."), ("A  B", "A\tB"), ("Won’t.", "Won't!"),
                     ("山雨", "雨山"), ("x " * 1001, "a " * 1001)]:
            diff = desk.diff(a, b)
            self.assertEqual(["".join(x if isinstance(x, str) else x[i] for x in diff)
                              for i in (0, 1)], [a, b])
        self.assertEqual(desk.diff("same", "same"), [])

    def test_bad_layout_or_gap(self):
        for field, value in (("separators", [" "] * 6), ("control", []), ("method", "A<script>"),
                             ("flags", [dict(start=0, end=1, message="x", kind="meaning")])):
            with self.assertRaises(ValueError):
                desk.render(dict(sample(), **{field: value}))
        bad = sample()
        bad["gaps"][0]["after"] = 7
        with self.assertRaises(ValueError):
            desk.render(bad)
        bad = sample()
        bad["windows"][1]["start"] = 3
        with self.assertRaises(ValueError):
            desk.render(bad)

    def test_private_atomic_export(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "review.html"
            desk.publish(path, sample())
            desk.publish(path, sample())
            self.assertFalse(path.stat().st_mode & 0o077)
            saved = path.read_bytes()
            with self.assertRaises(ValueError):
                desk.publish(path, dict(sample(), method="fourth"))
            self.assertEqual(saved, path.read_bytes())
            link = path.with_name("linked.html")
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                desk.publish(link, sample())
