"""Try a restrained English line edit, then test each exact substitution against Chinese."""
from collections import Counter
import unicodedata

import workshop
from chapter_vote import chapters_for
import edit
from inference import InferenceError, _check
from protocol import INTEGER, STRING, array_schema, digest, load, match, object_schema, private_dir, save
from splice import WORD
from witness import HAN


EDIT = (
    "Give the numbered English a novelist's last line edit. Read from en_before through en_after. "
    "Hear how this person would speak to this listener. Where a reply loses its edge, give it back "
    "its timing. Let a long thought gather at its own pace. Try the sentence with its weight on the "
    "word the reader should remember. Keep the narrator's distance, a telling oddity, a deliberate "
    "echo or a silence. Preserve each action, image and shade of meaning. Resist smoothing every voice "
    "into the same idiom or shortening a line for its own sake. Leave good writing alone. "
    "Offer at most three changes in the passage, one per numbered paragraph. Take enough of the phrase "
    "or sentence to hear its rhythm. Copy before exactly and uniquely from the paragraph, with whole "
    "words and any punctuation you need to change. Give only its replacement in after. Everything outside "
    "before stays verbatim. Keep names, technical expressions and quotation marks. No outer whitespace, "
    "line breaks, masked text or commentary. Return the passage id with spans=[] if the passage stands."
)
CHECK = (
    "Read zh_before, zh_focus and zh_after as a chapter. Compare the numbered working English with "
    "each proposed paragraph in place. Decide whether that exact substitution is faithful on its own "
    "and alongside its neighbors. A later explanation can settle a word without belonging in this line. "
    "Veto even a small loss of action, image, humor, social distance, degree or repetition. Refuse added "
    "claims, changes of speaker or viewpoint, anything narrower than the Chinese and any premature "
    "revelation. Allow a change of syntax that keeps the full force and sense. When in doubt, veto. "
    "Return the passage id and one decision per proposal, copying its id and local number. To accept, "
    "set accept true and copy a short exact supporting cue from ONE zh_focus paragraph at the change. "
    "Otherwise set accept false and leave cue empty. No rewriting or commentary."
)
SPAN = object_schema(number=INTEGER, before=STRING, after=STRING)
EDITS = object_schema(passages=array_schema(object_schema(
    id=STRING, spans={**array_schema(SPAN), "maxItems": 3},
)))
CHECKS = object_schema(passages=array_schema(object_schema(
    id=STRING, decisions=array_schema(object_schema(id=STRING, number=INTEGER, accept={"type": "boolean"}, cue=STRING)),
)))


def screen(card, spans):
    lines = dict(card["english"])
    counts = Counter(s["number"] for s in spans)
    proposed, discarded = [], []
    for span in spans:
        n, old, new = span["number"], span["before"], span["after"]
        line = lines.get(n, "")
        start = line.find(old)
        end = start + len(old)
        if n not in lines:
            reason = "paragraph"
        elif counts[n] > 1:
            reason = "conflict"
        elif old == new:
            reason = "unchanged"
        elif any(not any(c.isalpha() for c in text) or text.strip() != text or "[…]" in text
                 or HAN.search(text) or any(unicodedata.category(c) in ("Cc", "Cf", "Cs", "Zl", "Zp") for c in text)
                 for text in (old, new)):
            reason = "layout"
        elif start < 0 or start != line.rfind(old):
            reason = "ambiguous_or_absent"
        elif any(m.start() < start < m.end() or m.start() < end < m.end() for m in WORD.finditer(line)):
            reason = "partial_word"
        else:
            proposed.append(dict(id=digest([card["id"], n, old, new])[:20], **span,
                                 text=line[:start] + new + line[end:]))
            continue
        discarded.append(dict(span, reason=reason))
    return proposed, discarded


