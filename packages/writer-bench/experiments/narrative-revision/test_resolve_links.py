"""Exercise both endpoint decisions and the exact repair comparison with invented text."""
from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import resolve_links as resolve
from protocol import compact
import reference_audit as audit
import reference_choice as choice
import reference_patch as edit


BOOK = dict(english=["She cut the white thread.", "A bell rang.", "Red thread fell in two."],
            chinese=["她剪断红线。", "钟声响起。", "红线断成两截。"],
            control=["She cut the red thread.", "A bell rang.", "Red thread fell in two."], previous=None)
FIRST = dict(en=1, zh=1, previous=False, english="white thread", chinese="红线")
SECOND = dict(en=3, zh=3, previous=False, english="Red thread", chinese="红线")
MID = dict(en=2, zh=2, previous=False, english="bell", chinese="钟声")
USAGE = dict(input_tokens=12, output_tokens=4, reasoning_output_tokens=2, cached_input_tokens=0)


class Resolving(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.report = self.root / "report"
        self.report.mkdir(mode=0o700)
        self.book = deepcopy(BOOK)
        self.case = "other"
        self.pairs = [(FIRST, SECOND)]
        self.calls = []
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch("inference._exec", side_effect=self.transcript))

    def args(self, **extra):
        settings = dict(report=self.report, out=self.root / "fix", workers=1, model="gpt-6.3-astra",
                        effort="xhigh", retry_failed=0, offline=False)
        return Namespace(**{**settings, **extra})

    def setup_report(self):
        rows, _ = audit.run(self.book, self.args(out=self.report / "audit"))
        targets = sorted({n for r in rows for n in r["targets"]})
        choice.run(self.book, self.args(out=self.report / "alternatives", targets=targets))
        self.calls.clear()

    def transcript(self, args, prompt, schema, timeout):
        data = json.loads(prompt.rsplit("\n", 1)[-1])
        if prompt.startswith(audit.SCAN):
            self.calls.append("scan")
            answer = dict(id=data["id"], complete=True, pairs=[dict(first=a, second=b, suspect="second",
                           reason="The description conflicts.") for a, b in self.pairs])
        elif prompt.startswith(audit.VERIFY):
            self.calls.append("verify")
            answer = dict(id=data["id"], first=data["first"], second=data["second"],
                          linked="yes", broken="yes", fault="first" if self.case == "initial" else "second",
                          reason="The thread changes colour.")
        elif prompt.startswith(edit.PROMPT):
            self.calls.append("edit")
            self.assertNotIn("control", data)
            self.assertNotIn("fault", data)
            answer = dict(id=data["id"], choice="first", number=1, first_cue="红线", second_cue="红线",
                          before="white", after="red", reason="Keep the thread colour.")
        else:
            self.assertTrue(prompt.startswith(choice.PROMPT))
            self.calls.append("compare")
            target = dict(FIRST, english="red thread")
            link = MID if self.case == "other_link" or self.case == "mixed" and len(self.calls) == 1 else SECOND
            answer = dict(id=data["id"], choice="A" if "red thread" in data["A"] else "B",
                          finding="repair", target=target, link=link, meaning_ok=True, english_ok=True,
                          reason="The same colour returns.")
        stream = [{"type": "thread.started"}, {"type": "turn.started"},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
                  {"type": "turn.completed", "usage": USAGE}]
        return "\n".join(map(compact, stream)).encode(), 0

    def test_finds_earlier_change_without_new_edit(self):
        self.setup_report()
        fixes, counts = resolve.run(self.book, self.args())
        self.assertEqual(self.calls, ["compare", "compare"])
        self.assertEqual(counts["extra_control"], 1)
        self.assertEqual(fixes[0]["number"], 1)
        self.assertEqual(fixes[0]["text"], BOOK["control"][0])
        self.assertEqual(self.book, BOOK)

    def test_known_verified_alternative_is_not_judged_again(self):
        self.case = "initial"
        self.setup_report()
        fixes, counts = resolve.run(self.book, self.args())
        self.assertEqual(self.calls, [])
        self.assertEqual(counts["initial_control"], 1)
        self.assertEqual(fixes[0]["origin"], "control")

    def test_new_patch_replayed_without_writes(self):
        self.book["control"] = self.book["english"].copy()
        self.setup_report()
        fixes, counts = resolve.run(self.book, self.args())
        self.assertEqual(self.calls, ["edit", "compare", "compare"])
        self.assertEqual(counts["patch"], 1)
        self.assertEqual(fixes[0]["text"], BOOK["control"][0])
        self.assertEqual(fixes[0]["origin"], "patch")
        paths = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.calls.clear()
        for offline in (True, False):
            self.assertEqual(resolve.run(self.book, self.args(offline=offline)), (fixes, counts))
            self.assertEqual(paths, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        self.assertFalse(self.calls)

    def test_both_orders_must_cite_the_known_link(self):
        self.case = "mixed"
        self.setup_report()
        fixes, counts = resolve.run(self.book, self.args())
        self.assertFalse(fixes)
        self.assertEqual(counts["duplicate"], 1)
        self.assertEqual(self.calls, ["compare", "compare", "edit"])

    def test_no_suggestion_on_different_link_even_for_fresh_phrase(self):
        self.book["control"] = self.book["english"].copy()
        self.case = "other_link"
        self.setup_report()
        fixes, counts = resolve.run(self.book, self.args())
        self.assertFalse(fixes)
        self.assertEqual(counts["unverified"], 1)

    def test_previous_chapter_cannot_be_a_current_target(self):
        a = dict(FIRST, previous=True)
        self.assertEqual(resolve._eligible(dict(first=a, second=SECOND)), [3])
        answer = dict(target=SECOND, link=FIRST)
        self.assertFalse(resolve._matches(dict(first=a, second=SECOND), 3, answer))
        self.assertTrue(resolve._matches(dict(first=a, second=SECOND), 3, dict(answer, link=a)))

    def test_preserve_overlapping_and_empty_findings(self):
        self.pairs.append((MID, SECOND))
        self.setup_report()
        result, counts = resolve.run(self.book, self.args())
        self.assertEqual((result, counts["overlap"]), ([], 2))
        self.assertNotIn("edit", self.calls)

    def test_empty_scan(self):
        self.pairs.clear()
        self.setup_report()
        self.assertEqual(resolve.run(self.book, self.args())[0], [])
        self.assertEqual(resolve.run(self.book, self.args(offline=True))[0], [])
        self.assertFalse(self.calls)

    def test_reject_damaged_inputs_and_replay(self):
        self.setup_report()
        self.assertRaises(ValueError, resolve.run, self.book, self.args(out=self.report / "nested"))
        self.assertRaises(ValueError, resolve.run, self.book, self.args(offline=True))
        self.assertRaises(ValueError, resolve.run, dict(self.book, previous=BOOK), self.args())
        self.assertFalse(self.calls)
        resolve.run(self.book, self.args())
        self.calls.clear()
        for name in ("report/audit/findings.jsonl", "fix/opposite/compare/calls/0000/receipt.json",
                     "fix/decisions.jsonl", "fix/summary.json", "fix/seal.json"):
            p = self.root / name
            original = p.read_bytes()
            p.write_bytes(b"{}")
            self.assertRaises(ValueError, resolve.run, self.book, self.args())
            p.write_bytes(original)
        self.assertFalse(self.calls)
