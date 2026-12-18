"""Choose whole paragraphs by ear, then check tentative substitutions against Chinese."""
from pathlib import Path
import re
import secrets

import workshop
from baseline import validated
import edit
from inference import InferenceError, _check, _decode, _private
from protocol import INTEGER, STRING, array_schema, digest, load, match, object_schema, private_dir, save


READ = (
    "Set the English text of a novel for a continuous reading. Hear the lines leading into the passage "
    "and those that follow. A paragraph with text is fixed. Where a paragraph offers a and b, try each "
    "in its place. Which earns its place in this scene? Listen for the turn of a thought, the speaker's "
    "own idiom, a joke landing, the pressure of a pause. Keep the image precise, the viewpoint steady "
    "and an echo alive when the next line answers it. Resist a showier phrase if it breaks the voice. "
    "Choose the strongest sequence, reading across the joins. Use tie where neither reading has an edge "
    "or the choice is unclear. Return each passage id with one selection for every paired paragraph only. "
    "Copy its id and local number and set take to a, b or tie. No rewriting or commentary."
)
CHECK = (
    "As the bilingual copy editor, read zh_focus in context and the numbered English as one scene. "
    "Test each proposed substitution in place, including its joins with other substitutions. The Chinese "
    "boundaries can overlap a neighboring clause. Use the neighbors to interpret the focus without moving "
    "any of their content into it. Keep the precise image, speaker, intent, agency, degree, rank, names, "
    "timing and the order of discovery. Refuse a new claim, lost detail, broken echo, change of viewpoint "
    "or narrowing of an ambiguity. Where the evidence leaves a change unresolved, refuse it. Each proposed "
    "paragraph can only be used verbatim or declined. Return each passage id with one selection per "
    "substitution, copying its id and local number. Set accept true only for a safe substitution and "
    "copy a short exact cue supporting the change from ONE zh_focus paragraph. Otherwise set accept "
    "false and leave cue empty. No commentary."
)


def _schema(**fields):
    item = object_schema(id=STRING, number=INTEGER, **fields)
    return object_schema(passages=array_schema(object_schema(id=STRING, selections=array_schema(item))))


READINGS = _schema(take={**STRING, "enum": ["a", "b", "tie"]})
CHECKS = _schema(accept={"type": "boolean"}, cue=STRING)


def _draw(args, drafts, alternatives, cards, method):
    if args.out.is_symlink():
        raise ValueError("Linked output directory")
    root = private_dir(args.out)
    path = root / "draw.json"
    decisions = root / "decisions.jsonl"
    proposals = root / "proposals.jsonl"
    if any(item.is_symlink() for item in (path, decisions, proposals)):
        raise ValueError("Linked output record")
    if proposals.exists() and not decisions.is_file():
        raise ValueError("Missing completed decisions")
    if path.is_file():
        _private(path.stat())
        stored = _decode(path.read_bytes())
        seed = stored.get("seed") if isinstance(stored, dict) else None
        if not isinstance(seed, str) or not re.fullmatch("[0-9a-f]{64}", seed):
            raise ValueError("Invalid private draw")
    else:
        if any((root / name).exists() for name in ("forward", "reverse", "check", "decisions.jsonl", "proposals.jsonl")):
            raise ValueError("Missing private draw")
        seed = secrets.token_hex(32)
    binding = digest([f"{method}-1", drafts, alternatives, cards, args.model, args.effort, args.batch])
    save(path, [{"seed": seed, "input": binding}])
    return seed


def _ask(cases, indices, questions, args, stage, runner):
    folder = args.out / stage
    if not indices:
        if folder.exists() or folder.is_symlink():
            raise ValueError("Unexpected inactive stage")
        return {}
    if (args.out / "decisions.jsonl").exists():
        if not all((folder / name).is_file() for name in ("plan.json", "usage.json")):
            raise ValueError("Missing completed stage")
    instruction, schema = (CHECK, CHECKS) if stage == "check" else (READ, READINGS)
    replies = workshop.ask([cases[i] for i in indices], questions, args, stage, instruction, schema, "passages", runner)
    try:
        _check(schema, {"passages": replies})
    except InferenceError:
        raise ValueError("Invalid passage selections") from None
    result = {}
    for i, card, reply in zip(indices, questions, replies, strict=True):
        items = card["substitutions"] if stage == "check" else [p for p in card["passage"] if "id" in p]
        selections = match(items, reply["selections"])
        for item, choice in zip(items, selections, strict=True):
            if item["number"] != choice["number"]:
                raise ValueError("Paragraph number does not match its ID")
        result[i] = selections
    return result


