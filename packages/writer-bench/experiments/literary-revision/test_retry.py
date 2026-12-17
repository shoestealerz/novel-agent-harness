import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from inference import InferenceError
from protocol import STRING, load, object_schema, trials


class ExplicitRetry(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.args = argparse.Namespace(out=Path(tmp.name), model="test", effort="high", workers=1, retry_failed=0)
        self.jobs = [("example", object_schema(value=STRING))]

    def test_recorded_failure_only(self):
        with patch("inference._exec", side_effect=InferenceError("synthetic")) as client:
            with self.assertRaises(RuntimeError):
                trials(self.args, self.jobs)
            with self.assertRaises(RuntimeError):
                trials(self.args, self.jobs)
            self.assertEqual(client.call_count, 1)
            self.args.retry_failed = 2
            with self.assertRaises(RuntimeError):
                trials(self.args, self.jobs)
            self.assertEqual(client.call_count, 2)
            self.assertFalse((self.args.out / "calls" / "0000-retry-2").exists())

    def test_bad_receipt_cannot_retry(self):
        with patch("inference._exec", side_effect=InferenceError("synthetic")) as client:
            with self.assertRaises(RuntimeError):
                trials(self.args, self.jobs)
            (self.args.out / "calls/0000/receipt.json").write_text("{}")
            self.args.retry_failed = 1
            with self.assertRaises(RuntimeError):
                trials(self.args, self.jobs)
            self.assertEqual(client.call_count, 1)

    def test_total(self):
        from inference import RecordedFailure
        counts = dict(input_tokens=6, cached_input_tokens=1, output_tokens=3, reasoning_output_tokens=1)

        def prior(prompt, schema, out, **kwargs):
            if out.name.endswith("retry-2"):
                return dict(answer={"value": "ok"}, usage=counts, cached=False, seconds=3)
            raise RecordedFailure({"usage": counts if out.name == "0000" else None, "seconds": 2})

        self.args.retry_failed = 2
        self.assertEqual(trials(self.args, self.jobs, prior), [{"value": "ok"}])
        self.assertEqual(load(self.args.out / "usage.json")[0],
                         dict(input_tokens=12, cached_input_tokens=2, output_tokens=6, reasoning_output_tokens=2,
                              seconds=7, calls=3, failed_attempts=2, unknown_usage=1))
