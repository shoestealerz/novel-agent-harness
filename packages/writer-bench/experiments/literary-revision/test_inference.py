"""Exercise the subprocess boundary with synthetic CLI events and no network."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from inference import InferenceError, run_model


SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["choices", "count", "ok"],
    "properties": {
        "choices": {"type": "array", "minItems": 1, "maxItems": 2,
                    "items": {"type": "string", "enum": ["A", "B"]}},
        "count": {"type": "integer", "minimum": 1},
        "ok": {"type": "boolean"},
    },
}
ANSWER = {"choices": ["B"], "count": 1, "ok": True}
USAGE = {"input_tokens": 10, "cached_input_tokens": 4, "output_tokens": 8, "reasoning_output_tokens": 3}

# Use a real executable and pipes, including argv/stdin/environment isolation checks.
CLI = '''
import json, os, sys, time
from pathlib import Path

base = Path(__file__).parent
with (base / "calls").open("a") as log:
    log.write("x")
argv = sys.argv[1:]
assert argv[0] == "exec" and argv[-1] == "-"
assert {"--ephemeral", "--ignore-user-config", "--skip-git-repo-check", "--json"} <= set(argv)
assert argv[argv.index("-s") + 1] == "read-only"
assert argv[argv.index("-m") + 1] == "test-model"
assert 'model_reasoning_effort="high"' in argv
assert not any("private" in arg for arg in argv)
assert not os.getenv("OPENAI_API_KEY")
assert list(Path.cwd().iterdir()) == [Path.cwd() / "schema.json"]
assert json.loads(Path(argv[argv.index("--output-schema") + 1]).read_bytes()) == SCHEMA
assert sys.stdin.buffer.read() == "private 文字".encode()
print("private stderr", file=sys.stderr)
if WAIT:
    time.sleep(10)
print(OUTPUT)
sys.exit(CODE)
'''


class InferenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.out = self.base / "call"
        self.receipt = self.out / "receipt.json"
        self.cli = self.base / "codex-test"
        self.enterContext(patch.dict(os.environ, LITERARY_CODEX_BIN=str(self.cli), OPENAI_API_KEY="private"))
        self.start = [{"type": "thread.started"}, {"type": "turn.started"}]
        self.reply = {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(ANSWER)}}
        self.end = {"type": "turn.completed", "usage": USAGE}
        self.configure([*self.start, self.reply, self.end])

    def configure(self, events, *, code=0, wait=False):
        raw = "\n".join(json.dumps(e) for e in events)
        self.cli.write_text(
            f"#!{sys.executable}\nSCHEMA={SCHEMA!r}\nOUTPUT={raw!r}\nCODE={code}\nWAIT={wait}\n" + CLI,
            encoding="utf-8",
        )
        self.cli.chmod(0o700)

    def call(self, **kwargs):
        args = dict(prompt="private 文字", schema=SCHEMA, out=self.out, model="test-model", effort="high")
        return run_model(**{**args, **kwargs})

    def test_concurrent_calls_share_one_private_receipt(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: self.call(), range(6)))
        self.assertEqual([r["cached"] for r in results].count(False), 1)
        self.assertEqual((self.base / "calls").read_text(), "x")
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.receipt.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("private", self.receipt.read_text())
        self.cli.unlink()
        cached = self.call()
        self.assertEqual(cached, dict(answer=ANSWER, usage=USAGE, seconds=results[0]["seconds"], cached=True))
        self.assertTrue(all(dict(r, cached=True) == cached for r in results))

    def test_changed_request_and_corrupt_receipts_fail_closed(self):
        self.call()
        for change in [dict(prompt="other"), dict(model="new"), dict(effort="low"),
                       dict(schema={**SCHEMA, "title": "changed"})]:
            with self.assertRaisesRegex(InferenceError, "mismatch"):
                self.call(**change)
        record = json.loads(self.receipt.read_bytes())
        for mutation in [dict(answer={**ANSWER, "count": 3}), dict(usage={**USAGE, "input_tokens": 99}),
                         dict(status="running"), dict(seconds=-1)]:
            self.receipt.write_text(json.dumps({**record, **mutation}))
            with self.assertRaisesRegex(InferenceError, "mismatch"):
                self.call()
        self.receipt.write_text("{")
        with self.assertRaises(InferenceError):
            self.call()
        self.assertEqual((self.base / "calls").read_text(), "x")

    def test_refuse_unsafe_storage_and_schema_before_launch(self):
        self.out.mkdir()
        self.out.chmod(0o755)
        with self.assertRaises(InferenceError):
            self.call()
        self.out.chmod(0o700)
        with self.assertRaises(InferenceError):
            self.call(schema={**SCHEMA, "oneOf": []})
        self.receipt.symlink_to(self.cli)
        with self.assertRaises(InferenceError):
            self.call()
        self.assertFalse((self.base / "calls").exists())

    def test_reject_tools_incomplete_turns_and_unknown_events(self):
        for i, sequence in enumerate([
            [{"type": "item.started", "item": {"type": "command_execution"}}, self.reply, self.end],
            [{"type": "item.completed", "item": {"type": "mcp_tool_call"}}, self.reply, self.end],
            [{"type": "error", "message": "private"}, self.reply, self.end],
            [self.reply, self.reply, self.end], [self.reply], [self.end],
            [self.reply, {**self.end, "usage": None}],
            [self.reply, {**self.end, "usage": {**USAGE, "output_tokens": True}}],
            [self.reply, self.end, {"type": "error"}],
        ]):
            with self.subTest(i=i):
                self.configure([*self.start, *sequence])
                out = self.out / str(i)
                with self.assertRaises(InferenceError) as ctx:
                    self.call(out=out)
                self.assertNotIn("private", str(ctx.exception))
                self.assertNotIn("private", (out / "receipt.json").read_text())

    def test_strict_json_and_schema(self):
        invalid = [dict(choices=[]), dict(choices=["A"] * 3), dict(choices=["C"]), dict(count=True),
                   dict(ok=1), dict(extra=3), dict(count=-1)]
        for i, raw in enumerate(["{", "{}", "null", '{"ok":true,"ok":true,"count":1,"choices":["A"]}',
                                 *(json.dumps({**ANSWER, **change}) for change in invalid)]):
            with self.subTest(i=i):
                item = {**self.reply["item"], "text": raw}
                self.configure([*self.start, {**self.reply, "item": item}, self.end])
                with self.assertRaises(InferenceError):
                    self.call(out=self.out / str(i))
                record = json.loads((self.out / str(i) / "receipt.json").read_bytes())
                self.assertEqual(record["usage"], USAGE)
                self.assertEqual(record["status"], "failed")
                self.assertNotIn("answer", record)

    def test_nonzero_exit_and_timeout_never_retried(self):
        self.configure([*self.start, self.reply, self.end], code=2)
        with self.assertRaisesRegex(InferenceError, "exit 2"):
            self.call()
        with self.assertRaisesRegex(InferenceError, "failed call"):
            self.call()
        self.assertEqual((self.base / "calls").read_text(), "x")
        self.configure([], wait=True)
        with self.assertRaisesRegex(InferenceError, "timeout"):
            self.call(out=self.base / "retry", timeout=0.2)
        with self.assertRaisesRegex(InferenceError, "failed call"):
            self.call(out=self.base / "retry")


if __name__ == "__main__":
    unittest.main()
