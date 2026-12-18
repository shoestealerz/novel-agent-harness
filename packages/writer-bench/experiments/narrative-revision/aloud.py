"""Listen for a lost beat in the working English, then repair it against the Chinese chapter."""
import workshop
from chapter_vote import chapters_for
import edit
from inference import InferenceError, _check
from protocol import INTEGER, STRING, array_schema, digest, load, match, object_schema, private_dir, save
from splice import CONTROL, WORD
from terminology import SKIP
from witness import HAN


READ = (
    "Read the English scene straight through at speaking speed. Where did your ear have to stop and "
    "reassemble a sentence? Listen for the word that should land at the end of a thought, a gesture "
    "buried under explanation, an answer that takes so long to arrive the challenge goes cold. "
    "Hear the difference between what a person would actually say to this listener and what a narrator "
    "might say about it. Does a joke still turn? Does the syntax make you picture an action twice? "
    "Be slow to fault a strange image, formal address, a silence or a repeated word. They may carry the scene. "
    "Report only the strongest specific problems, up to three in order of importance, one per numbered "
    "paragraph. Return one passage id with concerns=[] if the writing holds. For each concern give its "
    "local number and quote a unique continuous stretch of whole words from that paragraph, exactly, "
    "with no extra marks, outer whitespace or line breaks. Include enough of the sentence and punctuation "
    "to address the problem without touching words outside it. In problem, use 5 to 36 English words "
    "naming a distinctive word from the quote and explaining what goes wrong for a listener here. "
    "Offer no new wording, ratings or guesses about a source."
)
REPAIR = (
    "Read the Chinese chapter as a novelist. Hear the thought forming, who is speaking to whom, what "
    "the listener can infer at this instant. Later events can clarify the language but must stay later. "
    "Now read the numbered working English with the surrounding prose. A reader has marked places "
    "that caught the ear. Test each observation for yourself. Keep a difficulty that belongs to the "
    "author. A precise foreign image, an awkward speaker, an insistent repetition may be doing real work. "
    "Where the English stumbles, give the thought its natural turn or the speaker their own idiom. "
    "Try the smallest repair that lets the line breathe. Read the join on both sides. Preserve every "
    "action, image, comparison, qualification, degree, relation and implication. Keep uncertainty, "
    "narrative distance, protected expressions, quotation boundaries and the order of discovery. "
    "Prior terms are tentative. A partial focus may overlap the next clause. Never import adjacent material. "
    "Return one passage id with a decision for every concern, copying its id and local number. "
    "Choose repair only for a real gain without loss. Give only the text to insert in place of quote, "
    "including any needed punctuation, without outer spaces or line breaks. Everything outside quote "
    "will stay verbatim. Copy a short exact cue supporting the repair from ONE zh_focus paragraph. "
    "Otherwise choose keep or uncertain and leave replacement and cue empty."
)
CONCERN = object_schema(number=INTEGER, quote=STRING, problem=STRING)
READINGS = object_schema(passages=array_schema(object_schema(
    id=STRING, concerns={**array_schema(CONCERN), "maxItems": 3},
)))
DECISION = object_schema(id=STRING, number=INTEGER, action={**STRING, "enum": ["repair", "keep", "uncertain"]},
                         cue=STRING, replacement=STRING)
REPAIRS = object_schema(passages=array_schema(object_schema(id=STRING, decisions=array_schema(DECISION))))


VAGUE = set("awkward awkwardly bad better bit clumsy feels flow here improve is little more natural needs "
            "odd phrase prose reads rough sentence slightly some sounds stilted too unnatural very word wording".split())


def _screen(view, concerns):
    lines = dict(view["english"])
    accepted, discarded = [], []
    seen = set()
    for item in concerns:
        n, quote, problem = item["number"], item["quote"], item["problem"]
        line = lines.get(n, "")
        start = line.find(quote)
        end = start + len(quote)
        terms = {s.casefold() for s in WORD.findall(quote)}
        words = [s.casefold() for s in WORD.findall(problem)]
        if n not in lines:
            reason = "paragraph"
        elif (not any(c.isalpha() for c in quote) or "[…]" in quote or quote != quote.strip() or CONTROL.search(quote)
              or start < 0 or start != line.rfind(quote)):
            reason = "quote"
        elif any(a < start < b or a < end < b for a, b in (m.span() for m in WORD.finditer(line))):
            reason = "partial_word"
        elif (not 5 <= len(words) <= 36 or CONTROL.search(problem) or HAN.search(problem)
              or not ((set(words) & terms) - SKIP) or not (set(words) - terms - SKIP - VAGUE)):
            reason = "nonspecific"
        elif n in seen:
            reason = "duplicate"
        else:
            seen.add(n)
            accepted.append(dict(item, id=digest([view["id"], n, quote])[:20]))
            continue
        discarded.append(dict(item, reason=reason))
    return accepted, discarded