def ask(cases, questions, args, stage, runner):
    path = args.out / stage
    if path.is_symlink() or (path / "calls").is_symlink():
        raise ValueError("Linked stage path")
    if not questions:
        if path.exists():
            raise ValueError("Unexpected inactive stage")
        return {}
    prompt, schema, marker = (EDIT, EDITS, "spans.jsonl") if stage == "edit" else (CHECK, CHECKS, "decisions.jsonl")
    if (args.out / marker).exists() and not all((path / name).is_file() for name in ("plan.json", "usage.json")):
        raise ValueError("Missing completed stage")
    replies = workshop.ask([cases[i] for i in questions], list(questions.values()), args, stage,
                           prompt, schema, "passages", runner)
    try:
        _check(schema, {"passages": replies})
    except InferenceError:
        raise ValueError("Invalid line edit or source decision") from None
    return dict(zip(questions, replies, strict=True))


def process(cases, args, runner=None):
    if (not cases or args.upstream != "reprise" or type(args.batch) is not int or args.batch != 1
            or args.workers < 1 or not 0 <= args.retry_failed <= 4 or args.out.is_symlink()):
        raise ValueError("Expected reprise, one passage per request and valid runner settings")
    drafts, cards = workshop.prepare(cases, args)
    sources = chapters_for(cases, load(args.chapters))
    root = private_dir(args.out)
    for marker, later in (("inputs.jsonl", ("edit", "spans.jsonl")), ("spans.jsonl", ("check", "decisions.jsonl")),
                          ("decisions.jsonl", ("proposals.jsonl",))):
        if any((root / name).exists() for name in later) and not (root / marker).is_file():
            raise ValueError("Missing private editing record")

    inputs, first = [], {}
    for i, (case, draft, card) in enumerate(zip(cases, drafts, cards, strict=True)):
        english = [(n, HAN.sub("[…]", text)) for n, text in card["english"]]
        if any(c.isalpha() for _, line in english for c in line):
            neighbors = {k: [HAN.sub("[…]", line) for line in card[k]] for k in ("en_before", "en_after")}
            first[i] = dict(id=digest(["proofread-1", card["id"]])[:20], english=english, **neighbors)
        inputs.append(dict(id=case["id"], input=digest(case), draft=digest(draft),
                           source=digest(sources[case["id"]]), card=digest(card)))
    save(root / "inputs.jsonl", inputs)

    edits = ask(cases, first, args, "edit", runner)
    records, second = [], {}
    for i, card in enumerate(cards):
        proposed, discarded = screen(card, edits[i]["spans"]) if i in edits else ([], [])
        reason = None
        if i not in edits:
            reason = "no_english"
        elif not proposed:
            reason = "invalid_spans" if discarded else "no_edits"
        records.append(dict(id=cases[i]["id"], proposed=proposed, discarded=discarded, skipped=reason))
        if proposed:
            local = {k: card[k] for k in ("boundary", "en_before", "english", "en_after")}
            second[i] = dict(id=card["id"], **sources[cases[i]["id"]], **local, proposals=proposed)
    save(root / "spans.jsonl", records)

    checks = ask(cases, second, args, "check", runner)
    answers = [dict(id=card["id"], corrections=[]) for card in cards]
    decisions = [[] for _ in cases]
    for i, reply in checks.items():
        pending = records[i]["proposed"]
        decisions[i] = match(pending, reply["decisions"])
        for span, decision in zip(pending, decisions[i], strict=True):
            if span["number"] != decision["number"]:
                raise ValueError("Mismatched paragraph and span")
            if decision["accept"]:
                answers[i]["corrections"].append(dict(number=span["number"], cue=decision["cue"],
                                                       replacement=span["text"]))

    rows = workshop.apply(cases, drafts, cards, answers, "proofread")
    results = []
    for i, row in enumerate(rows):
        for decision in decisions[i]:
            n = decision["number"] - 1
            decision["applied"] = row["english"][n] != drafts[i]["english"][n]
        results.append(dict(id=row["id"], input=row["input"], spans=digest(records[i]), proposal=digest(row),
                            skipped=records[i]["skipped"], decisions=decisions[i]))
    save(root / "decisions.jsonl", results)
    return rows


def parser():
    cli = workshop.parser(__doc__)
    cli.set_defaults(batch=1, effort="xhigh")
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    edit.publish(args, process(load(args.cases), args))
