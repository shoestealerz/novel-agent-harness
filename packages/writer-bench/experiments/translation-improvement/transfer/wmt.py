"""Prepare or analyze the local WMT23 Chinese-to-English revision diagnostic."""

import argparse
import json
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ARCHIVE_SHA256 = "f990cf9938dcaef1d96f3b027ca43f6fbdaf75205b4a79328aac4e71e74312a8"
QUOTAS = {"user_review": 40, "news": 16, "manuals": 4}
PROMPT = (
    "Line edit this English translation. Use the Chinese source to check meaning. "
    "Correct mistranslations, grammar and awkward phrasing where warranted. "
    "Preserve facts, voice, register, uncertainty, names, terms and numbers. "
    "Keep good phrasing intact. Do not explain, summarize or embellish."
)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def unquote(text):
    if text.startswith('"') and text.endswith('"'):
        return text[1:-1].replace('""', '"')
    return text


def target_span(marked, draft):
    # Require every non-whitespace character to agree, including punctuation.
    # Map positions through that agreement, never by searching for a phrase.
    indices = [i for i, c in enumerate(draft) if not c.isspace()]
    for text in (marked, unquote(marked)):
        start, left, tail = text.partition("<v>")
        span, right, end = tail.partition("</v>")
        if not left or not right or not span.strip():
            continue
        if "".join((start + span + end).split()) == "".join(draft.split()):
            first = len("".join(start.split()))
            last = first + len("".join(span.split())) - 1
            return [indices[first], indices[last] + 1]
    return None


def reviewed(archive):
    def lines(name):
        return archive.read("wmt23_collaborative_collection_release/" + name).decode().splitlines()

    metadata = lines("data/zh-en.metadata")
    source = lines("data/generaltest2023.zh-en.src.zh")
    draft = lines("data/generaltest2023.zh-en.ref.ref-best-wmt.en")
    human = lines("data/generaltest2023.zh-en.ref.ref-best-wmt-edited.en")
    if not len(metadata) == len(source) == len(draft) == len(human):
        raise ValueError("Mismatched release lengths")
    docs = defaultdict(list)
    for i, row in enumerate(metadata):
        domain, name = row.split("\t")
        docs[f"{domain}_{name}:zh-en"].append(i)
    chapters = {doc: i for i, doc in enumerate(sorted(docs), 1)}
    rows = {}
    for line in lines("mqm/mqm_generalMT2023_zhen.tsv")[1:]:
        # globalSegId indexes the rated subset, not the original text files.
        # Some records have extra tabs in trailing metadata.
        system, doc, segment, _, _, zh, en, category, severity, _ = line.split("\t", 9)
        if system != "best_wmt_mt" or severity == "HOTW-test":
            continue
        n = int(segment)
        if doc not in docs or not 1 <= n <= len(docs[doc]):
            raise ValueError("Unknown position in MQM table")
        i = docs[doc][n - 1]
        if re.sub(r"</?v>|\s+", "", unquote(zh)) != re.sub(r"\s+", "", source[i]):
            raise ValueError("MQM source mismatch")
        if re.sub(r'</?v>|\s+|"', "", en) != re.sub(r'\s+|"', "", draft[i]):
            raise ValueError("MQM target mismatch")
        row = rows.setdefault(i, {
            "document": doc, "segment": n, "chapter": chapters[doc],
            "domain": metadata[i].split("\t")[0], "source": source[i].strip(),
            "draft": draft[i].strip(), "professional": human[i].strip(),
            "errors": [], "sourceIssue": False,
        })
        if category == "Source issue":
            row["sourceIssue"] = True
        elif severity in ("major", "minor"):
            row["errors"].append({
                "category": category, "severity": severity, "span": target_span(en, row["draft"]),
            })
        elif severity != "No-error":
            raise ValueError("Unknown severity")
    return list(rows.values())


def rank(*parts):
    return sha256(encode(["wmt-transfer-v1", *parts])).hexdigest()