def _ask(cases, questions, args, stage, runner):
    folder = args.out / stage
    if folder.is_symlink() or (folder / "calls").is_symlink():
        raise ValueError("Linked reading stage")
    if not questions:
        if folder.exists():
            raise ValueError("Unexpected inactive stage")
        return {}
    prompt, schema, marker = ((READ, READINGS, "concerns.jsonl") if stage == "read"
                              else (REPAIR, REPAIRS, "decisions.jsonl"))
    if (args.out / marker).exists() and not all((folder / name).is_file() for name in ("plan.json", "usage.json")):
        raise ValueError("Missing completed stage")
    replies = workshop.ask([cases[i] for i in questions], list(questions.values()), args, stage,
                           prompt, schema, "passages", runner)
    try:
        _check(schema, {"passages": replies})
    except InferenceError:
        raise ValueError("Malformed reading or repair") from None
    return dict(zip(questions, replies, strict=True))


def process(cases, args, runner=None):
    if (not cases or args.upstream != "temper" or type(args.batch) is not int or args.batch != 1
            or args.effort != "xhigh" or args.workers < 1 or not 0 <= args.retry_failed <= 4 or args.out.is_symlink()):
        raise ValueError("Expected temper, one passage per request and extra high effort")
    drafts, cards = workshop.prepare(cases, args)
    sources = chapters_for(cases, load(args.chapters))
    root = private_dir(args.out)
    for marker, later in (("inputs.jsonl", ("read", "concerns.jsonl")),
                          ("concerns.jsonl", ("repair", "decisions.jsonl")),
                          ("decisions.jsonl", ("proposals.jsonl",))):
        if any((root / name).exists() for name in later) and not (root / marker).is_file():
            raise ValueError("Missing reading record")

    inputs, first = [], {}
    for i, (case, draft, card) in enumerate(zip(cases, drafts, cards, strict=True)):
        card.update(sources[case["id"]])
        card.pop("earlier_english")
        reader = digest(["aloud-1", card["id"]])[:20]
        english = [(n, HAN.sub("[…]", text)) for n, text in card["english"]]
        if any(WORD.search(line) for _, line in english):
            neighbors = {key: [HAN.sub("[…]", line) for line in card[key]] for key in ("en_before", "en_after")}
            first[i] = {"id": reader, "english": english, **neighbors}
        inputs.append(dict(id=case["id"], input=digest(case), draft=digest(draft), card=digest(card), reader=reader))
    save(root / "inputs.jsonl", inputs)

    readings = _ask(cases, first, args, "read", runner)
    screened, second = [], {}
    for i, card in enumerate(cards):
        keep, reject = _screen(first[i], readings[i]["concerns"]) if i in readings else ([], [])
        screened.append(dict(id=cases[i]["id"], accepted=keep, discarded=reject))
        if keep:
            second[i] = dict(card, concerns=keep)
    save(root / "concerns.jsonl", screened)

    replies = _ask(cases, second, args, "repair", runner)
    decisions = [[] for _ in cases]
    answers = [dict(id=card["id"], corrections=[]) for card in cards]
    for i, reply in replies.items():
        spots = second[i]["concerns"]
        decisions[i] = match(spots, reply["decisions"])
        for spot, choice in zip(spots, decisions[i], strict=True):
            n, new, cue = choice["number"], choice["replacement"], choice["cue"]
            if n != spot["number"]:
                raise ValueError("Mismatched paragraph and concern")
            if choice["action"] != "repair":
                if new or cue:
                    raise ValueError("Unexpected correction for a retained span")
                continue
            old = spot["quote"]
            line = drafts[i]["english"][n - 1]
            if (not WORD.search(new) or new != new.strip() or CONTROL.search(new) or HAN.search(new)
                    or line.find(old) < 0 or line.find(old) != line.rfind(old)):
                raise ValueError("Unusable span replacement")
            answers[i]["corrections"].append(dict(number=n, cue=cue, replacement=line.replace(old, new, 1)))

    rows = workshop.apply(cases, drafts, cards, answers, "aloud")
    for draft, row, items in zip(drafts, rows, decisions, strict=True):
        for item in items:
            n = item["number"] - 1
            item["applied"] = row["english"][n] != draft["english"][n]
    save(root / "decisions.jsonl", [
        dict(id=row["id"], input=row["input"], proposal=digest(row), decisions=decisions[i])
        for i, row in enumerate(rows)
    ])
    return rows


def parser():
    cli = workshop.parser(__doc__)
    cli.set_defaults(batch=1, effort="xhigh")
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    edit.publish(args, process(load(args.cases), args))
