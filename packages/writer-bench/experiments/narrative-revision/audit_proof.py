"""Reconstruct an original or full-chapter change audit from private receipts only."""
import argparse
from contextlib import redirect_stdout
from functools import partial
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import bootstrap
import change_audit
import edit
import evidence
import fidelity
import verify
from accounting import require
from inference import DISABLED, INSTRUCTIONS, _resume
from protocol import compact, digest, save
from reader import versions


def original(cases, proposals, review):
    """Verify a regular five-passage audit against the supplied original translation."""
    return _proof(review, cases=cases, proposals=proposals)


def delta(cases, chapters, left, right, review):
    """Verify an incumbent-to-candidate audit with a full chapter and batch size one."""
    return _proof(review, cases=cases, chapters=chapters, left=left, right=right)


def _proof(review, **inputs):
    try:
        review = Path(review)
        evidence._outside(review)
        evidence._secure(review, directory=True)
        data = {}
        for name, source in inputs.items():
            path = Path(source)
            evidence._outside(path)
            evidence._secure(path)
            data[name] = verify._rows(path)

        stages = set()
        bindings = {}
        for path in review.iterdir():
            require(not path.is_symlink() and path.name not in evidence.STAGE | {"receipt.json"})
            if path.is_file():
                continue
            require(path.name in ("screen", "verify") and path.is_dir())
            require({p.name for p in path.iterdir()} == evidence.STAGE)
            cost, _, _ = evidence._stage(path, bindings)
            require(not cost["incomplete_stages"])
            stages.add(path.name)

        # The original algorithms create plans and aggregate all attempts. Keep those
        # outputs isolated and compare them against the saved run only after replay.
        full = "chapters" in data
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            out = Path(tmp) / "replay"
            args = argparse.Namespace(out=out, model="gpt-6.3-astra", effort="high",
                                      batch=1 if full else 5, workers=1, retry_failed=4)
            runner = partial(_offline, review, stages)
            if full:
                # run() accepts paths. Give it snapshots of the exact records checked above.
                for name, records in data.items():
                    path = Path(tmp) / name
                    save(path, records)
                    setattr(args, name, path)
                _, summary = change_audit.run(args, runner)
            else:
                cases, proposals = data["cases"], data["proposals"]
                versions(cases, [proposals])
                for case in cases:
                    edit.validate(case)
                    require(all(type(n) is int and n > 0 for n in
                                (case["chapter"], case["start"], case["zh_start"], *case["zh_focus"])))
                rows, summary = fidelity.process(cases, proposals, args, runner)
                save(out / "audit.jsonl", rows)
                save(out / "summary.json", [summary])

            require({p.name for p in out.iterdir() if p.is_dir()} == stages)
            files = ["audit.jsonl", "summary.json"]
            if full:
                files.extend(("bindings.jsonl", "cases.jsonl", "proposals.jsonl"))
            files.extend(f"{stage}/{file}" for stage in stages for file in ("plan.json", "usage.json"))
            for name in files:
                evidence._secure(review / name)
                require((review / name).read_bytes() == (out / name).read_bytes())
            return summary
    except evidence.UNSAFE:
        raise ValueError("Invalid or incomplete private audit") from None


def _offline(review, stages, prompt, schema, out, *, model, effort):
    # Mirror the frozen v1 request hash. _resume only reads a receipt and raises
    # RecordedFailure for a saved failure, so protocol.trials also replays retries.
    stage = out.parent.parent.name
    require(stage in stages)
    argv = [
        "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
        "-s", "read-only", "--json", "--output-schema", "schema.json", "-m", model,
        "-c", f'model_reasoning_effort="{effort}"', "-c", 'web_search="disabled"',
        "-c", 'approval_policy="never"', "-c", "project_doc_max_bytes=0",
        "-c", "developer_instructions=" + json.dumps(INSTRUCTIONS),
        *(flag for feature in DISABLED for flag in ("--disable", feature)), "-",
    ]
    request = dict(version=1, model=model, effort=effort, request_sha256=digest([argv, prompt, schema]))
    return _resume(review / stage / "calls" / out.name / "receipt.json", request, schema)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Expected complete, matching private files for the selected audit mode")


if __name__ == "__main__":
    parser = Parser(prog="audit_proof.py", description=__doc__)
    modes = parser.add_subparsers(required=True)
    for mode, fields in ((original, ("proposals",)), (delta, ("chapters", "left", "right"))):
        command = modes.add_parser(mode.__name__, help=mode.__doc__)
        command.set_defaults(run=mode)
        for field in ("cases", *fields, "review"):
            command.add_argument("--" + field, required=True, type=Path)
    options = vars(parser.parse_args())
    run = options.pop("run")
    try:
        print(compact(run(**options)))
    except ValueError:
        parser.error("")
