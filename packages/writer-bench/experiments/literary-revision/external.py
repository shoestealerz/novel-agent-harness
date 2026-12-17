"""Adapt the frozen WMT diagnostic to the literary editor without a reviewer model."""
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from cases import align
from inference import InferenceError, _decode
from protocol import compact, digest, keyed, match, save
from reader import versions


# The original experiment lives under a hyphenated directory outside the import path.
SCORER = Path(__file__).resolve().parents[1] / "translation-improvement/transfer/wmt.py"
spec = spec_from_file_location("wmt", SCORER)
wmt = module_from_spec(spec)
spec.loader.exec_module(wmt)

TASKS_SHA256 = "bbddc68d2d1d791f90e16728a50aa7ab1353a1389424234462150998dc46e5d0"
KEY_SHA256 = "16c7a19d4981bd12030cf35ea1c42bc5be2f076bd3f93ac81ac82b39806d6580"
METHODS = ("original", "direct", "line", "refine")
METRICS = (
    "scheduled", "scored", "executionError", "incomplete", "unaligned", "fallback", "unchanged",
    "exactProfessional", "closer", "farther", "equalDistance", "draftDistance", "outputDistance",
    "mappedSpans", "unmappedErrors", "outputTouched", "professionalTouched", "bothTouched", "sourceIssues",
)


def read(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular file")
    return path.read_bytes()


def inputs(data):
    # No manifest, annotations or reference translations are opened during preparation.
    raw = read(Path(data) / "tasks.jsonl")
    if sha256(raw).hexdigest() != TASKS_SHA256:
        raise ValueError("Unexpected task digest")
    tasks = [_decode(line) for line in raw.splitlines()]
    keyed(tasks)
    cases = []
    for task in tasks:
        source, draft = task["context"]
        chapter = task["metadata"]["chapter"]
        if (type(chapter) is not int or chapter < 1 or source["ref"] != "source-zh" or draft["ref"] != "p1"
                or any(not row["text"].strip() or len(row["text"].splitlines()) != 1 for row in (source, draft))):
            raise ValueError("Invalid single-segment task")
        identifier = digest(["external-v1", task["id"]])[:16]
        focus = dict(id=identifier, chapter=chapter, start=1, english=[draft["text"]], before=[], after=[])
        record = dict(id=identifier, first=1, last=1, first_cue=source["text"][:12],
                      last_cue=source["text"][-12:], confidence="clear", note="")
        cases.append(align(focus, [source["text"]], record, []))
    keyed(cases)
    if len(cases) != 120 or len({c["chapter"] for c in cases}) != 120:
        raise ValueError("Expected 120 distinct documents")
    return tasks, cases


def prepare(data, out):
    _, cases = inputs(data)
    save(Path(out) / "cases.jsonl", cases)
    return {"documents": len(cases)}


def records(tasks, cases, proposals):
    (method, rows), = versions(cases, [proposals]).items()
    if method not in METHODS:
        raise ValueError("Unknown method")
    for task, case in zip(tasks, cases, strict=True):
        row = rows[case["id"]]
        status = row["status"]
        if method == "original" and status != "unchanged":
            raise ValueError("Modified original control")
        # The editor actually returned the original as its invalid-layout fallback.
        # Keep the failure visible even when the copied draft matches the reference.
        status = {"invalid": "fallback", "withheld": "incomplete"}.get(status, status)
        if status not in ("unchanged", "edited", "fallback", "incomplete"):
            raise ValueError("Unexpected proposal status")
        yield {
            "task": task, "targetId": method, "trial": 0, "components": [], "score": None, "safetyFailures": [],
            "response": {"protocolVersion": 1, "taskId": task["id"], "text": row["english"][0],
                         "metadata": {"status": status, "proposalStatus": row["status"]}},
        }


def aggregate(groups):
    result = {}
    for group, expected in (("all", 120), ("kept", 60), ("changed", 60)):
        row = groups[group]
        values = {name: row.get(name, 0) for name in METRICS}
        if (any(type(n) is not int or n < 0 for n in values.values()) or values["scheduled"] != expected
                or sum(values[k] for k in ("scored", "executionError", "unaligned", "incomplete")) != expected
                or sum(values[k] for k in ("closer", "farther", "equalDistance")) != values["scored"]):
            raise ValueError("Invalid stratum counts")
        result[group] = values
    if any(result["all"][k] != result["kept"][k] + result["changed"][k] for k in METRICS):
        raise ValueError("Mismatched stratum totals")
    return result


def score(data, cases, proposals, out):
    data, out = Path(data), Path(out)
    tasks, expected = inputs(data)
    supplied = match(expected, [_decode(line) for line in read(cases).splitlines()])
    if digest(supplied) != digest(expected):
        raise ValueError("Cases differ from the frozen tasks")
    manifest = _decode(read(data / "manifest.json"))
    if (manifest["archive"] != wmt.ARCHIVE_SHA256 or manifest["version"] != 1
            or manifest["sha256"] != {"tasks.jsonl": TASKS_SHA256, "key.json": KEY_SHA256}
            or sha256(read(data / "key.json")).hexdigest() != KEY_SHA256):
        raise ValueError("Unrecognized release or evaluation key")
    rows = [_decode(line) for line in read(proposals).splitlines()]
    path = out / "records.jsonl"
    save(path, list(records(tasks, expected, rows)))
    result = aggregate(wmt.analyze(data, path)["groups"])
    save(out / "summary.json", [result])
    return result


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check the pinned transfer files, cases, proposals and private destination")


def main():
    parser = Parser(prog="external.py", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "score"):
        sub = commands.add_parser(command)
        names = ("data", "out") if command == "prepare" else ("data", "out", "cases", "proposals")
        for name in names:
            sub.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        result = prepare(args.data, args.out) if args.command == "prepare" else score(
            args.data, args.cases, args.proposals, args.out)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, InferenceError, OSError, RecursionError):
        parser.error("Invalid transfer inputs")
    print(compact(result))


if __name__ == "__main__":
    main()
