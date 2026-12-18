"""Exercise three isolated readers with synthetic CLI transcripts and private receipts."""
import json
from unittest.mock import Mock, patch

import reading
from edit import render
from protocol import compact, digest, load, save
from test_evidence import Study, TOKENS
from test_workshop import example


def claim(text, label, category, cue):
    return dict(statement=text, label=label, category=category, cue=cue)


class ReadingTests(Study):
    def setUp(self):
        super().setUp()
        self.items = {k: [] for k in ("cases", "chapters", "left", "right")}
        for n in range(1, 5):
            case, chapter, _ = example(n)
            chapter["chinese"] = [*chapter["chinese"], f"后来才知道。{n}"]
            chapter["english"] = [*chapter["english"], "Hidden ending."]
            a = ["He opened the gate."] if n == 1 else ["He stood by the gate."]
            b = ["He pushed the gate open."] if n == 1 else a
            self.items["cases"].append(case)
            self.items["chapters"].append(chapter)
            self.items["left"].append(render(case, dict(english=a), "private-left"))
            self.items["right"].append(render(case, dict(english=b), "private-right"))
        self.items["left"].reverse()
        argv = ["--out", str(self.args.out), "--model", "synthetic", "--workers", "1"]
        for name, rows in self.items.items():
            save(self.root / name, rows)
            argv.extend(["--" + name, str(self.root / name)])
        self.args = reading.parser().parse_args(argv)
        self.prompts = []
        self.claims = {
            1: [claim("He opened the gate.", "entailed", "event", "推开"),
                claim("A woman pushed it.", "contradicted", "role", "他"),
                claim("He had to obey.", "unknown", "modality", "他推开")],
            2: [claim("The gate bears a name.", "entailed", "term", "青门"),
                claim("Two gates opened.", "contradicted", "quantity", "青门"),
                claim("He left the city.", "unknown", "implication", "推开")],
            3: [claim("He was alone.", "unknown", "implication", "雨落")],
            4: [],
        }
        self.mutate = lambda stage, response: None

    def transcript(self, args, prompt, schema, timeout):
        card = json.loads(prompt.rsplit("\n", 1)[1])
        if "english" in card:
            stage = "english"
            lines = card["english"]
            if "stood" in lines[0]:
                answers = [("entailed", "Blue")]
            elif "opened" in lines[0]:
                answers = [("entailed", "opened"), ("unknown", ""), ("unknown", "")]
            else:
                answers = [("entailed", "pushed"), ("contradicted", "He"), ("entailed", "")]
        else:
            stage = "verify" if "statements" in card else "claims"
            index = int(card["zh_after"][-1][-1])
            claims = self.claims[index]
            answers = [(c["label"], "推开") for c in claims]
            if index == 2 and claims:
                answers[1:] = [("unknown", "青门"), ("unknown", "夜深")]
        self.prompts.append((stage, card, prompt))
        if stage == "claims":
            reply = dict(id=card["id"], claims=[dict(c) for c in claims])
        else:
            returned = [dict(id=s["id"], label=label, cue=cue) for s, (label, cue) in
                        zip(card["statements"], answers, strict=True)]
            reply = dict(id=card["id"], answers=returned[::-1])
        self.mutate(stage, reply)
        events = [dict(type="thread.started"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=compact(reply))),
                  dict(type="turn.completed", usage=TOKENS)]
        return "\n".join(map(compact, events)).encode(), int(self.failure == stage)

    def test_disjoint_readers_and_reused_identity(self):
        result = reading.run(self.args)
        self.assertEqual([s for s, _, _ in self.prompts], ["claims"] * 4 + ["verify"] * 3 + ["english"] * 3)
        ids = []
        english = []
        for stage, card, prompt in self.prompts:
            self.assertIn(reading.DATA_RULE, prompt)
            self.assertNotIn("private-", prompt)
            self.assertNotIn("hidden-", prompt)
            self.assertNotIn(str(self.root), prompt)
            self.assertNotIn("Hidden ending", prompt)
            ids.append(card["id"])
            if stage != "claims":
                for item in card["statements"]:
                    self.assertEqual(set(item), {"id", "statement"})
                    ids.append(item["id"])
            if stage == "english":
                self.assertIsNone(reading.HAN.search(prompt))
                self.assertEqual(set(card), {"id", "english", "statements"})
                english.append([item["statement"] for item in card["statements"]])
                self.assertEqual(len(card["english"]), 1)
            else:
                fields = {"id", "zh_focus", "zh_before", "zh_after"}
                self.assertEqual(set(card), fields | ({"statements"} if stage == "verify" else set()))
                self.assertEqual(card["zh_before"], ["夜深。"])
                self.assertEqual(card["zh_focus"], ["他推开青门。"])
                self.assertEqual(len(card["zh_after"]), 2)
                self.assertNotIn("stood", prompt)
        self.assertEqual(english[0], english[1])
        self.assertEqual(english[2], ["The gate bears a name."])
        self.assertEqual(len(ids), len(set(ids)))
        for key in ids:
            self.assertRegex(key, "^[a-f0-9]{24}$")
        self.assertEqual(result["identical"], 3)
        self.assertEqual(result["english_calls"], 3)
        decisions = load(self.args.out / "readings.jsonl")
        self.assertEqual(decisions[1]["left"], decisions[1]["right"])
        self.assertNotEqual(decisions[0]["left"], decisions[0]["right"])
        self.assertIsNone(decisions[2]["left"])
        self.assertIsNone(decisions[3]["check_id"])
        self.assertNotIn("private-", compact(result))
        self.assertNotIn("gate", compact(result))
        self.assertNotIn("hidden-", compact(result))
        self.args.out = self.root / "fresh"
        self.prompts.clear()
        self.assertEqual(reading.run(self.args), result)
        self.assertNotIn(self.prompts[0][1]["id"], ids)

    def test_all_claims_and_failures_in_denominator(self):
        result = reading.run(self.args)
        inventory = load(self.args.out / "inventory.jsonl")
        self.assertEqual([len(row["claims"]) for row in inventory], [3, 3, 1, 0])
        self.assertEqual(inventory[1]["claims"][2]["check"]["cue"], "夜深")
        self.assertTrue(inventory[2]["claims"][0]["invalid_source"])
        self.assertEqual(result["proposed"], 7)
        self.assertEqual(result["agreed"], 4)
        self.assertEqual(result["unresolved"], 3)
        self.assertEqual(result["disagreement"], 1)
        self.assertEqual(result["invalid_source"], 2)
        self.assertEqual([result[k] for k in ("passages", "empty", "skipped", "scored_passages")], [4, 1, 2, 2])
        self.assertEqual(result["paired"], dict(retained=1, recovered=1, lost=1, missed=1))
        self.assertEqual(result["left"]["missing_support"], 0)
        self.assertEqual(result["right"]["missing_support"], 1)
        self.assertEqual(result["right"]["confusion"]["unknown"]["invalid"], 1)
        self.assertEqual(result["left"]["confusion"]["unknown"]["unknown"], 1)
        self.assertEqual(result["left"]["confusion"]["contradicted"]["unknown"], 1)
        for side in ("left", "right"):
            self.assertEqual(result[side]["invalid_support"], 1)
            self.assertEqual(result[side]["correct"], 2)
            self.assertEqual(sum(sum(r.values()) for r in result[side]["confusion"].values()), 4)
        self.assertEqual(set(result["categories"]), set(reading.CATEGORIES))
        self.assertEqual(result["categories"]["implication"]["passages"], 2)
        self.assertEqual(result["categories"]["implication"]["scored_passages"], 0)
        self.assertEqual(result["categories"]["role"]["paired"]["recovered"], 1)
        self.assertEqual(sum(v["agreed"] for v in result["categories"].values()), 4)

    def test_empty_inventories_and_no_eligible_questions(self):
        for key in self.claims:
            self.claims[key] = []
        summary = reading.run(self.args)
        self.assertEqual(summary["empty"], 4)
        self.assertEqual(summary["agreed"], 0)
        self.assertEqual(sum(summary["paired"].values()), 0)
        self.assertFalse((self.args.out / "verify").exists())
        self.assertFalse((self.args.out / "english").exists())
        self.args.offline = True
        self.assertEqual(reading.run(self.args), summary)
        self.args.offline = False
        self.args.out = self.root / "unresolved"
        self.claims[1] = [claim(text, "entailed", "term", "他") for text in ("A name.", " a  NAME.", "See 青门.")]
        self.claims[3] = [claim("Another issue.", "unknown", "implication", "。")]
        summary = reading.run(self.args)
        self.assertEqual(summary["invalid_statement"], 3)
        self.assertEqual(summary["unresolved"], 4)
        self.assertEqual(summary["invalid_source"], 1)
        self.assertEqual(summary["english_calls"], 0)
        self.assertEqual(summary["skipped"], 4)

    def test_masked_han_and_invalid_evidence(self):
        for side in ("left", "right"):
            path = self.root / (side + "-masked")
            rows = self.items[side]
            next(r for r in rows if r["id"] == "hidden-1")["english"] = [
                "He opened " + ("青" if side == "left" else "大") + " gate."
            ]
            save(path, rows)
            setattr(self.args, side, path)

        def change(stage, response):
            if stage == "english" and len(response["answers"]) == 3:
                for answer, cue in zip(response["answers"], ("opened […]", ".", "Opened"), strict=True):
                    answer["cue"] = cue
        self.mutate = change
        result = reading.run(self.args)
        cards = [card for stage, card, _ in self.prompts if stage == "english"]
        self.assertEqual(cards[0]["english"], ["He opened […] gate."])
        self.assertEqual(result["english_calls"], 2)
        self.assertEqual(result["left"]["invalid_support"], 4)
        self.assertEqual(result["paired"]["missed"], 4)
        for cue in ("firstsecond", "he", "] gate", "gate!"):
            self.assertEqual(reading.support(dict(label="entailed", cue=cue),
                                              ["first", "second", "the […] gate"]), "invalid")
        self.assertEqual(reading.support(dict(label="entailed", cue="I"), ["“I will.”"]), "literal")

    def test_wrong_coverage_and_invalid_schema_fail_closed(self):
        for i, (target, change) in enumerate((
            ("claims", lambda r: r.update(id="foreign")),
            ("claims", lambda r: r["claims"].append(r["claims"][0])),
            ("claims", lambda r: r["claims"][0].update(category="other")),
            ("verify", lambda r: r["answers"].pop()),
            ("verify", lambda r: r["answers"][0].update(label="plausible")),
            ("english", lambda r: r["answers"].append(r["answers"][0])),
            ("english", lambda r: r["answers"][0].update(id="foreign")),
        )):
            with self.subTest(i=i):
                self.prompts.clear()
                self.args.out = self.root / f"invalid-{i}"

                def mutate(stage, reply):
                    if stage == target and (stage != "claims" or reply["claims"]):
                        change(reply)
                self.mutate = mutate
                with self.assertRaisesRegex(ValueError, "^Invalid or incomplete private reading$"):
                    reading.run(self.args)
                self.assertIn(target, {stage for stage, _, _ in self.prompts})
                self.assertFalse((self.args.out / "summary.json").exists())

    def test_replay_is_immutable_and_checks_every_artifact(self):
        expected = reading.run(self.args)
        root = self.args.out
        snapshot = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        self.args.workers = 2
        forbidden = Mock(side_effect=AssertionError("unexpected inference"))
        with patch("inference._exec", forbidden):
            self.assertEqual(reading.run(self.args), expected)
            self.args.offline = True
            self.assertEqual(reading.run(self.args, forbidden), expected)
            self.assertEqual(snapshot, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
            for path, content in snapshot.items():
                with self.subTest(path=path.relative_to(root)):
                    path.write_bytes(b"{}\n")
                    with self.assertRaises(ValueError):
                        reading.run(self.args, forbidden)
                    self.assertEqual(path.read_bytes(), b"{}\n")
                    path.write_bytes(content)
            path = root / "verify/calls/0000/receipt.json"
            record = load(path)[0]
            record.pop("sha256")
            record["answer"]["answers"][0]["cue"] = "开"
            path.write_text(compact(dict(**record, sha256=digest(record))))
            with self.assertRaises(ValueError):
                reading.run(self.args, forbidden)
            path.write_bytes(snapshot[path])
            record = load(path)[0]
            record.pop("sha256")
            record["request_sha256"] = digest("fake request")
            path.write_text(compact(dict(**record, sha256=digest(record))))
            with self.assertRaises(ValueError):
                reading.run(self.args, forbidden)
            path.unlink()
            for self.args.offline in (False, True):
                with self.assertRaises(ValueError):
                    reading.run(self.args, forbidden)
            self.assertFalse(path.exists())
        forbidden.assert_not_called()

    def test_retries_need_explicit_permission_then_replay(self):
        self.failure = "verify"
        with self.assertRaises(ValueError):
            reading.run(self.args)
        self.failure = None
        with self.assertRaises(ValueError):
            reading.run(self.args)
        self.args.retry_failed = 1
        expected = reading.run(self.args)
        self.assertTrue((self.args.out / "verify/calls/0000-retry-1/receipt.json").is_file())
        self.args.retry_failed = 0
        self.args.offline = True
        with patch("inference._exec", side_effect=AssertionError("unexpected call")):
            self.assertEqual(reading.run(self.args), expected)

    def test_bound_inputs_and_private_directory(self):
        with self.assertRaises(ValueError):
            reading.run(self.args, Mock(side_effect=RuntimeError()))
        self.args.out = self.root / "fresh"
        self.args.offline = True
        with self.assertRaises(ValueError):
            reading.run(self.args)
        self.assertFalse(self.args.out.exists())
        self.args.offline = False
        reading.run(self.args)
        original = self.args.out
        self.args.out = self.root / "link"
        self.args.out.symlink_to(original, target_is_directory=True)
        with self.assertRaises(ValueError):
            reading.run(self.args)
        self.args.out = original
        self.args.model = "different"
        with self.assertRaises(ValueError):
            reading.run(self.args)
        self.args.model = "synthetic"
        self.args.left, self.args.right = self.args.right, self.args.left
        with self.assertRaises(ValueError):
            reading.run(self.args)
        self.args.left, self.args.right = self.args.right, self.args.left
        (original / "summary.json").chmod(0o644)
        with self.assertRaises(ValueError):
            reading.run(self.args)

    def test_bad_inputs_fail_before_calls(self):
        for i, (key, changes) in enumerate((
            ("right", dict(method="private-left")),
            ("right", dict(method=" private-left ")),
            ("right", dict(id="foreign")),
            ("right", dict(changed=99)),
            ("right", dict(input=digest("wrong"))),
            ("right", dict(status="partial")),
            ("right", dict(english=["broken", "map"])),
            ("chapters", dict(chinese=["different"])),
            ("chapters", dict(english=["wrong"])),
        )):
            with self.subTest(key=key, changes=changes):
                path = self.root / f"inputs-{i}"
                save(path, [dict(row, **changes) for row in self.items[key]])
                with patch.object(self.args, key, path), self.assertRaises(ValueError):
                    reading.run(self.args)
        self.args.cases.chmod(0o644)
        with self.assertRaises(ValueError):
            reading.run(self.args)
        self.assertEqual(self.prompts, [])
