"""Synthetic duplicates, disjoint controls and unanimous human labels."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import mqm
from protocol import load


def segment(doc, pos, labels):
    result = []
    for system, (en, bad) in labels.items():
        for rater in "xyz":
            error = ("Accuracy/Mistranslation", "Major") if bad else ("No-error", "no-error")
            result.append([system, doc, pos, pos, rater, "雨落。", en, *error])
    return result


class CalibrationTests(unittest.TestCase):
    def test_veto_and_disjoint_documents(self):
        tags = {"a": ("It rains.", False), "b": ("<v>Dry</v>.", True), "c": ("Dry.", False)}
        raw = segment("x", 1, tags)
        tags["c"] = ("Rain.", False)
        raw += segment("x", 2, tags)
        tags["b"] = ("Rain.", False)
        raw += segment("y", 20, tags) + segment("y", 11, tags)
        data = mqm.read(raw, [])
        yes, no = mqm.panels(data)
        self.assertEqual(yes, [(("x", 2), "a", "b")])
        self.assertEqual(no, [(("y", 11), "a", "b")])
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            mqm.write(data, yes, d)
            self.assertEqual(load(d / "contrast/proposals.jsonl")[0]["english"], ["Dry."])
            self.assertEqual(load(d / "key.jsonl")[0]["major"][0][0]["spans"], ["Dry"])

    def test_missing_or_disputed_text(self):
        group = segment("x", 1, {"a": ("Rain.", False), "b": ("Dry.", True)})
        with self.assertRaises(ValueError):
            mqm.panels(mqm.read(group[:-1], []))
        self.assertEqual(mqm.read(group, [group[0]])[0], {})
        group[0][6] = "Snow."
        with self.assertRaises(ValueError):
            mqm.read(group, [])
        with self.assertRaises(ValueError):
            list(mqm.rows(Path(__file__), mqm.MQM_SHA))
