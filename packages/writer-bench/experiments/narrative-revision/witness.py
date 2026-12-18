"""Read the implications of two English versions in Chinese before checking the original."""
from pathlib import Path
import re

import workshop
from anchored import contains
from baseline import validated
from context_window import context
import edit
from inference import InferenceError, _check
from protocol import INTEGER, STRING, array_schema, digest, load, match, object_schema, private_dir, save

READ = (
    "You are a Chinese-speaking reader of English fiction. Read the passage twice, following a throughout "
    "and then b. Paragraphs with text are common to both. Use only what the English lets a reader infer. "
    "Where would you picture, hear or understand something different? Notice a gesture performed once or "
    "again, the reach of a comparison, the confidence of a claim, a concrete image or a change in how "
    "one person speaks to another. Ignore equivalent paraphrases. Never guess an original or choose a winner. "
    "Return each passage id with contrasts only at differing local paragraph numbers. Take one real "
    "difference at a time. On each side copy a short exact English quote with whole words from that "
    "paragraph and write the corresponding reading in Chinese, at most 48 characters. Use parallel, "
    "concrete descriptions of the same point, keeping the difference clear. No ratings or proposed edits. "
    "If one side omits something, quote adjacent words and say in Chinese what is left open. Quote enough "
    "that at least one excerpt differs between versions. Leave contrasts=[] if nothing substantive changes."
)
CHECK = (
    "Read the Chinese chapter for the scene's meaning. Notice when the reader learns a fact. An explanation "
    "elsewhere can settle a word here without belonging in this line. Read the numbered working English "
    "aloud in your mind. Test each contrast independently against zh_focus. Both Chinese readings of the "
    "English are fallible guesses, never source evidence. The other quote can be wrong. Keep a good working "
    "line even if a different wording follows the Chinese more literally. "
    "Return each passage id and one finding per contrast id. Choose repair only for a real difference "
    "the working passage gets wrong, keep for a sound reading or uncertain when the evidence is unclear. "
    "In detail give a short English sentence of at least four words naming exactly what the reader would "
    "lose or infer and how the source settles it. For repair copy a short exact cue from a single zh_focus "
    "paragraph at the change. Never quote the competing descriptions or neighbors as proof. "
    "Cut invented implications and restore lost beats in this voice. Let a verb, pause or echo carry the detail. "
    "Find a fresh line if neither version quite works. Keep the rhythm, ambiguity and order of discovery. "
    "No glosses, imported events or unrelated polishing. Respect partial boundaries, quotation marks, "
    "protected wording, paragraph divisions and internal line breaks. Return at most one complete replacement "
    "per changed paragraph. Combine related repairs, citing one supporting contrast id and the paragraph "
    "number. Leave corrections=[] when no safe improvement remains."
)
SIDE = object_schema(quote=STRING, reading=STRING)
READINGS = object_schema(passages=array_schema(object_schema(
    id=STRING, contrasts=array_schema(object_schema(number=INTEGER, a=SIDE, b=SIDE)),
)))
CHECKS = object_schema(passages=array_schema(object_schema(
    id=STRING, findings=array_schema(object_schema(id=STRING, verdict={**STRING, "enum": [
        "repair", "keep", "uncertain",
    ]}, detail=STRING, cue=STRING)),
    corrections=array_schema(object_schema(id=STRING, number=INTEGER, replacement=STRING)),
)))
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af]+")


def _blind(card, control):
    # Keep one side throughout a passage. Never forward Chinese annotations embedded in the English.
    key = digest(["witness-read-1", card["id"]])[:20]
    working = "ab"[int(digest(["side", key])[0], 16) % 2]
    passage = []
    for n, line in card["english"]:
        a, b = [HAN.sub("[…]", text) for text in (line, control["english"][n - 1])]
        if a == b:
            passage.append({"number": n, "text": a})
        else:
            passage.append({"number": n, "a": a if working == "a" else b, "b": b if working == "a" else a})
    neighbors = {k: [HAN.sub("[…]", s) for s in card[k]] for k in ("en_before", "en_after")}
    return {"id": key, **neighbors, "passage": passage}, working


def _screen(view, working, contrasts):
    pairs = {p["number"]: p for p in view["passage"] if "a" in p}
    accepted, discarded = [], []
    seen = set()
    for item in contrasts:
        n = item["number"]
        quotes = [item[k]["quote"] for k in "ab"]
        readings = [item[k]["reading"] for k in "ab"]
        meaning = [re.sub(r"\W", "", text) for text in readings]
        key = (n, *(q.strip() for q in quotes))
        if n not in pairs:
            reason = "paragraph"
        elif any("[…]" in q or not any(c.isalnum() for c in q) or not contains(pairs[n][k], q)
                 for k, q in zip("ab", quotes)):
            reason = "quote"
        elif all(contains(pairs[n][k], q) for k, q in zip("ba", quotes)):
            reason = "shared_words"
        elif meaning[0] == meaning[1] or any(len(s) > 48 or not HAN.search(s) for s in readings):
            reason = "reading"
        elif key in seen or (n, *meaning) in seen:
            reason = "duplicate"
        else:
            seen.update((key, (n, *meaning)))
            accepted.append({"id": digest([view["id"], key])[:16], "number": n, "working": item[working],
                             "other": item["b" if working == "a" else "a"]})
            continue
        discarded.append(dict(item, reason=reason))
    return accepted, discarded


