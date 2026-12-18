"""Each finalist must produce a safe, replayable chapter from the same prior intake."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import bootstrap
import council
import desk
import proofread
import reprise
import revise_chapter
import test_pipeline as stages
import test_revise_chapter as chapter
import witness
from protocol import compact, load


def transcript(args, prompt, schema, timeout):
    """No subprocess. Exercise the shared CLI event decoder and all subsequent checks."""
    prompts = {
        reprise.PROMPT: "reprise/restore",
        proofread.EDIT: "proofread/edit",
        proofread.CHECK: "proofread/check",
        witness.READ: "witness/read",
        witness.CHECK: "witness/check",
        council.ENGLISH: "council/forward",
        council.SOURCE: "council/check",
    }
    stage = next((name for instruction, name in prompts.items() if prompt.startswith(instruction.rstrip())), None)
    if stage is None:
        answer = chapter.reply(prompt, json.loads(schema))
    else:
        field, = json.loads(schema)["properties"]
        cards = json.loads(prompt.rsplit("\n", 1)[-1])
        answer = {field: []}
        for card in cards:
            if stage == "council/forward":
                result = dict(id=card["id"], ranks=[dict(id=r["id"], rank=1 if r["english"][0] == stages.SECOND else 2)
                                                    for r in card["readings"]])
            else:
                result = stages.reply(stage, card)
            answer[field].append(result)
    events = [{"type": "thread.started"}, {"type": "turn.started"},
              {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
              {"type": "turn.completed", "usage": chapter.USAGE}]
    return "\n".join(map(compact, events)).encode(), 0


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.root / "private"
        self.files = []
        for flag, content in [
            ("input", chapter.RAW), ("source", "\n".join(chapter.SOURCE).encode()),
            ("previous-input", b"A day earlier."), ("previous-source", "前一日。".encode()),
        ]:
            path = self.root / ("hidden-" + flag)
            path.write_bytes(content)
            self.files.extend(["--" + flag, str(path)])
        self.files.extend(["--out", str(self.out), "--audit", "--coverage"])
        self.log = self.enterContext(redirect_stdout(StringIO()))

    def test_shared_incumbent_and_finalist_proofs(self):
        with patch("inference._exec", transcript):
            for method in ("reprise", "council", "proofread"):
                args = revise_chapter.parser().parse_args([*self.files, "--method", method])
                result = revise_chapter.process(args)
                self.assertEqual(result["proposed"], 1)
                self.assertEqual(result["omitted"], 1)
                self.assertGreater(result["new_calls"], 0)
                proof = (self.out / result["proof"]).read_bytes()
                self.assertEqual(proof, chapter.RAW.replace(chapter.ORIGINAL.encode(), stages.SECOND.encode()))
                html = (self.out / result["review"]).read_text()
                self.assertIn(chapter.EXTRA, html)
                self.assertNotIn("hidden-", html)
                self.assertNotIn(chapter.EXTRA.encode(), proof)
                self.assertEqual(load(self.out / "cases.jsonl")[0]["chapter"], 2)
                self.assertEqual(load(self.out / "fourth/proposals.jsonl")[0]["english"][0], chapter.ORIGINAL)
        self.assertNotIn("hidden-", self.log.getvalue())
        self.assertEqual(len(list((self.out / "exports").glob("*/review.html"))), 3)
        # Existing publications and shared stages must remain stable as other recipes are added.
        files = {p: p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        with patch("inference._exec", side_effect=AssertionError("unexpected remote request")):
            for method in ("council", "reprise", "proofread"):
                args = revise_chapter.parser().parse_args([*self.files, "--method", method, "--offline"])
                replay = revise_chapter.process(args)
                self.assertEqual(replay["new_calls"], 0)
        self.assertEqual(files, {p: p.read_bytes() for p in self.out.rglob("*") if p.is_file()})

    def test_offline_cli_and_missing_export_dependency(self):
        args = revise_chapter.parser().parse_args([*self.files, "--method", "proofread"])
        with patch("inference._exec", transcript):
            result = revise_chapter.process(args)
        cli = [sys.executable, "-B", str(desk.ROOT / "revise_chapter.py"), *self.files,
               "--method", "proofread", "--offline"]
        ok = subprocess.run(cli, capture_output=True)
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(json.loads(ok.stdout.splitlines()[-1])["new_calls"], 0)
        page = self.out / result["review"]
        before = page.read_bytes()
        (self.out / "proofread/edit/calls/0000/receipt.json").unlink()
        bad = subprocess.run(cli, capture_output=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(page.read_bytes(), before)
        for needle in ("hidden-", str(self.root), stages.SECOND, chapter.EXTRA):
            self.assertNotIn(needle.encode(), bad.stderr + bad.stdout + ok.stdout + ok.stderr)
