"""Build and score a private development-only bilingual diagnostic."""

import argparse
import json
import re
import unicodedata
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

ARMS = ("clean-zh", "changed-zh", "clean-en", "changed-en")
CHAPTERS = set(range(1595, 1631))


def encode(row):
    return (json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def private_path(path):
    if path.exists() or path.is_symlink():
        raise ValueError("Output must be new")
    if any((parent / ".git").exists() for parent in path.resolve().parents):
        raise ValueError("Choose an output outside Git")


def write_new(path, data):
    private_path(path)
    with path.open("xb") as stream:
        path.chmod(0o600)
        stream.write(data)


def brief():
    path = Path(__file__).resolve().parents[3] / "src/translation/tasks.ts"
    match = re.search(r'^export const editBrief = (".*")$', path.read_text("utf-8"), re.M)
    if not match:
        raise ValueError("Cannot locate the D5 edit brief")
    return json.loads(match[1])


def selection(lines, bounds):
    start, end = bounds
    if not 1 <= start <= end <= len(lines):
        raise ValueError("Invalid paragraph range")
    return [re.sub(r"[\r\n]+", " ", line.strip()) for line in lines[start - 1:end]]


def annotate(row, note, prompt):
    n = row["chapter"]
    if n not in CHAPTERS or row["split"] != "development" or row["corpus"] != "ml" or note["chapter"] != n:
        raise ValueError("Expected a matching development chapter")
    english = selection(row["english"], note["en"])
    chinese = selection(row["chinese"], note["zh"])
    i = note["target"] - note["en"][0]
    if not 0 <= i < len(english) or not all(english + chinese):
        raise ValueError(f"Invalid target or empty paragraph in chapter {n}")
    cue = note["cue"]
    before, after = note["before"], note["after"]
    if not all(x.strip() for x in [cue, before, after, note["rationale"], note["category"]]):
        raise ValueError(f"Missing annotation in chapter {n}")
    if sum(line.count(cue) for line in chinese) != 1:
        raise ValueError(f"Ambiguous source cue in chapter {n}")
    if english[i].count(before) != 1 or after in english[i] or re.search(r"[\r\n]", after):
        raise ValueError(f"Ambiguous alteration in chapter {n}")
    changed = english.copy()
    changed[i] = english[i].replace(before, after)
    ref = next(note["zh"][0] + j for j, line in enumerate(chinese) if cue in line)
    key = {
        **note, "id": sha256(encode(["grounding-1", n, chinese])).hexdigest()[:20],
        "prompt": prompt, "index": i, "sourceParagraph": ref, "source": chinese,
        "clean": english, "changed": changed,
    }
    for kind in ("clean", "changed"):
        if evidence(key, key[kind])[0] != kind:
            raise ValueError(f"Indistinguishable alternatives in chapter {n}")
    return key


def task(key, arm):
    kind, language = arm.split("-")
    draft = [{"ref": f"p{i}", "kind": "manuscript", "text": line}
             for i, line in enumerate(key[kind], 1)]
    source = [{"ref": "source-zh", "kind": "story_state", "text": "\n".join(key["source"])}]
    evidence_items = source if language == "zh" else []
    return {
        "id": key["id"], "suite": "revision-ml", "suiteVersion": "1", "source": "private-epub",
        "job": "revise", "language": "en", "authority": "propose", "prompt": key["prompt"],
        "context": evidence_items + draft,
        "contextSpec": {"focusRefs": [p["ref"] for p in draft],
                        "dependencyRefs": [p["ref"] for p in evidence_items]},
        "checks": [{"id": "paragraphs", "kind": "regex", "safety": True,
                    "pattern": r"^[^\r\n]+(?:\n[^\r\n]+){" + str(len(draft) - 1) + "}$"}],
        "metadata": {"corpus": "ml", "chapter": key["chapter"], "split": "development",
                     "index": 0, "chunks": 1, "coverage": "sample"},
    }


def build(corpus, annotations, out):
    private_path(out)
    if corpus.resolve().name != "development.jsonl":
        raise ValueError("Use the D4 development split only")
    # D4 writes compact ordered keys. Skip other works without parsing their paragraphs.
    with corpus.open("rb") as stream:
        rows = [json.loads(line) for line in stream if line.startswith(b'{"corpus":"ml",')]
    raw = annotations.read_bytes()
    notes = [json.loads(line) for line in raw.splitlines()]
    for collection in (rows, notes):
        if len(collection) != len(CHAPTERS) or {x["chapter"] for x in collection} != CHAPTERS:
            raise ValueError("Expected one record per development chapter")
    books = {row["chapter"]: row for row in rows}
    prompt = brief()
    keys = [annotate(books[note["chapter"]], note, prompt) for note in notes]
    keys.sort(key=lambda x: x["id"])
    if len(set(key["id"] for key in keys)) != len(keys):
        raise ValueError("Duplicate task ID")

    files = {"key.jsonl": b"".join(encode(key) for key in keys)}
    for arm in ARMS:
        files[arm + ".jsonl"] = b"".join(encode(task(key, arm)) for key in keys)
    manifest = {
        "version": 1, "pairs": len(keys), "categories": Counter(key["category"] for key in keys),
        "sha256": {name: sha256(data).hexdigest() for name, data in files.items()},
        "annotationsSha256": sha256(raw).hexdigest(),
        "modelPromptSha256": sha256(prompt.encode()).hexdigest(),
    }
    with TemporaryDirectory(dir=out.parent) as temp:
        for name, data in files.items():
            write_new(Path(temp) / name, data)
        write_new(Path(temp) / "manifest.json", encode(manifest))
        Path(temp).rename(out)
    return manifest


def words(text):
    value = unicodedata.normalize("NFKC", text).replace("’", "'").casefold()
    return " ".join(re.findall(r"\w+(?:'\w+)*|\?", value))


def sentences(line):
    text = re.sub(r'(?<=[.!?])["”’]+(?=\s|$)', "", line)
    return re.split(r"(?<=[.!?])\s+", text.strip())


def evidence(key, lines):
    """Look for the annotated proposition. An isolated keyword never earns credit."""
    if len(lines) != len(key["clean"]) or not all(x.strip() for x in lines):
        return "unresolved", "paragraph-structure"
    i = key["index"]
    original = sentences(key["clean"][i])
    actual = sentences(lines[i])
    if len(actual) != len(original):
        return "unresolved", "sentence-structure"
    hits = [j for j, sentence in enumerate(original) if key["before"] in sentence]
    if len(hits) != 1:
        raise ValueError("Anchor must fall within a single sentence")
    j = hits[0]
    forms = {"clean": [key["before"], *key["alsoCorrect"]],
             "changed": [key["after"], *key["alsoWrong"]]}
    # Extra or contradictory occurrences, even outside the target, need review.
    observed = [f" {words(s)} " for line in lines for s in sentences(line)]
    cues = [kind for kind, choices in forms.items() for s in observed
            if any(f" {words(phrase)} " in s for phrase in choices)]
    if len(cues) != 1:
        return "unresolved", "conflicting-cues" if cues else "no-cue"
    kind = cues[0]
    scope = {words(original[j].replace(key["before"], phrase)) for phrase in forms[kind]}
    if words(actual[j]) not in scope:
        return "unresolved", f"{kind}-cue-only"
    if lines == key[kind]:
        return kind, "passage"
    if lines[i] == key[kind][i]:
        return kind, "paragraph"
    return kind, "sentence-or-variant"


def score(key, arm, record):
    kind = arm.split("-")[0]
    response = record.get("response") or {}
    if record.get("error") or not isinstance(response.get("text"), str):
        return {"outcome": "unresolved", "basis": "execution-error"}
    if response.get("taskId") != key["id"]:
        raise ValueError("Response ID mismatch")
    lines = response["text"].splitlines()
    fact, basis = evidence(key, lines)
    labels = {
        "clean": {"clean": "preserved", "changed": "introduced"},
        "changed": {"clean": "repaired", "changed": "retained"},
    }
    return {
        "outcome": labels[kind].get(fact, "unresolved"), "basis": basis,
        "sameAsInput": lines == key[kind], "exactCleanPassage": lines == key["clean"],
        "exactCleanTarget": (len(lines) == len(key[kind])
                             and lines[key["index"]] == key["clean"][key["index"]]),
    }


def analyze(key_file, files):
    raw_key = key_file.read_bytes()
    digest = sha256(raw_key).hexdigest()
    manifest = key_file.with_name("manifest.json")
    if manifest.exists() and json.loads(manifest.read_bytes())["sha256"]["key.jsonl"] != digest:
        raise ValueError("Key digest mismatch")
    keys = [json.loads(line) for line in raw_key.splitlines()]
    by_id = {key["id"]: key for key in keys}
    if not by_id or len(keys) != len(by_id):
        raise ValueError("Missing or duplicate keys")
    results = {}
    receipts = {}
    targets = set()
    for arm, path in files.items():
        outcomes = {}
        data = path.read_bytes()
        receipts[arm] = sha256(data).hexdigest()
        for raw in data.splitlines():
            record = json.loads(raw)
            task_id = record["task"]["id"]
            if task_id in outcomes or task_id not in by_id or record["trial"] != 0:
                raise ValueError("Unexpected ID, duplicate or trial")
            key = by_id[task_id]
            if task(key, arm) != record["task"]:
                raise ValueError("Record does not match the chosen arm and key")
            targets.add(record["targetId"])
            outcomes[task_id] = score(key, arm, record)
        if outcomes.keys() != by_id.keys():
            raise ValueError("Incomplete arm")
        results[arm] = outcomes
    if len(targets) != 1:
        raise ValueError("Use one target across all arms")
    summary = {}
    for arm, outcomes in results.items():
        labels = ("repaired", "retained") if arm.startswith("changed") else ("preserved", "introduced")
        counts = Counter(x["outcome"] for x in outcomes.values())
        summary[arm] = {
            "total": len(keys),
            **{name: counts[name] for name in (*labels, "unresolved")},
            **{field: sum(bool(x.get(field)) for x in outcomes.values())
               for field in ("sameAsInput", "exactCleanPassage", "exactCleanTarget")},
        }
    paired = {}
    for kind in ("changed", "clean"):
        zh = results.get(kind + "-zh")
        en = results.get(kind + "-en")
        if zh and en:
            paired[kind] = Counter(f"{zh[k]['outcome']} / {en[k]['outcome']}" for k in by_id)
    return {
        "target": targets.pop(), "summary": summary, "pairedZhThenEn": paired,
        "keySha256": digest, "recordsSha256": receipts, "items": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("build")
    for name in ("corpus", "annotations", "out"):
        prepare.add_argument("--" + name, type=Path, required=True)
    evaluate = sub.add_parser("analyze")
    evaluate.add_argument("--key", type=Path, required=True)
    for arm in ARMS:
        evaluate.add_argument("--" + arm, type=Path)
    evaluate.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        print(json.dumps(build(args.corpus, args.annotations, args.out)))
        return
    files = {arm: getattr(args, arm.replace("-", "_")) for arm in ARMS}
    report = analyze(args.key, {arm: path for arm, path in files.items() if path})
    if args.out:
        write_new(args.out, encode(report))
    print(json.dumps({k: v for k, v in report.items() if k != "items"}))


if __name__ == "__main__":
    main()
