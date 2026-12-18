"""Compare synthetic proposals and replay the two-stage audit without inference."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import change_audit
from edit import render
from protocol import digest, load, save


def example(n):
    case = dict(
        id=f"hidden-id-{n}", chapter=n, start=3, before=["Waiting."], after=["Later."],
        english=["Lin may return.", "He was a marquis.", "Two fathoms."],
        chinese=["候。", "林或归。", "他是侯爵。", "水深两丈。", "随后。"],
        zh_start=2, zh_focus=[3, 5], alignment={"confidence": "clear", "note": "hidden-note"}, terms=[],
    )
    chapter = dict(chapter=n, chinese=["先前。", *case["chinese"], "天晚了。"],
                   english=["hidden-neighbor", "Waiting.", *case["english"], "Later.", "Night."])
    original = ["Lin might return.", "He was a duke.", "Three fathoms."]
    revision = ["Lin will return.", "He was a marquis.", "Three fathoms."]
    if n == 2:
        revision = original
    if n == 3:
        revision = case["english"]
    left = dict(render(case, {"english": original}, "incumbent"), withheld=["hidden-prior"])
    right = dict(render(case, {"english": revision}, "candidate"), notes=["hidden-diagnosis"])
    return case, chapter, left, right


class ChangeAuditTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.args = SimpleNamespace(
            cases=root / "cases", chapters=root / "chapters", left=root / "left", right=root / "right",
            out=root / "trial", batch=None, workers=1, retry_failed=0, model="synthetic", effort="high",
        )
        self.cases, self.chapters, self.left, self.right = map(list, zip(*(example(i) for i in (1, 2, 3))))
        save(self.args.cases, self.cases)
        save(self.args.chapters, self.chapters)
        save(self.args.left, self.left[::-1])
        save(self.args.right, self.right)
        self.calls = []
        self.omit = None

    def reply(self, prompt, schema, out, **kwargs):
        cache = out / "synthetic.json"
        request = digest([prompt, schema, kwargs])
        if cache.exists():
            previous, = load(cache)
            self.assertEqual(previous["request"], request)
            return dict(previous["response"], cached=True)
        stage = out.parent.parent.name
        cards = json.loads(prompt.rsplit("\n", 1)[-1])
        self.calls.append((stage, cards))
        self.assertNotIn("hidden-", prompt)
        self.assertNotIn("incumbent", prompt)
        self.assertNotIn("candidate", prompt)
        replies = []
        for card in reversed(cards):
            if stage == "screen":
                uncertain = card["revision"][0] == "Lin may return."
                issues = [] if uncertain else [
                    dict(kind="introduced", severity="material", category="modality",
                         zh="或归", en="will", note="hidden-screen-claim"),
                    dict(kind="repaired", severity="critical", category="rank",
                         zh="侯爵", en="duke", note="hidden-screen-claim"),
                    dict(kind="pre_existing", severity="material", category="other",
                         zh="两丈", en="Three", note="hidden-screen-claim"),
                ]
                replies.append(dict(id=card["id"], status="uncertain" if uncertain else "complete",
                                    note="hidden-status", issues=issues))
            else:
                word = "will" if card["cue"] == "或归" else "duke"
                side = next(k for k in ("A", "B") if word in " ".join(card[k]))
                replies.append(dict(id=card["id"], faulty=side, severity="material", zh=card["cue"],
                                    en=word, note="hidden-verification"))
        answer = dict(reviews=[] if stage == self.omit else replies)
        response = dict(answer=answer, seconds=1, usage=dict(input_tokens=2, cached_input_tokens=0,
                                                              output_tokens=1, reasoning_output_tokens=0))
        save(cache, [dict(request=request, response=response)])
        return dict(response, cached=False)

    def test_rebased_complete_sample_chapter_context_and_private_replay(self):
        rows, summary = change_audit.run(self.args, self.reply)
        self.assertEqual([row["status"] for row in rows], ["complete", "identical", "unresolved"])
        self.assertEqual((summary["passages"], summary["changed"], summary["identical"]), (3, 2, 1))
        self.assertEqual(summary["changed_paragraphs"], 5)
        self.assertEqual(summary["confirmed_material_introduced"], 1)
        self.assertEqual(summary["confirmed_material_repaired"], 1)
        self.assertEqual(summary["pre_existing"]["material"], 1)
        self.assertEqual(summary["unresolved"], 1)
        self.assertEqual([stage for stage, _ in self.calls], ["screen", "screen", "verify", "verify"])
        for i, (_, cards) in enumerate(self.calls):
            card, = cards
            self.assertEqual(card["zh_before"], ["先前。", "候。"])
            self.assertEqual(card["zh_focus"], ["林或归。", "他是侯爵。", "水深两丈。"])
            self.assertEqual(card["zh_after"], ["随后。", "天晚了。"])
            self.assertEqual((card["before"], card["after"]), (["Waiting."], ["Later."]))
            if i < 2:
                self.assertEqual(card["original"], self.left[0]["english"])
        root = self.args.out
        self.assertEqual(rows, load(root / "audit.jsonl"))
        self.assertEqual([summary], load(root / "summary.json"))
        rebased = load(root / "cases.jsonl")
        proposals = load(root / "proposals.jsonl")
        bindings = load(root / "bindings.jsonl")
        for i, row in enumerate(rows):
            self.assertEqual(bindings[i]["left"], digest(self.left[i]))
            self.assertEqual(bindings[i]["right"], digest(self.right[i]))
            self.assertEqual(bindings[i]["chapter"], digest(self.chapters[i]))
            self.assertEqual(row["input"], digest(rebased[i]))
            self.assertEqual(row["proposal"], digest(proposals[i]))
            self.assertEqual(proposals[i]["english"], self.right[i]["english"])
        self.assertEqual([r["status"] for r in proposals], ["edited", "unchanged", "edited"])
        self.assertNotIn("hidden-", self.log.getvalue() + json.dumps(summary))
        self.calls.clear()
        self.assertEqual(change_audit.run(self.args, self.reply), (rows, summary))
        self.assertFalse(self.calls)
        self.args.left, self.args.right = self.args.right, self.args.left
        with self.assertRaises(ValueError):
            change_audit.run(self.args, self.reply)
        self.assertFalse(self.calls)

    def test_local_focus_and_context_are_preserved(self):
        self.args.chapters = None
        change_audit.run(self.args, self.reply)
        self.assertEqual(len(self.calls[0][1]), 2)
        for _, cards in self.calls:
            for card in cards:
                self.assertEqual((card["zh_before"], card["zh_after"]), (["候。"], ["随后。"]))
        for case in load(self.args.out / "cases.jsonl"):
            self.assertEqual((case["zh_start"], case["zh_focus"]), (2, [3, 5]))

    def test_all_identical_skips_both_stages(self):
        self.args.right = self.args.left
        rows, summary = change_audit.run(self.args, self.reply)
        self.assertEqual((summary["passages"], summary["identical"], summary["checks"]), (3, 3, 0))
        self.assertTrue(all(r["status"] == "identical" and not r["issues"] for r in rows))
        self.assertFalse(self.calls)
        for name in ("screen", "verify"):
            self.assertFalse((self.args.out / name).exists())

    def test_inconsistent_source_or_proposal_stops_before_calls(self):
        for change in (dict(english=["wrong"]), dict(chinese=["wrong"]), dict(chapter=3)):
            chapters = [self.chapters[0], self.chapters[1] | change, self.chapters[2]]
            with self.subTest(change), self.assertRaises(ValueError):
                change_audit.rebase(self.cases, self.left, self.right, chapters)
        for patch in (dict(input="stale"), dict(status="invalid"), dict(changed=9), dict(method="other")):
            right = [self.right[0] | patch, *self.right[1:]]
            with self.subTest(patch), self.assertRaises(ValueError):
                change_audit.rebase(self.cases, self.left, right)
        with self.assertRaises(ValueError):
            change_audit.rebase(self.cases, self.left[:-1], self.right)
        self.assertFalse(self.calls)

    def test_missing_response_aborts_final_audit(self):
        for stage in ("screen", "verify"):
            self.args.out = self.args.out.with_name(f"failure-{stage}")
            self.omit = stage
            with self.subTest(stage), self.assertRaises(ValueError):
                change_audit.run(self.args, self.reply)
            self.assertTrue((self.args.out / stage / "usage.json").exists())
            self.assertFalse((self.args.out / "audit.jsonl").exists())
