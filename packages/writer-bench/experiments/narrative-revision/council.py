"""Select a complete reading with two English rankings and an independent source veto."""
from pathlib import Path

import workshop
from audition import _draw
from baseline import validated
from chapter_vote import chapters_for
import edit
from inference import InferenceError, _check
from protocol import INTEGER, STRING, array_schema, digest, load, match, object_schema, save
from witness import HAN


RANK = (
    "Return the passage id and one rank per reading id. Rank 1 is best. Give equally strong readings "
    "the same rank and use consecutive ranks without gaps. Each reading id appears once in ranks. "
    "No new wording."
)
ENGLISH = (
    "Choose the text to set in type for a novel. Read each version straight through between the common "
    "lead-in and aftermath. Listen to the narrator's distance from the action and to the speaker's own "
    "idiom. Where does the thought turn, the retort land, the image come into focus? Choose the reading "
    "that sustains the scene across its joins. A brilliant sentence can spoil the next one by stealing "
    "its emphasis. A plain line can make the moment. Respect intentional strangeness, rhythm and silence. "
    "Let precise, living prose win over stock drama or an explanation of what the reader can infer. "
    "Rank each complete reading, without combining them. " + RANK
)
SOURCE = (
    "Establish the meaning of zh_focus in the full Chinese chapter, then read the English versions. "
    "Which ones carry the original's sense, force and implications intact? Later details may clarify a word "
    "without belonging in this moment. Watch the actor and listener, possibility, scope, kinship, rank, "
    "small movements, degree, echoes, order of disclosure and what is left unsaid. Paragraph boundaries "
    "can differ. Allow idiomatic English, faithful compression and ambiguity. Rank by fidelity alone. " + RANK +
    " In each rank entry supply one cue for every listed paragraph number, even where two versions "
    "share the wording. Copy a short verbatim Chinese span "
    "from ONE zh_focus paragraph at the point of difference. Use an empty cue if no support is available. "
    "List each distinct meaning problem at a disputed paragraph separately. Give its local number and "
    "an exact zh_focus cue, using the nearest words for omissions or inventions. For that same problem "
    "give a level for EVERY reading id. Use clear for intact meaning, minor for a slight distortion, "
    "material for a difference that changes understanding, critical for a reversal of a pivotal fact, "
    "uncertain if you cannot tell. Include problems shared by readings. Give problems=[] if none."
)
LEVELS = ["clear", "minor", "material", "critical", "uncertain"]
CUE = object_schema(number=INTEGER, cue=STRING)
LEVEL = object_schema(id=STRING, severity={**STRING, "enum": LEVELS})
PROBLEM = object_schema(number=INTEGER, cue=STRING, levels=array_schema(LEVEL))
READINGS = object_schema(passages=array_schema(object_schema(
    id=STRING, ranks=array_schema(object_schema(id=STRING, rank=INTEGER)),
)))
CHECKS = object_schema(passages=array_schema(object_schema(
    id=STRING, ranks=array_schema(object_schema(id=STRING, rank=INTEGER, cues=array_schema(CUE))),
    problems=array_schema(PROBLEM),
)))
STAGES = ("forward", "reverse", "check")


def _present(card, texts, numbers, seed, stage):
    key = digest([seed, stage, card["id"]])[:24]
    labels = [digest([seed, "candidate", key, i])[:24] for i in range(len(texts))]
    # The reverse session gets fresh labels but the exact opposite display order.
    draw = "source" if stage == "check" else "english"
    order = sorted(range(len(texts)), key=lambda i: digest([seed, draw, card["id"], i]),
                   reverse=stage == "reverse")
    view = {"id": key, **{k: card[k] for k in ("en_before", "en_after")}}
    if stage == "check":
        view.update({k: card[k] for k in ("zh_before", "zh_focus", "zh_after")})
        view["numbers"] = numbers
        readings = [list(enumerate(text, 1)) for text in texts]
    else:
        for k in ("en_before", "en_after"):
            view[k] = [HAN.sub("[…]", line) for line in view[k]]
        readings = [[HAN.sub("[…]", line) for line in text] for text in texts]
    view["readings"] = [dict(id=labels[i], english=readings[i]) for i in order]
    return view, dict(id=key, labels=labels, order=order)


def _ask(cases, active, views, args, stage, runner):
    folder = args.out / stage
    if folder.is_symlink() or (folder / "calls").is_symlink():
        raise ValueError("Linked selection stage")
    if not active:
        if folder.exists():
            raise ValueError("Unexpected selection stage")
        return {}
    if (args.out / "decisions.jsonl").exists() and not all(
            (folder / name).is_file() for name in ("plan.json", "usage.json")):
        raise ValueError("Missing selection stage")
    prompt, schema = (SOURCE, CHECKS) if stage == "check" else (ENGLISH, READINGS)
    replies = workshop.ask([cases[i] for i in active], views, args, stage, prompt, schema, "passages", runner)
    try:
        _check(schema, {"passages": replies})
    except InferenceError:
        raise ValueError("Malformed selection response") from None
    for view, reply in zip(views, replies, strict=True):
        match(view["readings"], reply["ranks"])
        distinct = {item["rank"] for item in reply["ranks"]}
        if distinct != set(range(1, len(distinct) + 1)):
            raise ValueError("Expected dense positive ranks")
    return dict(zip(active, replies, strict=True))


