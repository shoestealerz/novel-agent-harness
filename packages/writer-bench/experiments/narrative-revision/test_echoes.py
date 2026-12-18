"""Synthetic retrieval, evidence gating and private replay for the echoes editor."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import echoes
from protocol import DATA_RULE, compact, digest, load, save
from test_workshop import example


def passage(*focus):
    return dict(id="sample", chapter=3, chinese=["灯火通明。", *focus, "城门大开。"], english=["Yew Vale, Ash Lake."],
                zh_start=1, zh_focus=[2, 1 + len(focus)], before=[], after=[], terms=[])


def paired(zh, en=None):
    return dict(chapter=2, chinese=zh, english=en or ["Wrong English, same position."] * len(zh))


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.case = passage("紫杉谷，灰湖。")
        self.prior = paired(["紫杉谷。", "“紫杉谷，灰湖！”", "灰湖。"],
                            ["Yew Vale.", "“Yew Vale, Ash Lake!”", "Ash Lake."])

    def test_specific_recurrence_attribution_and_dialogue(self):
        case = passage("“师叔，长生诀呢？”他的手停在漆黑木匣上。", "李长安沉默了。")
        prior = paired(["“师叔，莫催我。”", "她提起长生诀。", "长生诀是秘密。", "他望着漆黑木匣。",
                        "李长安应声道：“且慢。”"])
        original = deepcopy((case, prior))
        record = echoes.retrieve(case, prior)
        self.assertEqual([x["phrase"] for x in record["echoes"]], ["李长安", "师叔", "长生诀", "漆黑木匣"])
        self.assertEqual(record["excluded"]["covered"], 1)
        self.assertEqual(record["omitted_english"]["no_anchor"], 4)
        self.assertNotIn("Wrong English", compact(record))
        self.assertEqual(record, echoes.retrieve(case, prior))
        self.assertEqual(original, (case, prior))

    def test_no_filler_neighbors_cross_boundary_or_duplicate_support(self):
        case = passage("他点了点头，开口说道：“可是，这怎么可能？”", "破晓", "钟声", "紫杉谷。")
        prior = paired(["灯火通明。", "城门大开。", "他点了点头。", "她点了点头。", "他开口说道。", "你开口说道。",
                        "“可是，怎么可能？”", "破晓钟声。", "他去紫杉谷。", "他去紫杉谷！"])
        record = echoes.retrieve(case, prior)
        self.assertEqual(record["echoes"], [])
        self.assertEqual(record["excluded"]["duplicate"], 1)
        self.assertEqual(sum(record["excluded"].values()), len(prior["chinese"]))

    def test_prefer_a_spoken_repeat_and_require_a_real_short_term(self):
        case = passage("她推开青门。")
        prior = paired(["青门已封。", "“青门已封！”"])
        self.assertEqual(echoes.retrieve(case, prior)["echoes"], [])
        case["terms"] = [["青门", "Blue Gate"]]
        record = echoes.retrieve(case, prior)
        self.assertEqual(record["echoes"], [dict(index=1, phrase="青门", zh="“青门已封！”")])
        self.assertEqual(record["locations"], [dict(index=1, zh=2)])

    def test_two_independent_anchors_can_recover_a_shifted_line(self):
        prior = paired(["紫杉谷。", "风" * 100, "“紫杉谷，灰湖！”", "雨" * 100, "灰湖。"],
                       ["Yew Vale.", "W" * 130, "B" * 130, "“Yew Vale, Ash Lake!”", "R" * 260, "Ash Lake."])
        record = echoes.retrieve(self.case, prior)
        self.assertEqual(record["locations"], [dict(index=1, zh=3, en=4)])
        item, = record["echoes"]
        self.assertEqual(item["tentative_english"], prior["english"][3])
        self.assertEqual(item["zh"], prior["chinese"][2])

    def test_one_anchor_ambiguous_titles_and_mismatched_speech_are_insufficient(self):
        for middle in ("“Yew Valewood, Ash Lake!”", "“Yew Vale Hall, Ash Lake!”",
                       "“Yew Vale!”", "Yew Vale, Ash Lake.", "“Yew Vale, Ash Lake, Hidden Isle!”"):
            en = ["Yew Vale.", middle, "Ash Lake."]
            if "Hidden Isle" in middle:
                en[0] = "Yew Vale, Hidden Isle."
            record = echoes.retrieve(self.case, paired(self.prior["chinese"], en))
            with self.subTest(middle=middle):
                self.assertTrue(record["echoes"])
                self.assertNotIn("tentative_english", compact(record))
        prior = paired(["紫杉谷。", "“紫杉谷，灰湖！”", "“灰湖、紫杉谷。”", "灰湖。"],
                       ["Yew Vale.", "“Yew Vale, Ash Lake!”", "“Ash Lake, Yew Vale.”", "Ash Lake."])
        self.assertNotIn("tentative_english", compact(echoes.retrieve(self.case, prior)))
        nested = paired(["紫杉谷。"], ["Yew Vale, Ash Lake."])
        self.assertEqual(echoes._companions(nested, [["紫杉", "Yew Vale"], ["紫杉谷", "Ash Lake"]]), {})

    def test_exact_json_budget_and_source_first(self):
        prior = paired(self.prior["chinese"], ["Yew Vale.", '"Yew Vale,\nAsh Lake!"', "Ash Lake."])
        full = echoes.retrieve(self.case, prior)
        self.assertIn("tentative_english", full["echoes"][0])
        smaller = echoes.retrieve(self.case, prior, budget=full["characters"] - 1)
        self.assertEqual(smaller["omitted_english"]["budget"], 1)
        self.assertNotIn("tentative_english", smaller["echoes"][0])
        for budget in range(full["characters"] + 1):
            record = echoes.retrieve(self.case, prior, budget=budget)
            old = {"id": "opaque"}
            new = dict(old, echoes=record["echoes"]) if record["echoes"] else old
            self.assertEqual(record["characters"], len(compact(new)) - len(compact(old)))
            self.assertLessEqual(record["characters"], budget)
            self.assertEqual(sum(record["excluded"].values()) + len(record["echoes"]), 3)
        prior["english"][1] = '"Yew Vale, Ash Lake!' + "z" * 360 + '"'
        self.assertEqual(echoes.retrieve(self.case, prior)["omitted_english"]["long"], 1)

    def test_count_and_payload_limits_without_clipping(self):
        terms = [chr(0x5000 + i) + "苍山岭" for i in range(12)]
        case = passage("、".join(terms))
        prior = paired([s + "。" for s in terms] + [terms[0] + "树" * 217])
        report = echoes.retrieve(case, prior)
        self.assertEqual(len(report["echoes"]), 8)
        self.assertEqual(report["excluded"]["long"], 1)
        self.assertEqual(report["excluded"]["limit"], 4)
        prior = paired([s + '"' * 215 for s in terms])
        report = echoes.retrieve(case, prior)
        self.assertLessEqual(report["characters"], 2400)
        self.assertGreater(report["excluded"]["budget"], 0)
        self.assertTrue(all(item["zh"] in prior["chinese"] for item in report["echoes"]))

    def test_predecessor_only_even_if_budget_is_zero(self):
        self.assertIsNone(echoes.retrieve(self.case, None)["previous"])
        for bad in [dict(chapter=n) for n in (1, 3, 4, True, 2.0)] + [dict(chinese=[]), dict(english=[""])]:
            with self.assertRaises(ValueError):
                echoes.retrieve(self.case, self.prior | bad, budget=0)
        for budget in (-1, 2401, False, 2.0):
            with self.assertRaises(ValueError):
                echoes.retrieve(self.case, self.prior, budget=budget)


class EchoesTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.case, chapter, draft = example(2)
        self.draft = dict(draft, method="fourth")
        self.prior = dict(chapter=1, chinese=["青门已封。"], english=["hidden guess."])
        self.chapters = [dict(chapter=3, chinese=["青门的未来。"], english=["hidden later."]), chapter, self.prior]
        self.args = echoes.workshop.parser("test").parse_args([
            "--out", str(self.root / "out"), "--draft", str(self.root / "draft"),
            "--cases", str(self.root / "cases"), "--chapters", str(self.root / "chapters"),
            "--upstream", "fourth", "--model", "synthetic",
        ])
        save(self.args.chapters, self.chapters)
        save(self.args.draft, [self.draft])

    def test_only_present_evidence_can_permit_a_change(self):
        prompts = []

        def run(prompt, schema, out, **kwargs):
            prompts.append(prompt)
            item, = json.loads(prompt.rsplit("\n", 1)[-1])
            change = dict(number=1, cue="已封", replacement="The Blue Gate was sealed.")
            return dict(answer=dict(edits=[dict(id=item["id"], corrections=[change])]), cached=False, seconds=1,
                        usage=dict(input_tokens=1, output_tokens=1, cached_input_tokens=0, reasoning_output_tokens=0))

        proposal, = echoes.process([self.case], self.args, run)
        self.assertEqual(proposal["english"], self.draft["english"])
        self.assertTrue(proposal["withheld"][0]["unsupported"])
        prompt, = prompts
        self.assertIn(DATA_RULE, prompt)
        self.assertNotRegex(prompt, "hidden|未来")
        card, = json.loads(prompt.rsplit("\n", 1)[-1])
        self.assertEqual(card["echoes"], [dict(index=1, phrase="青门", zh="青门已封。")])
        path = self.args.out / "echoes.jsonl"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        record, = load(path)
        self.assertEqual(record["previous"], digest(self.prior))
        self.assertEqual(record["echoes"], card["echoes"])
        self.assertNotIn("青门", self.log.getvalue())
        self.args.chapters = self.root / "changed"
        self.prior["english"] = ["Changed but still unanchored."]
        save(self.args.chapters, self.chapters)
        with self.assertRaises(ValueError):
            echoes.process([self.case], self.args, run)
        self.assertEqual(len(prompts), 1)

    def test_private_replay_and_missing_receipt(self):
        cli = self.root / "local-only"
        cli.write_text(f"""#!{sys.executable}
import json, sys
item, = json.loads(sys.stdin.read().rsplit("\\n", 1)[-1])
change = dict(number=1, cue="推开", replacement="He pushed the Blue Gate open.")
answer = dict(edits=[dict(id=item["id"], corrections=[change])])
print(json.dumps(dict(type="thread.started")))
print(json.dumps(dict(type="turn.started")))
print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=json.dumps(answer)))))
print(json.dumps(dict(type="turn.completed", usage=dict(input_tokens=1, output_tokens=1, cached_input_tokens=0,
                                                       reasoning_output_tokens=0))))
""")
        cli.chmod(0o700)
        with patch.dict(os.environ, LITERARY_CODEX_BIN=str(cli)):
            rows = echoes.process([self.case], self.args)
            self.assertEqual(rows[0]["method"], "echoes")
            self.assertEqual(rows[0]["evidence"], [dict(paragraph=2, cue="推开")])
            self.assertEqual(rows[0]["changed"], 1)
            cli.unlink()
            self.assertEqual(echoes.process([self.case], self.args), rows)
            (self.args.out / "recall/calls/0000/receipt.json").unlink()
            with self.assertRaises(RuntimeError):
                echoes.process([self.case], self.args)
