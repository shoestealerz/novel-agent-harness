"""Synthetic bilingual draws, private publication and complete ballot verification."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import panel
from edit import render
from protocol import compact, load, save
from test_desk import Scripts

# Invented passages. The final pair is the automatic identity control.
PASSAGES = [
    (["天还没亮，河面上已起了雾。", "“船来了吗？”阿梨问。", "老头指了指水边那盏灯。"],
     ["It was still dark, and mist was rising on the river.", "“Is the boat here?” Ali asked.",
      "The old man pointed to the light by the water."],
     ["Before dawn the river was already lost in mist.", "“Has the boat come?” asked Ali.",
      "The old man pointed at the lamp on the bank."]),
    (["桥下水色如铁。", "从前他只要站在这里喊一声，东岸就有人答应。如今喊破了嗓子，连只水鸟都不惊动。"],
     ["Under the bridge the water was the color of iron.",
      "Once, he’d only had to call from here and someone on the east bank would answer. "
      "Now he could shout himself hoarse without stirring so much as a water bird."],
     ["Beneath the bridge lay water the color of iron.",
      "There was a time when a single call from here would fetch an answer from the eastern bank. "
      "Now he could cry himself hoarse and not a bird on the river would stir."]),
    (["没人敢说他一定会回来。"], ["No one dared say he would be back for certain."],
     ["No one would venture to say that he was sure to return."]),
    (["灯灭了。", "远处又传来两声钟响。"], ["The lamp went out.", "In the distance the bell rang twice more."],
     ["The light went out.", "Two more strokes of the bell sounded in the distance."]),
    (["她没有回头。"], ["She didn’t look back."], ["She didn’t look back."]),
]


def sample(folder, *, identical=False):
    """Write private synthetic inputs under an empty temporary directory."""
    paths = {k: folder / k for k in ("cases", "chapters", "left", "right")}
    records = {k: [] for k in paths}
    for n, (chinese, a, b) in enumerate(PASSAGES, 1):
        book = dict(chapter=n, english=["hidden earlier", *a, "hidden later"],
                    chinese=["hidden context", *chinese, "hidden ending"])
        alignment = dict(confidence="clear", first=2, last=len(chinese) + 1,
                         first_cue=chinese[0], last_cue=chinese[-1], note="hidden alignment")
        case = dict(id=f"hidden-id-{n}", chapter=n, start=2, english=a, before=book["english"][:1],
                    after=book["english"][-1:], terms=[], zh_start=1, zh_focus=[2, len(chinese) + 1],
                    chinese=book["chinese"], alignment=alignment)
        records["cases"].append(case)
        records["chapters"].append(book)
        records["left"].append(dict(render(case, case, "hiddencontrol"), score="hidden score"))
        proposal = render(case, dict(english=a if identical else b), "hiddencandidate")
        records["right"].insert(0, dict(proposal, notes="hidden review"))
    argv = []
    for key, path in paths.items():
        save(path, records[key])
        argv.extend(["--" + key, str(path)])
    return panel.parser().parse_args([*argv, "--out", str(folder / "draw")])


def read_page(args):
    page = (args.out / "panel.html").read_text(encoding="utf-8")
    markup = Scripts()
    markup.feed(page)
    return page, markup, json.loads(markup.data["data"])


def answers(data):
    return dict(version=1, binding=data["binding"],
                votes=[dict(id=card["id"], prose="A", meaning="B") for card in data["cards"]])


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch("inference._exec", side_effect=AssertionError("unexpected inference")))
        self.args = sample(self.root)
        self.page = self.args.out / "panel.html"
        self.draw = self.args.out / "bindings.json"

    def test_private_draw_and_reuse(self):
        with patch.object(panel.secrets, "token_hex", return_value="a" * 64):
            first = panel.run(self.args, runner=lambda *args: self.fail("unexpected call"))
        self.assertEqual(first, dict(n=5, pairs=4, identical=1))
        page, _, data = read_page(self.args)
        private, = load(self.draw)
        self.assertNotIn("hidden", compact(data))
        for marker in ("hiddencontrol", "hiddencandidate", "hidden-id-", "hidden review", "hidden alignment"):
            self.assertNotIn(marker, page)
        self.assertNotIn(private["seed"], page)
        self.assertNotIn(private["inputs"], page)
        self.assertNotIn(str(self.root), page)
        self.assertNotIn(PASSAGES[-1][1][0], page)
        self.assertEqual(set(data), {"version", "binding", "cards"})
        self.assertEqual(data["binding"], private["binding"])
        ids = {card["id"] for card in data["cards"]}
        self.assertEqual(len(ids), 4)
        for card in data["cards"]:
            self.assertEqual(set(card), {"id", "a", "b", "chinese"})
            self.assertRegex(card["id"], "^[a-f0-9]{32}$")
            entry, = [v for v in private["keys"].values() if v["card_id"] == card["id"]]
            source, a, b = PASSAGES[entry["chapter"] - 1]
            self.assertEqual(card["chinese"], source)
            expected = (a, b) if entry["a"] == "left" else (b, a)
            self.assertEqual((card["a"], card["b"]), expected)
        for path in (self.args.out, self.page, self.draw):
            self.assertFalse(path.stat().st_mode & 0o077)
        snapshot = [(p.read_bytes(), p.stat().st_mtime_ns) for p in (self.draw, self.page)]
        with patch.object(panel.secrets, "token_hex", side_effect=AssertionError("redraw")):
            self.assertEqual(panel.run(self.args), first)
        self.assertEqual(snapshot, [(p.read_bytes(), p.stat().st_mtime_ns) for p in (self.draw, self.page)])

        self.args.out = self.root / "another"
        with patch.object(panel.secrets, "token_hex", return_value="b" * 64):
            panel.run(self.args)
        other = read_page(self.args)[2]
        self.assertNotEqual(data["binding"], other["binding"])
        self.assertTrue(ids.isdisjoint(c["id"] for c in other["cards"]))
        self.assertNotEqual([c["chinese"] for c in data["cards"]], [c["chinese"] for c in other["cards"]])
        self.args.ballot = self.root / "foreign"
        save(self.args.ballot, [answers(data)])
        with self.assertRaises(ValueError):
            panel.run(self.args)

    def test_human_counts_decode_both_orientations_and_explicit_skips(self):
        with patch.object(panel.secrets, "token_hex", return_value="a" * 64):
            panel.run(self.args)
        record, = load(self.draw)
        self.assertEqual({k["a"] for k in record["keys"].values()}, {"left", "right", None})
        ballot = answers(read_page(self.args)[2])
        for i, vote in enumerate(ballot["votes"]):
            card, = [k for k in record["keys"].values() if k["card_id"] == vote["id"]]
            left, right = ("A", "B") if card["a"] == "left" else ("B", "A")
            vote["prose"] = [left, left, "skip", "tie"][i]
            vote["meaning"] = [right, right, left, "skip"][i]
        self.args.ballot = self.root / "answers.json"
        save(self.args.ballot, [ballot])
        result = panel.run(self.args)
        self.assertEqual(result["prose"], dict(left=2, right=0, tie=1, skip=1, identical=1))
        self.assertEqual(result["meaning"], dict(left=1, right=2, tie=0, skip=1, identical=1))
        self.assertEqual({p.name for p in self.args.out.iterdir()}, {"panel.html", "bindings.json"})
        self.assertEqual(panel.run(self.args), result)

    def test_complete_coverage_and_exact_answer_schema(self):
        panel.run(self.args)
        original = answers(read_page(self.args)[2])
        for i, change in enumerate([
            lambda b: b.update(version=True), lambda b: b.update(binding="0" * 64),
            lambda b: b.update(notes="extra"), lambda b: b["votes"].pop(),
            lambda b: b["votes"].reverse(), lambda b: b["votes"].append(b["votes"][0]),
            lambda b: b["votes"][0].update(id=b["votes"][1]["id"]),
            lambda b: b["votes"][1].update(id="foreign"), lambda b: b["votes"][0].pop("prose"),
            lambda b: b["votes"][0].update(meaning=None), lambda b: b["votes"][0].update(prose=False),
            lambda b: b["votes"][0].update(prose="left"), lambda b: b["votes"][0].update(meaning=""),
            lambda b: b["votes"][0].update(note="extra"),
        ]):
            ballot = deepcopy(original)
            change(ballot)
            self.args.ballot = self.root / f"bad-{i}"
            save(self.args.ballot, [ballot])
            with self.subTest(i=i), self.assertRaises(ValueError):
                panel.run(self.args)
        self.args.ballot.write_text('{"version":1,' + compact(original)[1:])
        with self.assertRaises(ValueError):
            panel.run(self.args)

    def test_identical_pairs_require_no_human_decisions(self):
        self.args = sample(self.root / "same", identical=True)
        summary = panel.run(self.args)
        self.assertEqual(summary, dict(n=5, pairs=0, identical=5))
        data = read_page(self.args)[2]
        self.assertEqual(data["cards"], [])
        self.args.ballot = self.root / "empty.json"
        save(self.args.ballot, [answers(data)])
        result = panel.run(self.args)
        for axis in ("prose", "meaning"):
            self.assertEqual(result[axis], dict(left=0, right=0, tie=0, skip=0, identical=5))

    def test_unsafe_markup_is_inert_and_choices_start_empty(self):
        hostile = '</script><a href="unsafe">x</a> & @@data@@\u2028\u2029'
        html = panel._render([dict(id="a" * 32, a=[hostile], b=["Safe."], chinese=[hostile],
                                   notes="hidden notes")], "b" * 64)
        markup = Scripts()
        markup.feed(html)
        self.assertEqual(sum(tag == "script" for tag, _ in markup.tags), 2)
        self.assertNotIn("a", [tag for tag, _ in markup.tags])
        self.assertNotIn("hidden notes", html)
        for ch in "<>&\u2028\u2029":
            self.assertNotIn(ch, markup.data["data"])
        self.assertEqual(json.loads(markup.data["data"])["cards"][0]["chinese"], [hostile])
        self.assertIn("default-src 'none'", markup.policy)
        self.assertIn("connect-src 'none'", markup.policy)
        self.assertNotIn("unsafe-", markup.policy)
        for name in ("style", "script"):
            self.assertIn(panel._hash(markup.data[name]), markup.policy)
        for api in ("innerHTML", "outerHTML", "localStorage", "sessionStorage", "indexedDB",
                    "fetch(", "XMLHttpRequest", "sendBeacon", "document.cookie", "eval("):
            self.assertNotIn(api, markup.data["script"])
        radios = [a for _, a in markup.tags if a.get("type") == "radio"]
        self.assertEqual([r["value"] for r in radios], ["A", "B", "tie", "skip"])
        self.assertFalse(any("checked" in r for r in radios))
        elements = {attrs["id"]: attrs for _, attrs in markup.tags if "id" in attrs}
        self.assertIn("disabled", elements["continue"])
        self.assertIn("hidden", elements["source"])
        self.assertEqual(elements["chinese"]["lang"], "zh")

    def test_inputs_are_checked_before_publication(self):
        for path, change in [
            (self.args.cases, lambda r: r.append(r[0])),
            (self.args.cases, lambda r: r[0].update(start=True)),
            (self.args.chapters, lambda r: r[0]["chinese"].reverse()),
            (self.args.chapters, lambda r: r[0].update(english=["Other context", *r[0]["english"][1:]])),
            (self.args.chapters, lambda r: r.append(r[0])),
            (self.args.left, lambda r: r.pop()),
            (self.args.left, lambda r: r[0].update(changed=False)),
            (self.args.left, lambda r: r[0].update(status="review")),
            (self.args.right, lambda r: r[1].update(id="foreign")),
            (self.args.right, lambda r: r[0].update(method="mixed")),
            (self.args.right, lambda r: r[1].update(input="wrong")),
            (self.args.right, lambda r: r[1]["english"].append("Extra paragraph.")),
            (self.args.right, lambda r: [p.update(method="hiddencontrol") for p in r]),
        ]:
            original = path.read_bytes()
            rows = load(path)
            change(rows)
            path.write_text("".join(compact(r) + "\n" for r in rows))
            with self.subTest(file=path.name, line=change.__code__.co_firstlineno), self.assertRaises(ValueError):
                panel.run(self.args)
            self.assertFalse(self.args.out.exists())
            path.write_bytes(original)

    def test_changed_edition_or_partial_run_cannot_replace_an_existing_draw(self):
        panel.run(self.args)
        original = self.page.read_bytes()
        for path in (self.args.right, self.args.chapters, self.page, self.draw):
            raw = path.read_bytes()
            if path == self.page:
                path.write_bytes(raw + b" ")
            else:
                rows = load(path)
                rows[0]["extra"] = "hidden field"
                path.write_text("".join(compact(r) + "\n" for r in rows))
            changed = path.read_bytes()
            with self.subTest(file=path.name), self.assertRaises(ValueError):
                panel.run(self.args)
            self.assertEqual(path.read_bytes(), changed)
            path.write_bytes(raw)
        self.draw.unlink()
        with self.assertRaises(ValueError):
            panel.run(self.args)
        self.assertFalse(self.draw.exists())
        self.assertEqual(self.page.read_bytes(), original)

    def test_strict_local_files_and_no_new_draw_in_score_mode(self):
        self.args.ballot = self.root / "ballot"
        save(self.args.ballot, [dict(version=1, binding="unknown", votes=[])])
        with self.assertRaises(ValueError):
            panel.run(self.args)
        self.assertFalse(self.args.out.exists())
        self.args.ballot.unlink()
        self.args.ballot = None
        panel.run(self.args)
        self.args.ballot = self.root / "ballot"
        save(self.args.ballot, [answers(read_page(self.args)[2])])
        for path in (self.args.chapters, self.args.out, self.page, self.draw, self.args.ballot):
            backup = path.rename(self.root / "backup")
            path.symlink_to(backup)
            with self.assertRaises(ValueError):
                panel.run(self.args)
            path.unlink()
            backup.rename(path)
        self.args.ballot.chmod(0o644)
        with self.assertRaises(ValueError):
            panel.run(self.args)

    def test_cli_prints_counts_and_sanitizes_failures(self):
        cmd = [sys.executable, "-B", str(panel.ROOT / "panel.py")]
        for name in ("cases", "chapters", "left", "right", "out"):
            cmd.extend(["--" + name, str(getattr(self.args, name))])
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), dict(n=5, pairs=4, identical=1))
        ballot = self.root / "private-output"
        save(ballot, [answers(read_page(self.args)[2])])
        cmd.extend(["--ballot", str(ballot)])
        counted = subprocess.run(cmd, capture_output=True, text=True, check=True)
        self.assertEqual(sum(json.loads(counted.stdout)["meaning"].values()), 5)
        ballot.write_text("hidden invalid response")
        invalid = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(invalid.returncode, 2)
        for response in (result, counted, invalid):
            self.assertNotIn(str(self.root), response.stdout + response.stderr)
            self.assertNotIn("hidden", response.stdout + response.stderr)
            self.assertNotIn(PASSAGES[0][1][0], response.stdout + response.stderr)
