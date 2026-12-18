"""Private page validation and synthetic browser fixtures for the repair companion."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import repairs_page
import desk
from protocol import digest
from test_desk import Scripts


def sample():
    data = dict(
        version=1,
        method="proofread",
        english=[
            "The rain had stopped when Yao and her elder brother reached the ferry.",
            "She folded up their ticket and put it into her brother’s palm.",
            "Her brother tied a bronze bell under the awning.",
            "The ferryman received the wrinkled ticket with a smile.",
            "The little bell sounded once.",
            "Yao looked back at the empty bank.",
        ],
        control=[
            "By the time Yao and her brother reached the ferry, the rain had stopped.",
            "She folded the ferry ticket and pressed it into her brother’s hand.",
            "Her brother tied a bronze bell under the awning.",
            "The ferryman smiled as he took the creased ticket.",
            "The iron bell gave a single chime.",
            "Yao looked back at the empty bank.",
        ],
        proposal=[
            "The rain stopped as Yao and her brother reached the ferry.",
            "She folded the letter and pressed it into her brother’s hand.",
            "Her brother tied a bronze bell under the awning.",
            "The ferryman smiled as he took the creased ticket.",
            "The iron bell gave a single chime.",
            "Yao looked back at the empty bank.",
        ],
        chinese=["雨停时，阿窈和哥哥到了渡口。", "她把船票折好，塞进哥哥手里。", "哥哥把铜铃系在船篷下。",
                 "起风了。", "船夫接过那张皱巴巴的票，笑了。", "铜铃响了一声。", "阿窈回望空荡荡的河岸。"],
        separators=["\ufeff  ", "\r\n\r\n", "\n\t", "\r ", "\n\n", "\r\n", " \n"],
        windows=[dict(start=1, end=3, first=1, last=3, confidence="clear"),
                 dict(start=4, end=6, first=4, last=7, confidence="partial")],
        flags=[dict(start=2, end=2, kind="continuity", message="Check what Yao hands her brother."),
               dict(start=4, end=6, kind="coverage", message="Check the wind before the bell sounds.")],
        gaps=[dict(first=4, last=4, after=3, english=["A wind rose."], reason="A line may be missing.")],
        checks=dict(coverage=True, supplement=True, change=True, audit=True),
    )
    fixes = [
        dict(number=2, origin="control", text=data["control"][1],
             reason="The folded paper is the ticket the ferryman takes a moment later.",
             connection="English 2 and 4 · Chinese 2 and 5"),
        dict(number=5, origin="patch", text="The bronze bell gave a single chime.",
             reason="The bell under the awning is still bronze when it rings.",
             connection="English 3 and 5 · Chinese 3 and 6"),
    ]
    return data, fixes


def choices(data):
    return dict(version=1, identity=digest(data), choices=["control", "english", None, "english", None, None],
                include=[True])


def parse(page):
    markup = Scripts()
    markup.feed(page)
    return markup, json.loads(markup.data["data"])


class RepairsPageTests(unittest.TestCase):
    def setUp(self):
        self.data, self.fixes = sample()

    def test_desk_identity_and_original_input_are_preserved(self):
        before = deepcopy((self.data, self.fixes))
        original_html = desk.render(self.data)
        _, original = parse(original_html)
        html = repairs_page.render(self.data, self.fixes)
        _, companion = parse(html)
        self.assertEqual((self.data, self.fixes), before)
        self.assertEqual(desk.render(self.data), original_html)
        self.assertEqual(html, repairs_page.render(*before))
        self.assertEqual(companion["chapter"], self.data)
        self.assertEqual(companion["identity"], original["identity"])
        self.assertEqual(companion["identity"], choices(self.data)["identity"])
        self.assertEqual(companion["fixes"], self.fixes)
        for fix, parts in zip(self.fixes, companion["changes"], strict=True):
            a, b = ["".join(part if isinstance(part, str) else part[i] for part in parts) for i in (0, 1)]
            self.assertEqual(a, self.data["proposal"][fix["number"] - 1])
            self.assertEqual(b, fix["text"])
        self.data["flags"][0]["message"] = "Different evidence"
        _, changed = parse(repairs_page.render(self.data, self.fixes))
        self.assertNotEqual(changed["identity"], original["identity"])

    def test_script_and_style_hashes_and_inert_text(self):
        attack = '</script><img src="x" onerror="broken()"><a href="//bad">go</a> & @@style@@ @@data@@'
        explanation = attack + "\u2028segment\u2029"
        self.data["english"][0] = attack
        self.data["chinese"][0] = explanation
        self.data["proposal"][4] = attack + " old"
        self.data["gaps"][0]["english"] = [attack]
        self.data["flags"][0]["message"] = explanation
        self.fixes[1].update(text=attack + " new", reason=explanation, connection=explanation)
        markup, packet = parse(repairs_page.render(self.data, self.fixes))
        self.assertEqual(packet["chapter"], self.data)
        self.assertEqual(packet["fixes"], self.fixes)
        for c in "<>&\u2028\u2029":
            self.assertNotIn(c, markup.data["data"])
        self.assertEqual(sum(tag == "script" for tag, _ in markup.tags), 2)
        for tag, attrs in markup.tags:
            self.assertNotIn(tag, ("img", "a", "iframe", "form", "object", "link"))
            self.assertFalse(any(name.startswith("on") or name in ("src", "href", "style") for name in attrs))
        for name in ("script", "style"):
            self.assertIn(desk._hash(markup.data[name]), markup.policy)
        self.assertIn("default-src 'none'", markup.policy)
        self.assertIn("connect-src 'none'", markup.policy)
        self.assertNotIn("unsafe-", markup.policy)
        for api in ("innerHTML", "outerHTML", "insertAdjacentHTML", "localStorage", "sessionStorage",
                    "indexedDB", "fetch(", "sendBeacon", "XMLHttpRequest", "document.cookie", "eval("):
            self.assertNotIn(api, markup.data["script"])
        self.assertNotIn("url(", markup.data["style"])

    def test_controls_and_empty_state(self):
        for fixes in (self.fixes, []):
            markup, payload = parse(repairs_page.render(self.data, fixes))
            self.assertEqual(payload["fixes"], fixes)
            self.assertEqual(len(payload["changes"]), len(fixes))
            ids = [a["id"] for _, a in markup.tags if "id" in a]
            self.assertEqual(len(set(ids)), len(ids))
            nodes = {a["id"]: a for _, a in markup.tags if "id" in a}
            for name in ("compare", "read", "empty", "heading", "connection", "reason", "proposal",
                         "repair", "chapter", "undo", "reset", "export", "load", "unload", "upload"):
                self.assertIn(name, nodes)
            self.assertEqual(nodes["apply"]["type"], "checkbox")
            self.assertEqual(nodes["apply"]["role"], "switch")
            self.assertNotIn("checked", nodes["apply"])
            self.assertEqual(nodes["apply"]["autocomplete"], "off")
            self.assertIn("disabled", nodes["undo"])
            self.assertIn("disabled", nodes["reset"])
            self.assertEqual(nodes["chinese"]["lang"], "zh")
            self.assertEqual(nodes["upload"]["type"], "file")

    def test_exact_fields_positions_origins_and_replacement(self):
        a, b = self.fixes
        for invalid in [
            None, (a,), [a, a], [b, a], [dict(a, number=0)], [dict(b, number=7)],
            [dict(b, number=True)], [dict(b, number=2.0)], [dict(a, score=1)],
            [{k: v for k, v in b.items() if k != "connection"}],
            [dict(b, origin="other")], [dict(a, text="Wrong alternative.")],
            [dict(b, text=self.data["proposal"][4])], [dict(b, text=["line"])],
            [dict(b, reason=None)], [dict(b, reason=" ")], [dict(b, connection="")],
            [dict(b, connection="\x00")], [dict(b, connection=[])],
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                repairs_page.render(self.data, invalid)

    def test_eight_changes_limit(self):
        data = self.data
        for key in ("english", "control", "proposal"):
            data[key].extend(["Next.", "Another.", "Last."])
        data["windows"][-1]["end"] = 9
        data["separators"].extend(["\n", "\r", ""])
        fixes = [dict(self.fixes[1], number=n, text=f"Alternative {n}.") for n in range(1, 10)]
        _, packet = parse(repairs_page.render(data, fixes[:8]))
        self.assertEqual(len(packet["fixes"]), 8)
        with self.assertRaises(ValueError):
            repairs_page.render(data, fixes)

    def test_layout_including_saved_roles_and_extra_paragraphs(self):
        for text in ("", " ", " left", "right ", "one\ntwo", "one\rtwo", "line\x00", "a\ufeffb",
                     "a\u2028b", "a\u2029b", "x\vY", "x\x85y", "x\ud800"):
            bad = [dict(self.fixes[1], text=text)]
            with self.subTest(fix=text), self.assertRaises(ValueError):
                repairs_page.render(self.data, bad)
        for name in ("english", "proposal", "control", "gaps"):
            data = deepcopy(self.data)
            lines = data[name] if name != "gaps" else data["gaps"][0]["english"]
            lines[0] = "Broken\nparagraph"
            with self.subTest(role=name), self.assertRaises(ValueError):
                repairs_page.render(data, [])
        for i, separator in ((1, ""), (1, "  "), (3, "\ufeff\n"), (0, "\ufeff\ufeff"), (1, "\v\n")):
            data = deepcopy(self.data)
            data["separators"][i] = separator
            with self.subTest(separator=separator), self.assertRaises(ValueError):
                repairs_page.render(data, [])
        for data in (dict(self.data, extra="unsafe"), dict(self.data, flags=[{}]),
                     dict(self.data, control=[]), dict(self.data, windows=self.data["windows"][:1])):
            with self.assertRaises(ValueError):
                repairs_page.render(data, [])

    def test_private_publish_and_exact_repeat(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        path = root / "private" / "repairs.html"
        repairs_page.publish(path, self.data, self.fixes)
        original = path.read_bytes()
        self.assertEqual(original, repairs_page.render(self.data, self.fixes).encode())
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
        with patch.object(repairs_page.reader, "publish", side_effect=AssertionError("unexpected write")):
            repairs_page.publish(path, self.data, self.fixes)
        with self.assertRaises(ValueError):
            repairs_page.publish(path, self.data, [])
        self.assertEqual(path.read_bytes(), original)
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            repairs_page.publish(path, self.data, self.fixes)
        path.chmod(0o600)
        (root / "hard.html").hardlink_to(path)
        with self.assertRaises(ValueError):
            repairs_page.publish(path, self.data, self.fixes)

    def test_links_public_directories_and_wrong_extensions(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        linked = root / "link"
        linked.symlink_to(root)
        file = root / "file.html"
        file.symlink_to(root / "missing.html")
        public = root / "public"
        public.mkdir()
        public.chmod(0o755)
        for dest in (linked / "page.html", file, public / "page.html", root / "copy.txt"):
            with self.subTest(path=dest.name), self.assertRaises(ValueError):
                repairs_page.publish(dest, self.data, self.fixes)
        self.assertFalse((root / "page.html").exists())
        self.assertFalse((root / "missing.html").exists())
        for name in ("repairs.html", "repairs.css"):
            (root / name).write_bytes((repairs_page.ROOT / name).read_bytes())
        (root / "repairs.js").symlink_to(repairs_page.ROOT / "repairs.js")
        with patch.object(repairs_page, "ROOT", root), self.assertRaises(ValueError):
            repairs_page.render(self.data, self.fixes)