def process(cases, args, runner=None):
    return _process(cases, args, runner, method="audition")


def _process(cases, args, runner, *, method):
    if args.upstream != "fourth":
        raise ValueError("Expected the fourth-stage working copy")
    drafts, cards = workshop.prepare(cases, args)
    alternative = {"audition": "cadence", "sift": "reprise"}[method]
    alternatives = validated(cases, load(args.alternative), alternative)
    seed = _draw(args, drafts, alternatives, cards, method)
    changes = [{n: {"number": n} for n, text in card["english"] if text != other["english"][n - 1]}
               for card, other in zip(cards, alternatives, strict=True)]
    active = [i for i, items in enumerate(changes) if items]

    def token(stage, i, n=0):
        return digest([seed, stage, cards[i]["id"], n])[:24]

    # Alternate sides across a shuffled sequence of passages and shuffled positions
    # within each passage. Both local and overall counts differ by at most one.
    parity = int(seed[0], 16)
    for i in sorted(active, key=lambda i: token("side", i)):
        for n in sorted(changes[i], key=lambda n: token("side", i, n)):
            changes[i][n]["alternative_first"] = "ab"[parity % 2]
            parity += 1

    for stage in ("forward", "reverse"):
        indices = sorted(active, key=lambda i: token(stage, i))
        questions = []
        for i in indices:
            passage = []
            for n, text in cards[i]["english"]:
                if n not in changes[i]:
                    passage.append({"number": n, "text": text})
                    continue
                a, b = text, alternatives[i]["english"][n - 1]
                if changes[i][n]["alternative_first"] == ("a" if stage == "forward" else "b"):
                    a, b = b, a
                passage.append({"id": token(stage, i, n), "number": n, "a": a, "b": b})
            questions.append({"id": token(stage, i), "en_before": cards[i]["en_before"],
                              "passage": passage, "en_after": cards[i]["en_after"]})
        replies = _ask(cases, indices, questions, args, stage, runner)
        for i, selections in replies.items():
            for selection in selections:
                changes[i][selection["number"]][stage] = selection["take"]

    questions, indices = [], []
    for i in active:
        substitutions = []
        for n, item in changes[i].items():
            first = item["alternative_first"]
            second = "b" if first == "a" else "a"
            if item["forward"] == first and item["reverse"] == second:
                substitutions.append({"id": token("check", i, n), "number": n,
                                      "text": alternatives[i]["english"][n - 1]})
        if substitutions:
            indices.append(i)
            context = {key: cards[i][key] for key in ("zh_before", "zh_focus", "zh_after",
                                                       "en_before", "english", "en_after")}
            questions.append({"id": token("check", i), **context, "substitutions": substitutions})

    replies = _ask(cases, indices, questions, args, "check", runner)
    answers = [{"id": card["id"], "corrections": []} for card in cards]
    for i, selections in replies.items():
        for selection in selections:
            n, cue = selection["number"], selection["cue"]
            changes[i][n].update(accept=selection["accept"], cue=cue)
            if selection["accept"]:
                answers[i]["corrections"].append({"number": n, "cue": cue,
                                                   "replacement": alternatives[i]["english"][n - 1]})

    rows = workshop.apply(cases, drafts, cards, answers, method)
    decisions = []
    for i, row in enumerate(rows):
        for n, item in changes[i].items():
            item["applied"] = row["english"][n - 1] == alternatives[i]["english"][n - 1]
        decisions.append({"id": row["id"], "input": row["input"], "draft": digest(drafts[i]),
                          "alternative": digest(alternatives[i]), "proposal": digest(row),
                          "paragraphs": len(row["english"]), "choices": list(changes[i].values())})
    save(args.out / "decisions.jsonl", decisions)
    return rows


def _main(description, select):
    parser = workshop.parser(description)
    parser.add_argument("--alternative", required=True, type=Path)
    options = parser.parse_args()
    edit.publish(options, select(load(options.cases), options))


if __name__ == "__main__":
    _main(__doc__, process)
