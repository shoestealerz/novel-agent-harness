"""Check every Chinese paragraph against a complete English chapter in two independent readings."""
import argparse
from collections import Counter
from pathlib import Path

import bootstrap
import chapter
import evidence
from baseline import resume
from context_window import context
from inference import _check
from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, digest, groups, match, object_schema
from protocol import options, private_dir, save, trials
from reader import versions
from verify import _rows

STATUSES = ("present", "partial", "omitted", "note", "divider", "uncertain")
SCHEMA = object_schema(id=STRING, readings=array_schema(object_schema(
    number=INTEGER, status=dict(STRING, enum=list(STATUSES)), zh=STRING, en=STRING,
    first=INTEGER, last=INTEGER, after=INTEGER, reason=STRING,
)))
BRIEFS = {
    "locate": (
        "Locate the English counterpart of each focused Chinese paragraph. Search the entire translation. "
        "Use the surrounding sequence to distinguish repeated names, images and similar lines of dialogue. "
        "Check the middle of an exchange even if its beginning and end correspond. A neighboring action "
        "or the same character speaking about a different matter cannot account for this paragraph. "
    ),
    "recover": (
        "Read the English chapter first. For each focused Chinese paragraph, establish what an English "
        "reader can actually recover from the text, allowing idioms, compression and changes in order. "
        "Distinguish what the prose conveys from what you could supply from the Chinese. Can the reader "
        "recover this particular speech, thought, movement or fact? A plausible inference from a later "
        "reaction alone does not restore a missing speech. "
    ),
}
RULES = (
    "Both lists contain [number, text] pairs. Return the given id and one reading per Chinese number "
    "in focus only. Use present for meaning conveyed, partial for some meaning missing, omitted only "
    "for a whole missing narrative paragraph. A translation can merge or split paragraphs. Distinguish "
    "note (author or editorial aside outside the narrative), divider (formatting only), and uncertain "
    "(ambiguous evidence or location). Never propose edits. "
    "Copy a specific exact phrase from this Chinese paragraph in zh. For present or partial give the "
    "smallest inclusive English range first and last, and in en copy one exact phrase from one line in "
    "that range supporting the match. Otherwise use first=last=0 and en empty. Each quotation needs at "
    "least two letters, digits or Chinese characters, or the entire short line. For a divider copy the "
    "entire line. Do not add quotation marks. For omitted set after to the number of the English line "
    "immediately before the gap, 0 at the beginning or the final line number at the end. Consecutive "
    "omissions can share a gap. Use after=-1 for every other status. Give a brief specific reason for "
    "each judgment, explaining any missing content and the location of any gap. "
)


def edition(args):
    books = _rows(args.chapters)
    if not 1 <= len(books) <= 2:
        raise ValueError("Expected a current chapter and optional predecessor")
    for i, book in enumerate(books):
        number = book["chapter"]
        if type(number) is not int or number < 1 or i and number != books[i - 1]["chapter"] + 1:
            raise ValueError("Invalid chapter order")
        for field in ("english", "chinese"):
            lines = book[field]
            if not isinstance(lines, list) or not lines or any(
                not isinstance(s, str) or not s or s != s.strip() or chapter.UNSUPPORTED.search(s)
                or "\n" in s or "\r" in s for s in lines
            ):
                raise ValueError("Expected a complete plain text chapter")
    current = books[-1]
    english = current["english"]
    if (args.cases is None) != (args.proposals is None):
        raise ValueError("Supply both cases and proposals")
    if args.cases is not None:
        cases, proposals = _rows(args.cases), _rows(args.proposals)
        versions(cases, [proposals])
        for case in cases:
            context(case, current, budget=0)
            if case.get("alignment", {}).get("id", case["id"]) != case["id"]:
                raise ValueError("Mismatched alignment")
        # chapter.replacements expects a single chapter numbered 1. Validate the original
        # identities and evidence above before adapting an intake with a predecessor.
        local = [dict(case, chapter=1) for case in cases]
        bound = [dict(row, input=digest(case)) for case, row in zip(local, match(cases, proposals), strict=True)]
        english = chapter.replacements(english, local, bound)
    return {"english": english, "chinese": current["chinese"]}


def literal(cue, line):
    letters = sum(c.isalnum() for c in cue)
    return cue == cue.strip() and cue in line and (letters >= 2 or letters == 1 and cue == line)


