"""Prepare optional, separately verified translations for complete narrative omissions."""
import argparse
from pathlib import Path
import re

import bootstrap
import chapter
import evidence
from accounting import require
from anchored import contains
from baseline import resume
from inference import InferenceError, _check
from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, digest, object_schema
from protocol import options, private_dir, save, trials
from verify import _rows

STATUSES = ("present", "partial", "omitted", "note", "divider", "uncertain")
MAPPED = ("present", "partial")
TRANSLATE = (
    "Read the complete Chinese chapter and the English translation. Consider only Chinese paragraphs "
    "first through last inclusive for a possible insertion after the indicated English paragraph "
    "(zero means before the first). If the meaning is already present, the location is unsafe, or this "
    "is commentary or a divider, return an empty translation. Otherwise translate exactly the missing "
    "material as finished English fiction. Listen to the neighboring voice, the pauses in a reply and "
    "the narrator's distance. Keep terms, names, social register, concrete imagery and uncertainty. "
    "No added bridge, gloss, or repetition of nearby events. Return the given id and one nonblank single "
    "line of English per Chinese paragraph in order with the original Chinese number. "
    + DATA_RULE + "\n"
)
VERIFY = (
    "Independently compare Chinese paragraphs first through last against the entire English chapter. "
    "Search for their meaning elsewhere, including compression, reordering and merged dialogue. Decide "
    "whether all narrative content in the range is missing. Use partial if any part survives and another "
    "part is absent. Distinguish author notes, dividers and uncertainty. Determine the exact gap yourself. "
    "Give after as the number of the immediately preceding English paragraph, zero at the beginning, or "
    "minus one if no safe location exists. Quote the existing English immediately before and after that "
    "gap in left and right, choosing distinctive exact phrases with whole words. Leave the absent side "
    "empty at a chapter edge. Cite a separate short exact zh excerpt from each numbered Chinese paragraph "
    "in the range, in order. For short paragraphs quote the entire line. "
    "Now test the candidate in place. Mark complete only if it covers the entire passage. Mark faithful "
    "only if it reads naturally in this voice and preserves meaning, relationships, terms and paragraph "
    "divisions without importing material. Give the id and a brief reason. Never rewrite the candidate. "
    + DATA_RULE + "\n"
)
DRAFT = object_schema(id=STRING, translation=array_schema(object_schema(number=INTEGER, text=STRING)))
CHECK = object_schema(
    id=STRING, status={**STRING, "enum": list(STATUSES)}, after=INTEGER,
    complete={"type": "boolean"}, faithful={"type": "boolean"}, left=STRING, right=STRING,
    evidence=array_schema(object_schema(number=INTEGER, zh=STRING)), reason=STRING,
)


def _line(s):
    return (isinstance(s, str) and s and s == s.strip() and not chapter.UNSUPPORTED.search(s)
            and "\n" not in s and "\r" not in s)


def _cue(text, phrase):
    count = sum(c.isalnum() for c in phrase)
    return phrase == phrase.strip() and phrase in text and (count >= 2 or count == 1 and phrase == text)


def _reading(r, number, source, english):
    require(type(r["number"]) is int and r["number"] == number and r["status"] in STATUSES)
    require(all(isinstance(r[k], str) for k in ("zh", "en", "reason")))
    require(sum(c.isalnum() for c in r["reason"]) >= 4)
    first, last, after = r["first"], r["last"], r["after"]
    require(type(first) is int and type(last) is int)
    if r["status"] == "divider":
        require(r["zh"] == source)
    elif r["status"] != "uncertain" or r["zh"] not in ("", source):
        require(_cue(source, r["zh"]))
    if r["status"] in MAPPED:
        require(1 <= first <= last <= len(english))
        require(any(_cue(line, r["en"]) for line in english[first - 1:last]))
    else:
        require(first == last == 0 and r["en"] == "")
    if r["status"] == "omitted":
        require(type(after) is int and 0 <= after <= len(english))
    else:
        require(after is None)


def _load(folder):
    evidence._outside(folder)
    evidence._secure(folder, directory=True)
    edition = evidence._record(folder / "edition.json")
    require(list(edition) == ["english", "chinese"])
    require(all(isinstance(v, list) and v and all(map(_line, v)) for v in edition.values()))
    signature = digest(edition)
    path = folder / "coverage.jsonl"
    evidence._secure(path)
    rows = _rows(path)
    spans = []
    for i, (row, source) in enumerate(zip(rows, edition["chinese"], strict=True), 1):
        require(set(row) == {"number", "input", "status", "after", "readings"})
        require(type(row["number"]) is int and row["number"] == i and row["input"] == signature)
        require(isinstance(row["readings"], list) and len(row["readings"]) == 2)
        a, b = row["readings"]
        for r in (a, b):
            _reading(r, i, source, edition["english"])
        status = a["status"]
        if (status != b["status"] or a["after"] != b["after"]
                or status in MAPPED and max(a["first"], b["first"]) > min(a["last"], b["last"])):
            status = "uncertain"
        require(row["status"] == status)
        after = row["after"]
        if status != "omitted":
            require(after is None)
            continue
        require(type(after) is int and after == a["after"])
        if spans and spans[-1]["last"] == i - 1 and spans[-1]["after"] == after:
            spans[-1]["last"] = i
        else:
            spans.append(dict(first=i, last=i, after=after, input=signature))
    return edition, rows, spans


