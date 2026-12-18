"""Run every registered recipe with synthetic responses behind the frozen runner."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pipeline
import baseline
import edit
import folio
from inference import InferenceError, run_model
from protocol import compact, digest, load, save
from test_workshop import example


CONTROL = ["original", "direct", "line", "refine", "repeat", "third", "fourth"]
RECIPES = {
    "fourth": [], "folio": ["folio"], "temper": ["temper"],
    "reprise": ["folio", "reprise"], "witness": ["folio", "witness"],
    "sift": ["folio", "reprise", "sift"],
    "council": ["folio", "reprise", "witness", "council"],
    "proofread": ["folio", "reprise", "proofread"],
    "inflect": ["folio", "witness", "reprise", "inflect"],
}
FIRST = "He pushed the Blue Gate open."
SECOND = "He pushed open the Blue Gate."
USAGE = dict(input_tokens=6, cached_input_tokens=2, output_tokens=2, reasoning_output_tokens=1)


def reply(stage, card):
    item = {"id": card["id"]}
    if stage == "direct":
        return dict(item, english=card["english"])
    if stage in ("refine", "repeat", "third", "fourth"):
        return dict(item, spans=[])
    if stage in ("folio/chapter", "reprise/restore"):
        text = FIRST if stage == "folio/chapter" else SECOND
        return dict(item, corrections=[dict(number=1, cue="推开", replacement=text)])
    if stage == "witness/read":
        sides = {key: dict(quote="pushed", reading="推开") if "pushed" in card["passage"][0][key]
                 else dict(quote="opened", reading="打开") for key in ("a", "b")}
        return dict(item, contrasts=[dict(number=1, **sides)])
    if stage == "witness/check":
        return dict(item, findings=[dict(id=c["id"], verdict="keep", detail="The motion is already present.", cue="")
                                    for c in card["contrasts"]], corrections=[])
    if stage == "proofread/edit":
        return dict(item, spans=[dict(number=1, before="pushed open", after="forced open")])
    if stage == "proofread/check":
        return dict(item, decisions=[dict(id=p["id"], number=p["number"], accept=False, cue="")
                                     for p in card["proposals"]])
    if stage.startswith("sift/"):
        if stage == "sift/check":
            selected = [dict(id=p["id"], number=p["number"], accept=True, cue="推开")
                        for p in card["substitutions"]]
        else:
            selected = [dict(id=p["id"], number=p["number"], take="a" if SECOND == p["a"] else "b")
                        for p in card["passage"] if "a" in p]
        return dict(item, selections=selected)
    if stage.startswith("council/"):
        if stage == "council/check":
            return dict(item, ranks=[dict(id=r["id"], rank=1, cues=[dict(number=1, cue="推开")])
                                     for r in card["readings"]], problems=[])
        return dict(item, ranks=[dict(id=r["id"], rank=1 if r["english"] == [SECOND] else 2)
                                 for r in card["readings"]])
    if stage in ("line", "temper/chapter", "inflect/read"):
        return dict(item, corrections=[])
    raise AssertionError("Unexpected stage")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.args = pipeline.parser().parse_args([
            "--cases", str(self.root / "hidden-cases"), "--chapters", str(self.root / "hidden-chapters"),
            "--out", str(self.root / "study"), "--method", "council", "--workers", "1",
        ])
        self.calls = []
        self.fail = None
        self.enterContext(patch("inference._exec", self.transcript))

    def prepare(self, n=1):
        self.cases, self.chapters, _ = map(list, zip(*(example(i + 1) for i in range(n))))
        save(self.args.cases, self.cases)
        save(self.args.chapters, self.chapters)

    def transcript(self, args, prompt, schema, timeout):
        stage = self.current
        field, = json.loads(schema)["properties"]
        cards = json.loads(prompt.rsplit("\n", 1)[1])
        self.calls.append((stage, len(cards), args[args.index("-m") + 1],
                           next(flag for flag in args if flag.startswith("model_reasoning_effort="))))
        if self.fail == stage:
            raise InferenceError("hidden-provider-error")
        answer = {field: [reply(stage, card) for card in reversed(cards)]}
        events = [{"type": "thread.started"}, {"type": "turn.started"},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": compact(answer)}},
                  {"type": "turn.completed", "usage": USAGE}]
        return "\n".join(map(compact, events)).encode(), 0

    def runner(self, prompt, schema, out, **kwargs):
        self.current = str(out.parent.parent.relative_to(self.args.out.resolve()))
        self.assertNotIn("hidden-note", prompt)
        self.assertNotIn("hidden-grade", prompt)
        return run_model(prompt, schema, out, **kwargs)

    def test_all_plans_registered_and_no_uncontrolled_flags(self):
        self.assertEqual(set(pipeline.METHODS), RECIPES.keys())
        for name, labels in RECIPES.items():
            self.assertEqual(pipeline.plan(name), CONTROL + labels)
        for name in ("original", "unknown", "../fourth", None):
            with self.assertRaises(ValueError):
                pipeline.plan(name)
        self.assertEqual(self.args.model, "gpt-6.3-astra")
        for key in ("effort", "batch", "budget", "prompt"):
            self.assertFalse(hasattr(self.args, key))

    def test_full_graph_settings_and_reuse(self):
        self.prepare(5)
        for method in ("council", "inflect", "sift", "proofread", "temper", "reprise", "witness", "fourth", "folio"):
            self.args.method = method
            rows = pipeline.run(self.args, self.runner)
            self.assertEqual([r["id"] for r in rows], [c["id"] for c in self.cases])
            self.assertEqual({r["method"] for r in rows}, {method})
            self.assertEqual(rows, load(self.args.out / method / "proposals.jsonl"))
            if method in ("sift", "proofread", "reprise", "council"):
                self.assertTrue(all(r["english"] == [SECOND] for r in rows))
            receipt, = load(self.args.out / "pipeline" / (method + ".json"))
            self.assertEqual(receipt["cases"], digest(self.cases))
            self.assertEqual(receipt["chapters"], digest(self.chapters))
            self.assertEqual([s["method"] for s in receipt["stages"]], CONTROL + RECIPES[method])
            self.assertNotIn("Gate", compact(receipt))
            self.assertNotIn("hidden-", compact(receipt))
            self.assertTrue(all(s["batch"] == 4 and s["effort"] == "high" for s in receipt["stages"][:7]))
        actual = Counter(stage for stage, *_ in self.calls)
        self.assertEqual(actual, {
            **dict.fromkeys(CONTROL[1:], 2),
            **dict.fromkeys(["folio/chapter", "reprise/restore", "temper/chapter", "proofread/edit", "proofread/check",
                             "inflect/read", "council/forward", "council/reverse", "council/check"], 5),
            **dict.fromkeys(["witness/read", "witness/check", "sift/forward", "sift/reverse", "sift/check"], 3),
        })
        for stage, size, model, setting in self.calls:
            name = stage.split("/")[0]
            effort = {"folio": "xhigh", "reprise": "xhigh", "temper": "max", "proofread": "xhigh",
                      "inflect": "xhigh"}.get(name, "high")
            self.assertEqual(setting, f'model_reasoning_effort="{effort}"')
            self.assertEqual(model, "gpt-6.3-astra")
            batch = 4 if name in CONTROL else 2 if name in ("witness", "sift") else 1
            self.assertLessEqual(size, batch)
        self.assertNotIn("hidden-", self.log.getvalue())

    def test_offline_reuses_standalone_scripts_with_no_new_execution(self):
        self.prepare(2)
        self.args.method = "folio"
        self.args.offline = True
        root = self.args.out
        base = type(self.args)(**vars(self.args), effort="high", batch=4)
        baseline.run(self.cases, base, self.runner)
        base.out = root / "folio"
        base.batch, base.effort, base.budget = 1, "xhigh", 3000
        base.upstream = "fourth"
        base.draft = root / "fourth/proposals.jsonl"
        expected = folio.process(self.cases, base, self.runner)
        edit.publish(base, expected)
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file()}
        self.calls.clear()
        with patch("inference._exec", side_effect=AssertionError("No new execution")) as execute:
            self.assertEqual(pipeline.run(self.args, self.runner), expected)
            self.assertEqual(pipeline.run(self.args), expected)
            execute.assert_not_called()
        self.assertFalse(self.calls)
        self.assertTrue(all((p.read_bytes(), p.stat().st_mtime_ns) == info for p, info in before.items()))
        self.assertEqual((root / "pipeline/folio.json").stat().st_mode & 0o777, 0o600)

    def test_same_root_prepared_chapter_and_changed_context(self):
        self.args.out.mkdir(mode=0o700)
        self.args.cases = self.args.out / "cases.jsonl"
        self.args.chapters = self.args.out / "chapters.jsonl"
        self.prepare()
        save(self.args.out / "intake.json", [{"hidden-grade": "not a prompt"}])
        self.args.method = "reprise"
        expected = pipeline.run(self.args, self.runner)
        self.calls.clear()
        self.args.offline = True
        self.assertEqual(pipeline.run(self.args), expected)
        self.args.chapters = self.root / "different"
        save(self.args.chapters, [self.chapters[0] | {"chinese": [*self.chapters[0]["chinese"], "后来。"]}])
        with self.assertRaises(ValueError):
            pipeline.run(self.args, self.runner)
        self.assertFalse(self.calls)

    def test_missing_intermediate_files_never_recreate_or_replace_anything(self):
        self.prepare()
        pipeline.run(self.args, self.runner)
        self.calls.clear()
        root = self.args.out
        final = root / "council/proposals.jsonl"
        original = final.read_bytes()
        for name in ("line/proposals.jsonl", "folio/chapter/calls/0000/receipt.json", "reprise/bindings.jsonl",
                     "witness/contrasts.jsonl", "council/draw.json", "council/check/usage.json",
                     "direct/plan.json"):
            path = root / name
            moved = path.rename(self.root / "saved")
            with self.subTest(name=name), self.assertRaises(ValueError):
                pipeline.run(self.args, self.runner)
            self.assertFalse(path.exists())
            moved.rename(path)
            self.assertEqual(final.read_bytes(), original)
        path = root / "repeat/proposals.jsonl"
        path.write_bytes(path.read_bytes().replace(b"Gate", b"Bell"))
        changed = path.read_bytes()
        with self.assertRaises(ValueError):
            pipeline.run(self.args, self.runner)
        self.assertEqual(path.read_bytes(), changed)
        self.assertEqual(final.read_bytes(), original)
        self.assertFalse(self.calls)

    def test_no_rebilling_a_missing_terminal_dependency_under_another_recipe(self):
        self.prepare()
        pipeline.run(self.args, self.runner)
        self.calls.clear()
        self.args.method = "reprise"
        missing = self.args.out / "reprise"
        missing.rename(self.root / "saved")
        with self.assertRaises(ValueError):
            pipeline.run(self.args, self.runner)
        self.assertFalse(missing.exists())
        self.assertFalse(self.calls)

    def test_standalone_tampering_detected_without_any_pipeline_receipt(self):
        self.prepare()
        self.args.method = "fourth"
        base = type(self.args)(**vars(self.args), effort="high", batch=4)
        baseline.run(self.cases, base, self.runner)
        path = self.args.out / "third/proposals.jsonl"
        altered = load(path)[0] | {"foreign": "hidden-only"}
        path.write_text(compact(altered) + "\n")
        self.calls.clear()
        self.args.method = "temper"
        with self.assertRaises(ValueError):
            pipeline.run(self.args, self.runner)
        self.assertEqual(load(path), [altered])
        self.assertFalse((self.args.out / "temper").exists())
        self.assertFalse(self.calls)

    def test_verify_standalone_branch_before_spending_on_missing_sibling(self):
        self.prepare()
        self.args.method = "witness"
        pipeline.run(self.args, self.runner)
        self.calls.clear()
        root = self.args.out
        (root / "pipeline").rename(self.root / "saved")
        (root / "witness/contrasts.jsonl").write_text("{}\n")
        self.args.method = "council"
        with self.assertRaises(ValueError):
            pipeline.run(self.args, self.runner)
        self.assertFalse(self.calls)
        self.assertFalse((root / "reprise").exists())
        self.assertFalse((root / "pipeline").exists())

    def test_sealed_metadata_and_model_changes_fail_before_extension(self):
        self.prepare()
        self.args.method = "witness"
        pipeline.run(self.args, self.runner)
        self.calls.clear()
        self.args.method = "inflect"
        with patch.object(self.args, "model", "foreign"), self.assertRaises(ValueError):
            pipeline.run(self.args, self.runner)
        marker = self.args.out / "witness/inputs.jsonl"
        marker.write_text("{}\n")
        with self.assertRaises(ValueError):
            pipeline.run(self.args, self.runner)
        self.assertFalse(self.calls)
        self.assertFalse((self.args.out / "inflect").exists())

    def test_bad_inputs_and_settings_block_before_first_call(self):
        self.prepare()
        for field, value in [("method", "foreign"), ("workers", False), ("retry_failed", 5), ("offline", 1),
                             ("model", "hidden/model"), ("offline", True)]:
            with self.subTest(field=field), patch.object(self.args, field, value), self.assertRaises(ValueError):
                pipeline.run(self.args, self.runner)
        for i, change in enumerate([dict(chapter=2), dict(before=["Other"]), dict(english=["Changed"]),
                                    dict(zh_focus=[1, 2]), dict(alignment={"confidence": "uncertain"}),
                                    dict(alignment=self.cases[0]["alignment"] | {"first_cue": "不同"})]):
            path = self.root / f"mismatch-{i}"
            save(path, [self.cases[0] | change])
            with self.subTest(change=change), patch.object(self.args, "cases", path), self.assertRaises(ValueError):
                pipeline.run(self.args, self.runner)
        self.assertFalse(self.calls)

    def test_preserve_failed_receipt_and_explicit_retry(self):
        self.prepare()
        self.args.method = "reprise"
        self.fail = "folio/chapter"
        with self.assertRaises(ValueError):
            pipeline.run(self.args, self.runner)
        root = self.args.out
        receipt = root / "folio/chapter/calls/0000/receipt.json"
        saved = receipt.read_bytes()
        self.assertFalse((root / "pipeline/reprise.json").exists())
        self.assertFalse((root / "reprise/proposals.jsonl").exists())
        self.fail = None
        self.calls.clear()
        with self.assertRaises(ValueError):
            pipeline.run(self.args, self.runner)
        self.assertFalse(self.calls)
        self.args.retry_failed = 1
        expected = pipeline.run(self.args, self.runner)
        self.assertEqual([c[0] for c in self.calls], ["folio/chapter", "reprise/restore"])
        self.assertEqual(receipt.read_bytes(), saved)
        self.args.offline, self.args.retry_failed = True, 0
        self.assertEqual(pipeline.run(self.args), expected)

    def test_links_and_cli_diagnostics_do_not_expose_paths(self):
        self.prepare()
        root = self.args.out
        self.args.method = "fourth"
        pipeline.run(self.args, self.runner)
        args = [sys.executable, "-B", Path(__file__).with_name("pipeline.py"), "--cases", self.args.cases,
                "--chapters", self.args.chapters, "--method", "fourth", "--out", root, "--offline"]
        env = dict(os.environ, LITERARY_CODEX_BIN=str(self.root / "unavailable"))
        ok = subprocess.run(args, capture_output=True, env=env, text=True, check=True)
        (root / "hidden-link").symlink_to(root / "cases.jsonl")
        for extra in ([], ["--hidden-extra"], ["--effort", "high"]):
            bad = subprocess.run(args + extra, capture_output=True, env=env, text=True)
            self.assertNotEqual(bad.returncode, 0)
            for hidden in ("hidden-", str(self.root), "Traceback", "Blue Gate"):
                self.assertNotIn(hidden, ok.stdout + ok.stderr + bad.stdout + bad.stderr)