def checked(item, english, chinese):
    status, first, last = item["status"], item["first"], item["last"]
    source = chinese[item["number"] - 1]
    zh, en, after = item["zh"], item["en"], item["after"]
    valid_source = zh == source if status == "divider" else literal(zh, source)
    explained = sum(c.isalnum() for c in item["reason"]) >= 4
    if status in ("present", "partial"):
        supported = 1 <= first <= last <= len(english) and any(
            literal(en, line) for line in english[first - 1:last]
        )
    else:
        supported = first == last == 0 and en == ""
    anchored = 0 <= after <= len(english) if status == "omitted" else after == -1
    if supported and anchored and valid_source and explained:
        return dict(item, after=after if status == "omitted" else None)
    return dict(number=item["number"], status="uncertain", zh=zh if valid_source else "", en="",
                first=0, last=0, after=None, reason="The supplied evidence or explanation failed validation.")


def assess(args, name, data, binding, runner):
    folder = args.out / name
    if (args.out / "coverage.jsonl").exists() or (args.out / "summary.json").exists():
        if not all((folder / file).is_file() for file in ("plan.json", "usage.json")):
            raise ValueError("Missing completed stage")
    order = ("chinese", "english") if name == "locate" else ("english", "chinese")
    full = {field: list(enumerate(data[field], 1)) for field in order}
    requests = []
    for focus in groups(list(range(1, len(data["chinese"]) + 1)), 12):
        key = digest(["coverage-1", name, binding, focus])[:20]
        requests.append(dict(id=key, **full, focus=focus))
    jobs = [(BRIEFS[name] + RULES + DATA_RULE + "\n" + compact(card), SCHEMA) for card in requests]
    stage = argparse.Namespace(**{**vars(args), "out": folder})
    answers = trials(stage, jobs, runner or resume)
    readings = []
    for card, answer in zip(requests, answers, strict=True):
        _check(SCHEMA, answer)
        items = sorted(answer["readings"], key=lambda r: r["number"])
        if answer["id"] != card["id"] or [item["number"] for item in items] != card["focus"]:
            raise ValueError("Mismatched coverage response")
        readings.extend(checked(item, **data) for item in items)
    return readings


def combine(first, second):
    status = first["status"]
    if status != second["status"] or first["after"] != second["after"]:
        return "uncertain"
    if status in ("present", "partial") and max(first["first"], second["first"]) > min(first["last"], second["last"]):
        return "uncertain"
    return status


def run(args, runner=None):
    try:
        if args.workers < 1 or not 0 <= args.retry_failed <= 4 or args.out.is_symlink():
            raise ValueError("Invalid settings")
        data = edition(args)
        binding = digest(data)
        root = private_dir(args.out)
        evidence._secure(root, directory=True)
        for path in root.rglob("*"):
            evidence._secure(path, directory=path.is_dir())
        save(root / "edition.json", [data])
        settings = argparse.Namespace(**{**vars(args), "out": root})
        locate, recover = [assess(settings, name, data, binding, runner) for name in BRIEFS]
        rows = []
        for number, (a, b) in enumerate(zip(locate, recover, strict=True), 1):
            status = combine(a, b)
            rows.append(dict(number=number, input=binding, status=status,
                             after=a["after"] if status == "omitted" else None, readings=[a, b]))
        counts = Counter(row["status"] for row in rows)
        summary = {"english_paragraphs": len(data["english"]), "chinese_paragraphs": len(rows),
                   **{status: counts[status] for status in STATUSES}}
        save(root / "coverage.jsonl", rows)
        save(root / "summary.json", [summary])
        return rows, summary
    except evidence.UNSAFE:
        raise ValueError("Check the private chapter, complete proposal pair and coverage receipts") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Expected a private chapter, optional cases with proposals and a coverage output folder")


def main():
    cli = options(Parser(prog="coverage_map.py", description=__doc__))
    cli.add_argument("--chapters", type=Path, required=True)
    cli.add_argument("--cases", type=Path)
    cli.add_argument("--proposals", type=Path)
    try:
        _, summary = run(cli.parse_args())
    except ValueError:
        cli.error("")
    print(compact(summary))


if __name__ == "__main__":
    main()
