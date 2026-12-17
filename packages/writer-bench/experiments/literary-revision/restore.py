"""Restore a source detail in an economical line edit, with explicit textual evidence."""
import argparse
from pathlib import Path

from edit import batches, evidence, publish, render
from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, digest, load, match, object_schema, options, trials

PROMPT = (
    "You are the bilingual accuracy editor for a literary Chinese cultivation novel. " + DATA_RULE +
    "The numbered English is a polished working copy. Read zh_focus as a scene, keeping the neighboring text "
    "separate. What would a careful Chinese reader notice that is lost, added, or changed in this English? "
    "Check the exact subject, addressee and target, inner versus spoken words, rank, strength, cause and "
    "inference, time, uncertainty, degrees, concrete images and wordplay. Do not invent specificity where "
    "the author leaves a thing unnamed. Preserve established terms and relationships. "
    "Restore those details in the fewest natural English words that do them justice. Prefer replacing a vague "
    "verb, reviving the image, changing word order or cutting a false implication to bolting on an explanation. "
    "Preserve cadence, wit, restraint and a speaker's diction. A faithful idiomatic rendering is enough. "
    "Keep sentences untouched when a change would only make them more literal. "
    "Return corrections only, one per changed local paragraph number. Each correction must include ONE short, "
    "verbatim Chinese cue copied without alteration from inside a single zh_focus paragraph, and the whole "
    "replacement English paragraph, retaining any unrelated lines, verse breaks and quotation boundaries. "
    "Keep the correction within its original paragraph. No quotation marks around the cue. "
    "Return an empty corrections array for any passage needing no change.\n"
)
SCHEMA = object_schema(edits=array_schema(object_schema(
    id=STRING, corrections=array_schema(object_schema(number=INTEGER, cue=STRING, replacement=STRING)),
)))


def card(case, draft):
    normalized = render(case, draft, "economy")
    if (normalized["status"] == "invalid" or
            any(normalized[k] != draft[k] for k in ("id", "input", "method", "status", "changed"))):
        raise ValueError("Invalid or mismatched economic revision")
    view = evidence(case)
    view["id"] = digest(["restore-v1", case["id"]])[:16]
    view["english"] = list(enumerate(draft["english"], 1))
    return view


def apply(case, draft, item):
    text = draft["english"].copy()
    source = evidence(case)["zh_focus"]
    used = set()
    cues = []
    for change in item["corrections"]:
        n, cue = change["number"], change["cue"]
        if (type(n) is not int or n in used or not 1 <= n <= len(text) or not cue.strip()
                or not any(cue in line for line in source)):
            return render(case, {"english": []}, "restore")
        if text[n - 1] != change["replacement"]:
            cues.append({"paragraph": case["start"] + n - 1, "cue": cue})
            text[n - 1] = change["replacement"]
        used.add(n)
    result = render(case, {"english": text}, "restore")
    result["evidence"] = cues if result["status"] != "invalid" else []
    return result


def process(cases, args, runner=None):
    ordered = match(cases, load(args.economy))
    drafts = {r["id"]: r for r in ordered}
    inputs = {c["id"]: card(c, d) for c, d in zip(cases, ordered, strict=True)}
    chunks = batches(cases, args.batch)
    requests = [[inputs[c["id"]] for c in chunk] for chunk in chunks]
    answers = trials(args, [(PROMPT + compact(rows), SCHEMA) for rows in requests], runner)
    revisions = []
    for chunk, group, answer in zip(chunks, requests, answers, strict=True):
        for case, reply in zip(chunk, match(group, answer["edits"]), strict=True):
            revisions.append(apply(case, drafts[case["id"]], reply))
    return match(cases, revisions)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--economy", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
