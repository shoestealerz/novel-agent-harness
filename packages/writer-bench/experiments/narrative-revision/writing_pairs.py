"""Prepare the two registered English writing panels without revealing preference labels."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from uuid import UUID

import bootstrap
from protocol import compact, digest, keyed, private_dir, save

RELEASE = {
    "WP_bench_english-1.json": "49a952b788d8239efd07cb4cfd048b7c84cb9159a9e65c26784918d65960c4b7",
    "WP_bench_english-2.json": "24352761e3e55c034bf57d341ae02be561820a94df92f41cfac796fab1a5cc18",
}
GENRES = {"仙侠小说": "xianxia", "武侠小说": "wuxia", "玄幻小说": "xuanhuan"}
MATCHED = {
    "古装小说", "小说-故事", "科幻故事", "奇幻-魔幻故事", "悬疑-推理故事", "日常故事",
    "情感故事", "游戏小说", "历史故事", "军事小说", "体育小说", "童话-寓言",
}


def read(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("Unexpected English preference release")
    rows = json.loads(raw)
    if not isinstance(rows, list) or len(rows) != 600:
        raise ValueError("Incomplete English preference file")
    return rows


def response(entry):
    if not isinstance(entry, dict) or type(entry.get("score")) is not int or not 0 <= entry["score"] <= 3:
        raise ValueError("Expected an integer writing score from zero through three")
    text = entry.get("response")
    if not isinstance(text, str) or not text.strip() or "\0" in text:
        raise ValueError("Expected a complete English response")
    return text.replace("\r\n", "\n")


def select(rows):
    panels = {"genre": [], "matched": []}
    for position, row in enumerate(rows, 1):
        if not isinstance(row, dict) or any(
            not isinstance(row.get(k), str) or not row[k].strip() for k in ("prompt_id", "prompt", "tag")
        ):
            raise ValueError("Invalid writing metadata")
        prompt_id = UUID(row["prompt_id"])
        tag = row["tag"]
        chosen = response(row.get("chosen"))
        rejected = response(row.get("rejected"))
        a, b = len(chosen.split()), len(rejected.split())
        if tag in GENRES:
            panel = "genre"
        elif tag in MATCHED and 10 * max(a, b) <= 11 * min(a, b):
            panel = "matched"
        else:
            continue
        gap = row["chosen"]["score"] - row["rejected"]["score"]
        if gap <= 0:
            raise ValueError("Expected a strict preference")
        identifier = digest([position, chosen, rejected, tag])[:20]
        panels[panel].append((identifier, prompt_id, row["prompt"], tag, chosen, rejected, a, b, gap))
    return panels


def assemble(pairs):
    documents, prompts, responses = {}, {}, set()
    cases, reference, contrast, keys = [], [], [], []
    for identifier, prompt_id, prompt, tag, chosen, rejected, a, b, gap in pairs:
        text, chapter = documents.setdefault(prompt_id, (prompt, len(documents) + 1))
        if prompt != text or prompts.setdefault(prompt, prompt_id) != prompt_id:
            raise ValueError("Inconsistent prompt identity")
        if chosen == rejected or chosen in responses or rejected in responses:
            raise ValueError("Duplicate panel response")
        responses.update((chosen, rejected))
        case = dict(id=identifier, chapter=chapter, start=1, before=[], after=[], chinese=[],
                    zh_start=1, zh_focus=[1, 0], english=[chosen], terms=[])
        cases.append(case)
        # Independent works may have different numbers of paragraph breaks.
        binding = dict(id=identifier, input=digest(case))
        reference.append(dict(**binding, method="reference", status="unchanged", english=[chosen], changed=0))
        contrast.append(dict(**binding, method="contrast", status="edited", english=[rejected], changed=1))
        keys.append(dict(id=identifier, chapter=chapter, genre=GENRES.get(tag, "other"),
                         chosen_words=a, rejected_words=b, gap=gap))
    keyed(cases)
    return cases, reference, contrast, keys


def write(rows, out):
    panels = {name: assemble(pairs) for name, pairs in select(rows).items()}
    counts = {}
    for name, (_, _, _, keys) in panels.items():
        genres = Counter(row["genre"] for row in keys)
        prompts = len({row["chapter"] for row in keys})
        longer = sum(row["chosen_words"] > row["rejected_words"] for row in keys)
        expected = ({"xianxia": 22, "wuxia": 22, "xuanhuan": 26}, 21, 64) if name == "genre" else (
            {"other": 37}, 32, 19)
        if (genres, prompts, longer) != expected:
            raise ValueError("Unexpected English preference cohort")
        counts[name] = dict(pairs=len(keys), prompts=prompts, chosen_longer=longer)

    root = private_dir(out)
    for name, (cases, reference, contrast, keys) in panels.items():
        folder = root / name
        if any(path.is_symlink() for path in (folder, folder / "reference", folder / "contrast")):
            raise ValueError("Linked panel directory")
        save(folder / "cases.jsonl", cases)
        save(folder / "reference/proposals.jsonl", reference)
        save(folder / "contrast/proposals.jsonl", contrast)
        save(folder / "key.jsonl", keys)
    return counts


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        rows = [row for name, expected in RELEASE.items() for row in read(args.data / name, expected)]
        print(compact(write(rows, args.out)))
    except (ValueError, TypeError, OSError, RuntimeError):
        cli.error("Check the two pinned English files and private output directory")


if __name__ == "__main__":
    main()