def _safe(span, rows):
    # A proposed seam must not cut through or reverse an attested neighboring passage.
    after = span["after"]
    for row in rows:
        before = row["number"] < span["first"]
        for r in row["readings"]:
            if r["status"] in MAPPED and (r["last"] > after if before else r["first"] <= after):
                return False
        if row["status"] == "omitted" and not span["first"] <= row["number"] <= span["last"]:
            if (before and row["after"] >= after) or (not before and row["after"] <= after):
                return False
    return True


def _stage(args, name, cards, prompt, schema, runner):
    out = args.out / name
    if not cards:
        require(not out.exists())
        return {}
    if (args.out / "suggestions.jsonl").exists() or (name == "translate" and (args.out / "verify").exists()):
        require(all((out / f).is_file() for f in ("plan.json", "usage.json")))
    opts = argparse.Namespace(**{**vars(args), "out": out})
    jobs = [(prompt + compact(card), schema) for card in cards.values()]
    answers = trials(opts, jobs, runner or resume)
    return dict(zip(cards, answers, strict=True))


def _valid(schema, answer, card):
    try:
        _check(schema, answer)
        return answer["id"] == card["id"]
    except InferenceError:
        return False


def _translation(card, reply):
    if not _valid(DRAFT, reply, card):
        return []
    lines = reply["translation"]
    if [p["number"] for p in lines] != list(range(card["first"], card["last"] + 1)):
        return []
    if not all(_line(p["text"]) and re.search("[a-zA-Z]", p["text"]) for p in lines):
        return []
    return [p["text"] for p in lines]


def _check_gap(edition, span, card, reply):
    if not _valid(CHECK, reply, card) or not any(c.isalnum() for c in reply["reason"]):
        return "invalid_review"
    if reply["status"] != "omitted":
        return "omission_disputed"
    if not reply["complete"] or not reply["faithful"]:
        return "translation_disputed"
    if reply["after"] != span["after"]:
        return "location_disputed"
    expected = list(range(span["first"], span["last"] + 1))
    if [q["number"] for q in reply["evidence"]] != expected or not all(
        _cue(edition["chinese"][q["number"] - 1], q["zh"]) for q in reply["evidence"]
    ):
        return "unsupported_source"
    en = edition["english"]

    def adjacent(i, cue):
        if not 0 <= i < len(en):
            return cue == ""
        return _cue(en[i], cue) and contains(en[i], cue)

    sites = [i for i in range(len(en) + 1) if adjacent(i - 1, reply["left"]) and adjacent(i, reply["right"])]
    if sites != [span["after"]]:
        return "unsupported_neighbors"
    return None


def run(args, runner=None):
    try:
        require(args.workers > 0 and 0 <= args.retry_failed <= 4)
        edition, rows, spans = _load(args.coverage)
        require(not args.out.is_symlink() and args.out.expanduser().resolve() != args.coverage.resolve())
        root = private_dir(args.out)
        evidence._secure(root, directory=True)
        args = argparse.Namespace(**{**vars(args), "out": root})
        if any(root.iterdir()):
            evidence._secure(root / "inputs.json")
            for path in root.rglob("*"):
                evidence._secure(path, directory=path.is_dir())
            if any((root / name).exists() for name in ("translate", "verify", "suggestions.jsonl", "summary.json")):
                require((root / "edition.json").is_file())
        if (root / "summary.json").exists():
            require((root / "suggestions.jsonl").is_file())
        save(root / "inputs.json", [dict(edition=digest(edition), coverage=digest(rows),
                                          model=args.model, effort=args.effort)])
        save(root / "edition.json", [edition])
        texts = {k: list(enumerate(v, 1)) for k, v in edition.items()}
        drafts, checks, reasons = {}, {}, {}
        for i, span in enumerate(spans):
            if not _safe(span, rows):
                reasons[i] = "conflicting_location"
                continue
            drafts[i] = dict(id=digest(["supply-1", span])[:20], **texts,
                             first=span["first"], last=span["last"], after=span["after"])
        generated = _stage(args, "translate", drafts, TRANSLATE, DRAFT, runner)
        for i, reply in generated.items():
            proposed = _translation(drafts[i], reply)
            if not proposed:
                reasons[i] = "unavailable_translation"
                continue
            span = spans[i]
            # Conceal the proposed insertion point and both earlier coverage judgments.
            checks[i] = dict(id=digest(["inspect-1", span, proposed])[:20], **texts,
                             first=span["first"], last=span["last"], candidate=proposed)
        verified = _stage(args, "verify", checks, VERIFY, CHECK, runner)
        for i, reply in verified.items():
            reasons[i] = _check_gap(edition, spans[i], checks[i], reply)

        suggestions = []
        for i, span in enumerate(spans):
            if reasons[i]:
                suggestions.append(dict(span, status="withheld", english=[], reason=reasons[i]))
            else:
                suggestions.append(dict(span, status="proposed", english=checks[i]["candidate"],
                                        reason=verified[i]["reason"]))
        accepted = sum(r["status"] == "proposed" for r in suggestions)
        summary = dict(groups=len(spans), paragraphs=sum(s["last"] - s["first"] + 1 for s in spans),
                       translations=len(drafts), checks=len(checks), proposed=accepted, withheld=len(spans) - accepted)
        save(root / "suggestions.jsonl", suggestions)
        save(root / "summary.json", [summary])
        return summary
    except evidence.UNSAFE:
        raise ValueError("Check the private coverage, edition and supplement records") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Expected complete private chapter coverage and a separate output directory")


def main():
    cli = options(Parser(prog="supplement.py", description=__doc__))
    cli.add_argument("--coverage", required=True, type=Path)
    try:
        print(compact(run(cli.parse_args())))
    except ValueError:
        cli.error("")


if __name__ == "__main__":
    main()