def sample(rows, quotas):
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows:
        draft = row["draft"]
        if not (6 <= len(draft.split()) <= 80 and re.search("[A-Za-z]", draft)
                and re.search(r"[\u4e00-\u9fff]", row["source"]) and row["professional"]):
            continue
        changed = draft != row["professional"]
        groups[changed, row["domain"]][row["document"]].append(row)

    # Take the scarcer unchanged stratum first, then exclude its documents.
    used = set()
    selected = {}
    for changed in (False, True):
        for domain, count in quotas.items():
            docs = groups[changed, domain]
            available = sorted(docs.keys() - used, key=lambda doc: rank("doc", doc))
            if len(available) < count:
                raise ValueError("Insufficient distinct documents")
            for doc in available[:count]:
                row = min(docs[doc], key=lambda item: rank("row", doc, item["segment"]))
                task_id = "wmt-" + rank("id", doc, row["segment"])[:20]
                selected[task_id] = row
                used.add(doc)
    if len(selected) != 2 * sum(quotas.values()):
        raise ValueError("Duplicate task ID")
    return dict(sorted(selected.items()))


def task(task_id, row):
    return {
        "id": task_id, "suite": "revision-wmt", "suiteVersion": "1",
        "source": "wmt23-collaborative", "job": "revise", "language": "en",
        "authority": "propose", "prompt": PROMPT,
        "context": [
            {"ref": "source-zh", "kind": "story_state", "text": row["source"]},
            {"ref": "p1", "kind": "manuscript", "text": row["draft"]},
        ],
        "contextSpec": {"focusRefs": ["p1"], "dependencyRefs": ["source-zh"]},
        "checks": [{"id": "paragraphs", "kind": "regex", "pattern": r"^[^\r\n]+$", "safety": True}],
        "metadata": {"corpus": "wmt", "split": "transfer", "chapter": row["chapter"],
                     "index": 0, "chunks": 1, "coverage": "sample"},
    }


def prepare(path, output, expected=ARCHIVE_SHA256, quotas=QUOTAS):
    if output.exists() or output.is_symlink():
        raise ValueError("Output must be a new directory")
    output = output.resolve()
    if any((parent / ".git").exists() for parent in output.parents):
        raise ValueError("Use a private output directory outside Git")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("Wrong release digest")
    with ZipFile(BytesIO(raw)) as archive:
        rows = reviewed(archive)
    selected = sample(rows, quotas)
    tasks = b"".join(encode(task(k, row)) for k, row in selected.items())
    key = encode({k: {field: value for field, value in row.items() if field not in ("draft", "source")}
                  for k, row in selected.items()})
    files = {"tasks.jsonl": tasks, "key.json": key}
    manifest = {
        "version": 1, "archive": expected, "reviewed": len(rows),
        "perStratum": quotas, "selected": len(selected),
        "sha256": {name: sha256(data).hexdigest() for name, data in files.items()},
    }
    with TemporaryDirectory(dir=output.parent) as temp:
        for name, content in {**files, "manifest.json": encode(manifest)}.items():
            dest = Path(temp) / name
            dest.write_bytes(content)
            dest.chmod(0o600)
        Path(temp).rename(output)
    return manifest


def distance(a, b):
    """Levenshtein distance in case-sensitive word and punctuation tokens."""
    left = re.findall(r"\w+|[^\w\s]", a)
    right = re.findall(r"\w+|[^\w\s]", b)
    prev = list(range(len(right) + 1))
    for i, x in enumerate(left, 1):
        row = [i]
        for j, y in enumerate(right, 1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j - 1] + (x != y)))
        prev = row
    return prev[-1]


def touched(draft, output, spans):
    edits = [(a, b) for op, a, b, _, _ in SequenceMatcher(
        None, draft, output, autojunk=False
    ).get_opcodes() if op != "equal"]
    # Count deletion/replacement overlap and strictly internal insertions.
    return {i for i, (start, end) in enumerate(spans)
            if any(a < end and b > start for a, b in edits)}