def _ask(cases, questions, args, stage, runner):
    folder = args.out / stage
    if folder.is_symlink() or (folder / "calls").is_symlink():
        raise ValueError("Linked witness stage")
    if not questions:
        if folder.exists() or folder.is_symlink():
            raise ValueError("Unexpected inactive stage")
        return {}
    marker = "contrasts.jsonl" if stage == "read" else "decisions.jsonl"
    if (args.out / marker).exists() and not all((folder / f).is_file() for f in ("plan.json", "usage.json")):
        raise ValueError("Missing completed stage")
    prompt, schema = (READ, READINGS) if stage == "read" else (CHECK, CHECKS)
    replies = workshop.ask([cases[i] for i in questions], list(questions.values()), args, stage, prompt,
                           schema, "passages", runner)
    try:
        _check(schema, {"passages": replies})
    except InferenceError:
        raise ValueError("Malformed witness response") from None
    return dict(zip(questions, replies, strict=True))


def _gate(view, reply):
    issues = view["contrasts"]
    findings = match(issues, reply["findings"])
    by_id = {i["id"]: (i["number"], f) for i, f in zip(issues, findings, strict=True)}
    corrections, held = [], {}
    for change in reply["corrections"]:
        if change["id"] not in by_id:
            raise ValueError("Unknown correction reference")
        expected, finding = by_id[change["id"]]
        n, cue = change["number"], finding["cue"]
        if n != expected:
            held[n] = (cue, "different_paragraph")
        elif finding["verdict"] != "repair":
            held[n] = (cue, "unconfirmed")
        elif len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*", finding["detail"])) < 4:
            held[n] = (cue, "insufficient_finding")
        # Even a refused suggestion must pass the shared address and layout checks.
        corrections.append({"number": n, "cue": "" if n in held else cue, "replacement": change["replacement"]})
    return findings, corrections, held


def process(cases, args, runner=None):
    if (args.upstream != "folio" or not cases or args.out.is_symlink()
            or min(args.batch, args.workers) < 1 or not 0 <= args.retry_failed <= 4):
        raise ValueError("Expected folio, aligned cases and valid private trial settings")
    drafts, cards = workshop.prepare(cases, args)
    controls = validated(cases, load(args.control), "fourth")
    chapters = {row["chapter"]: row for row in load(args.chapters)}
    inputs, first = [], {}
    for i, (case, card, draft, control) in enumerate(zip(cases, cards, drafts, controls, strict=True)):
        view, side = _blind(card, control)
        changed = [p["number"] for p in view["passage"] if "a" in p]
        if changed:
            chapter = chapters[case["chapter"]]
            context(case, chapter, budget=0)
            zh = chapter["chinese"]
            if sum(map(len, zh)) > 40_000:
                raise ValueError("Complete Chinese chapter exceeds 40,000 characters")
            lo, hi = case["zh_focus"]
            card.update(zh_before=zh[:lo - 1], zh_after=zh[hi:])
            first[i] = view
        inputs.append({"id": case["id"], "input": digest(case), "draft": digest(draft), "control": digest(control),
                       "context": digest(card), "changed": changed, "working": side, "read": view["id"]})

    root = private_dir(args.out)
    for marker, later in (("inputs.jsonl", ("read", "contrasts.jsonl")),
                          ("contrasts.jsonl", ("check", "decisions.jsonl")),
                          ("decisions.jsonl", ("proposals.jsonl",))):
        if any((root / name).exists() for name in later) and not (root / marker).is_file():
            raise ValueError("Missing witness stage marker")
    save(root / "inputs.jsonl", inputs)
    readings = _ask(cases, first, args, "read", runner)
    screened, second = [], {}
    for i, card in enumerate(cards):
        keep, discard = [], []
        if i in first:
            keep, discard = _screen(first[i], inputs[i]["working"], readings[i]["contrasts"])
        screened.append({"id": cases[i]["id"], "accepted": keep, "discarded": discard})
        if keep:
            fields = ("zh_before", "zh_focus", "zh_after", "boundary", "en_before", "english", "en_after", "preserve")
            second[i] = {"id": card["id"], **{k: card[k] for k in fields}, "contrasts": keep}
    save(root / "contrasts.jsonl", screened)

    reviews = _ask(cases, second, args, "check", runner)
    answers = [{"id": card["id"], "corrections": []} for card in cards]
    findings, held = {}, {}
    for i, reply in reviews.items():
        findings[i], answers[i]["corrections"], held[i] = _gate(second[i], reply)
    rows = workshop.apply(cases, drafts, cards, answers, "witness")
    decisions = []
    for i, row in enumerate(rows):
        for item in row["withheld"]:
            n = item["paragraph"] - cases[i]["start"] + 1
            if n in held.get(i, {}):
                cue, reason = held[i][n]
                supported = any(c.isalnum() for c in cue) and any(cue in line for line in cards[i]["zh_focus"])
                item.update(cue=cue, reason=reason, unsupported=not supported)
        decisions.append({"id": row["id"], "input": row["input"], "proposal": digest(row),
                          "read": i in first, "checked": i in second, "findings": findings.get(i, [])})
    save(root / "decisions.jsonl", decisions)
    return rows


def parser():
    cli = workshop.parser(__doc__)
    cli.add_argument("--control", required=True, type=Path)
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    edit.publish(args, process(load(args.cases), args))
