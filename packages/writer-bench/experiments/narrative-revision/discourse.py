"""Lock one independent English draft per registered Chinese document."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import bootstrap
from baseline import resume
from cases import align, windows
from inference import _check
from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, digest, keyed, object_schema
from protocol import options, private_dir, save, trials

RELEASE = "ed6c553b35149e7dcd8bed800bc0c87d99758fe8d1aef43c5af0fe90924bc643"
LENGTHS = {26: 28, 79: 24, 1: 4, 51: 11, 86: 12}
BRIEF = (
    "Translate the complete Chinese text into natural, faithful English. Read it as one work, "
    "preserving the writer's voice and the meaning of each passage. Keep the supplied ID. "
    "Return exactly one nonempty English paragraph per numbered source line, in order, with the "
    "same number. Keep each translation on one line. Do not merge or split lines or add commentary. "
    + DATA_RULE + "\n"
)


def sources(path):
    """Return only the five registered Chinese texts after verifying the entire release."""
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != RELEASE:
        raise ValueError("Unexpected DiscoX release")
    return select(json.loads(raw))


def select(rows):
    if not isinstance(rows, list) or len(rows) != 200:
        raise ValueError("Incomplete release")
    index = {}
    for row in rows:
        key = row.get("prompt_id") if isinstance(row, dict) else None
        if not isinstance(key, str) or not key or key in index:
            raise ValueError("Invalid or duplicate task ID")
        index[key] = row
    selected = {}
    for number, count in LENGTHS.items():
        text = index.get(str(number), {}).get("ori_text")
        if not isinstance(text, str):
            raise ValueError("Missing source")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if len(lines) != count or not valid_lines(lines):
            raise ValueError("Changed source layout")
        selected[number] = lines
    return selected


def valid_lines(lines):
    return isinstance(lines, list) and bool(lines) and all(
        isinstance(s, str) and s.strip() and "\0" not in s and s.splitlines() == [s] for s in lines
    )


def aligned(chapter):
    """Map each full-coverage English window back to the same numbered source lines."""
    number = chapter.get("chapter") if isinstance(chapter, dict) else None
    if type(number) is not int or number < 1:
        raise ValueError("Invalid document number")
    en, zh = chapter.get("english"), chapter.get("chinese")
    if not valid_lines(en) or not valid_lines(zh) or len(en) != len(zh):
        raise ValueError("Expected a complete one-to-one paragraph map")
    cases = []
    for start, end in windows(en, budget=165):
        identifier = digest(["discourse-1", number, start, end])[:20]
        focus = {
            "id": identifier, "chapter": number, "start": start + 1, "english": en[start:end],
            "before": en[max(0, start - 2):start], "after": en[end:end + 2],
        }
        record = {
            "id": identifier, "first": start + 1, "last": end, "confidence": "clear", "note": "",
            "first_cue": zh[start][:12].strip(), "last_cue": zh[end - 1][-12:].strip(),
        }
        cases.append(align(focus, zh, record, []))
    return cases


def run(texts, args, runner=None):
    if texts.keys() != LENGTHS.keys() or not 0 <= args.retry_failed <= 4:
        raise ValueError("Invalid sample or retry limit")
    cards, jobs = [], []
    for number, count in LENGTHS.items():
        lines = texts[number]
        if not valid_lines(lines) or len(lines) != count:
            raise ValueError("Invalid source coverage")
        card = {"id": digest(["draft-1", lines])[:20], "chinese": list(enumerate(lines, 1))}
        schema = object_schema(id=STRING, english={
            **array_schema(object_schema(number=INTEGER, text=STRING)), "minItems": count, "maxItems": count,
        })
        cards.append(card)
        jobs.append((BRIEF + compact(card), schema))
    keyed(cards)
    root = private_dir(args.out)
    if (root / "calls").is_symlink():
        raise ValueError("Linked calls directory")
    if (root / "chapters.jsonl").exists() or (root / "cases.jsonl").exists():
        if not all((root / name).is_file() for name in ("plan.json", "usage.json")):
            raise ValueError("Missing completed run metadata")

    answers = trials(args, jobs, runner or resume)
    chapters, cases = [], []
    for number, card, (_, schema), answer in zip(LENGTHS, cards, jobs, answers, strict=True):
        _check(schema, answer)
        if answer["id"] != card["id"] or any(
            line["number"] != n for n, line in enumerate(answer["english"], 1)
        ):
            raise ValueError("Incorrect draft identity or line order")
        chapter = {
            "chapter": number, "english": [line["text"] for line in answer["english"]],
            "chinese": texts[number],
        }
        cases.extend(aligned(chapter))
        chapters.append(chapter)
    keyed(cases)
    save(root / "chapters.jsonl", chapters)
    save(root / "cases.jsonl", cases)
    return chapters, cases


def main():
    cli = options(argparse.ArgumentParser(description=__doc__))
    cli.add_argument("--data", type=Path, required=True)
    cli.set_defaults(model="gpt-6.2-astra", effort="high")
    args = cli.parse_args()
    try:
        chapters, cases = run(sources(args.data), args)
    except (ValueError, RuntimeError, OSError):
        cli.error("Check the pinned release, private directory and translation receipts")
    print(compact({"documents": len(chapters), "paragraphs": sum(len(c["english"]) for c in chapters),
                   "windows": len(cases)}))


if __name__ == "__main__":
    main()