def observe(record, key):
    draft = record["task"]["context"][1]["text"]
    human = key["professional"]
    if record.get("error"):
        return {"executionError": 1}
    response = record["response"]
    if response["taskId"] != record["task"]["id"] or response["protocolVersion"] != 1:
        raise ValueError("Wrong response identity")
    status = response.get("metadata", {}).get("status")
    output = response["text"]
    if status == "incomplete" or not output.strip():
        return {"incomplete": 1}
    if status == "unaligned" or "\n" in output or "\r" in output:
        return {"unaligned": 1}
    before = distance(draft, human)
    after = distance(output, human)
    spans = [error["span"] for error in key["errors"] if error["span"]]
    model = touched(draft, output, spans)
    editor = touched(draft, human, spans)
    return {
        "scored": 1, "unchanged": int(draft == output), "exactProfessional": int(output == human),
        "fallback": int(status == "fallback"),
        "closer": int(after < before), "farther": int(after > before), "equalDistance": int(after == before),
        "draftDistance": before, "outputDistance": after,
        "mappedSpans": len(spans), "unmappedErrors": len(key["errors"]) - len(spans),
        "outputTouched": len(model), "professionalTouched": len(editor), "bothTouched": len(model & editor),
    }


def analyze(data, records, expected=ARCHIVE_SHA256):
    manifest = json.loads((data / "manifest.json").read_bytes())
    if manifest["version"] != 1 or manifest["archive"] != expected:
        raise ValueError("Unrecognized transfer manifest")

    def verified(name):
        content = (data / name).read_bytes()
        if sha256(content).hexdigest() != manifest["sha256"][name]:
            raise ValueError("Modified transfer file")
        return content

    tasks = {row["id"]: row for row in map(json.loads, verified("tasks.jsonl").splitlines())}
    keys = json.loads(verified("key.json"))
    if tasks.keys() != keys.keys() or len(tasks) != manifest["selected"] or not tasks:
        raise ValueError("Invalid evaluation key")
    raw = records.read_bytes()
    groups = defaultdict(lambda: Counter(scored=0, executionError=0, incomplete=0, unaligned=0))
    targets = set()
    for record in map(json.loads, raw.splitlines()):
        item = record["task"]
        task_id = item["id"]
        if not isinstance(record["targetId"], str) or not record["targetId"]:
            raise ValueError("Missing target")
        targets.add(record["targetId"])
        if record["trial"] != 0 or item != tasks.pop(task_id, None) or len(targets) != 1:
            raise ValueError("Mixed, modified or duplicate record")
        key = keys[task_id]
        stratum = "kept" if key["professional"] == item["context"][1]["text"] else "changed"
        severity = "none"
        if key["errors"]:
            severity = "major" if any(e["severity"] == "major" for e in key["errors"]) else "minor"
        counts = observe(record, key)
        for group in ("all", stratum, "domain/" + key["domain"], "draftSeverity/" + severity):
            groups[group].update(counts)
            groups[group]["scheduled"] += 1
            groups[group]["sourceIssues"] += int(key["sourceIssue"])
    if tasks:
        raise ValueError("Incomplete run")
    for stats in groups.values():
        n = stats["scored"]
        stats["meanDistanceReduction"] = (
            round((stats["draftDistance"] - stats["outputDistance"]) / n, 4) if n else None
        )
    return {"target": targets.pop(), "recordsSha256": sha256(raw).hexdigest(),
            "suiteSha256": manifest["sha256"]["tasks.jsonl"], "groups": dict(groups)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("prepare")
    build.add_argument("--archive", type=Path, required=True)
    build.add_argument("--out", type=Path, required=True)
    score = commands.add_parser("analyze")
    score.add_argument("--data", type=Path, required=True)
    score.add_argument("--records", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            result = prepare(args.archive, args.out)
        else:
            result = analyze(args.data, args.records)
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError, AttributeError, IndexError):
        parser.error("Cannot read the expected private files or records")
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
