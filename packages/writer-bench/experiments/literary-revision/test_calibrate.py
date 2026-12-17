import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from calibrate import assemble, contrasts, ratings
from evaluate import compare
from protocol import save


class Calibration(unittest.TestCase):
    def test_opaque_direction(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            packet = p / "pairs.jsonl"
            save(packet, [{"id": "one", "a": "Higher.", "b": "Lower."},
                          {"id": "two", "a": "Lower.", "b": "Higher."}])
            metadata = {"packet": hashlib.sha256(packet.read_bytes()).hexdigest(),
                        "pairs": [{"a": "one", "b": "two", "group": "g2"}]}
            save(p / "key.json", [metadata])
            cases, high, low = assemble(ratings(p))
            pairs = compare(cases, low, high, "prose")
            self.assertEqual(pairs[0]["left"], ["Lower."])
            self.assertEqual(pairs[0]["right"], ["Higher."])
            self.assertNotIn("contrast", json.dumps(pairs))
            packet.write_bytes(b"")
            with self.assertRaises(ValueError):
                list(ratings(p))

    def test_control_scope(self):
        row = {"chapter": 1600, "source": ["三月"], "id": "case", "clean": ["March."],
               "changed": ["April."], "cue": "三"}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "control"
            save(path, [row])
            cases, high, low = assemble(contrasts(path))
            self.assertEqual(compare(cases, low, high, "fidelity")[0]["chinese"], ["三月"])
            for edits in [{"chapter": 1650}, {"cue": "四"}, {"changed": ["April.", "May."]}]:
                path.unlink()
                save(path, [{**row, **edits}])
                with self.assertRaises(ValueError):
                    assemble(contrasts(path))

    def test_missing_control(self):
        for inputs in ([], [(1, ["a"], ["a"], [])]):
            with self.assertRaises(ValueError):
                assemble(inputs)