def _select(binding, replies, focus):
    targets = set(binding["numbers"])
    ranks, cues, problems = {}, [], []
    for stage, reply in replies.items():
        ids = [{"id": label} for label in binding["draw"][stage]["labels"]]
        ordered = match(ids, reply["ranks"])
        ranks[stage] = [row["rank"] for row in ordered]
        if stage != "check":
            continue
        for row in ordered:
            citations = {c["number"]: c["cue"] for c in row["cues"]}
            if len(citations) != len(row["cues"]) or citations.keys() != targets:
                raise ValueError("Missing, duplicate or foreign source cue")
            cues.append(citations)
        for problem in reply["problems"]:
            levels = [LEVELS.index(v["severity"]) for v in match(ids, problem["levels"])]
            if problem["number"] not in targets or not any(levels):
                raise ValueError("Invalid source problem")
            cue = problem["cue"]
            supported = any(c.isalnum() for c in cue) and any(cue in p for p in focus)
            problems.append((levels, supported))

    # Candidate zero is always the working copy. Compare each problem separately:
    # repairing one fact can never pay for dropping another.
    sums = [a + b for a, b in zip(ranks["forward"], ranks["reverse"], strict=True)]
    source = ranks["check"]
    vetoes = [set() for _ in sums]
    for i in range(1, len(sums)):
        if sums[i] > sums[0]:
            vetoes[i].add("english_loss")
        if source[i] > source[0]:
            vetoes[i].add("source_loss")
        for levels, supported in problems:
            if not supported or LEVELS.index("uncertain") in (levels[0], levels[i]):
                vetoes[i].add("uncertain")
            elif levels[i] > levels[0]:
                vetoes[i].add("worse_problem" if levels[0] else "new_problem")
    keep = [i for i, reasons in enumerate(vetoes) if not reasons]
    winner = min(keep, key=lambda i: (sums[i], source[i], i != 0, binding["texts"][i]))
    return winner, cues[winner], [sorted(reasons) for reasons in vetoes]


def process(cases, args, runner=None):
    if (not cases or args.upstream != "fourth" or type(args.batch) is not int or args.batch != 1
            or args.effort != "high" or args.workers < 1 or not 0 <= args.retry_failed <= 4):
        raise ValueError("Expected fourth, batch one and high effort")
    drafts, cards = workshop.prepare(cases, args)
    one = validated(cases, load(args.one), "reprise")
    two = validated(cases, load(args.two), "witness")
    sources = chapters_for(cases, load(args.chapters))
    for case, card in zip(cases, cards, strict=True):
        card.update(sources[case["id"]])

    marker = args.out / "bindings.jsonl"
    if (marker.is_symlink() or (marker.exists() and not (args.out / "draw.json").is_file())
            or (not marker.is_file() and any((args.out / k).exists() for k in (*STAGES, "decisions.jsonl")))):
        raise ValueError("Missing or linked selection bindings")
    seed = _draw(args, drafts, [one, two], cards, "council")
    bindings, variants, active = [], [], []
    views = {stage: [] for stage in STAGES}
    for i, card in enumerate(cards):
        inputs = (drafts[i], one[i], two[i])
        groups = {}
        for row in inputs:
            groups.setdefault(tuple(row["english"]), []).append(row["method"])
        texts = list(groups)
        variants.append(texts)
        numbers = [n for n, lines in enumerate(zip(*texts, strict=True), 1) if len(set(lines)) > 1]
        draw = {}
        if numbers:
            active.append(i)
            for stage in STAGES:
                view, draw[stage] = _present(card, texts, numbers, seed, stage)
                views[stage].append(view)
        bindings.append(dict(id=cases[i]["id"], input=digest(cases[i]), card=digest(card),
                             versions={row["method"]: digest(row) for row in inputs}, origins=list(groups.values()),
                             texts=list(map(digest, texts)), numbers=numbers, draw=draw))
    save(marker, bindings)

    received = {stage: _ask(cases, active, views[stage], args, stage, runner) for stage in STAGES}
    empty = [dict(id=card["id"], corrections=[]) for card in cards]
    answers, decisions = [], []
    for i, binding in enumerate(bindings):
        replies = {stage: received[stage][i] for stage in STAGES} if binding["numbers"] else {}
        winner, cues, vetoes = _select(binding, replies, cards[i]["zh_focus"]) if replies else (0, {}, [[]])
        changes = [dict(number=n, cue=cues[n], replacement=line)
                   for n, line in enumerate(variants[i][winner], 1) if line != variants[i][0][n - 1]]
        answers.append(dict(id=cards[i]["id"], corrections=changes))
        decisions.append(dict(id=binding["id"], replies=replies, vetoes=vetoes, selected=winner))

    proposed = workshop.apply(cases, drafts, cards, answers, "council")
    fallback = workshop.apply(cases, drafts, cards, empty, "council")
    rows = []
    for i, row in enumerate(proposed):
        selected = decisions[i]["selected"]
        accepted = not row["withheld"] and tuple(row["english"]) == variants[i][selected]
        winner = selected if accepted else 0
        rows.append(row if accepted else fallback[i])
        decisions[i].update(winner=winner, origins=bindings[i]["origins"][winner],
                            withheld=row["withheld"], proposal=digest(rows[-1]))
    save(args.out / "decisions.jsonl", decisions)
    return rows


def parser():
    cli = workshop.parser(__doc__)
    cli.add_argument("--one", type=Path, required=True)
    cli.add_argument("--two", type=Path, required=True)
    cli.set_defaults(batch=1, effort="high")
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    edit.publish(args, process(load(args.cases), args))
