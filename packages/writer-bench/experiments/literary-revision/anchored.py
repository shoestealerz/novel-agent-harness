"""Reconcile an economical edit with Chinese while protecting shared English terminology."""
import argparse
import re
from pathlib import Path

from edit import batches, publish, render
from protocol import DATA_RULE, compact, digest, load, match, options, trials
from restore import SCHEMA, card

PROMPT = (
    "You are the final Chinese-English literary line editor of a cultivation novel. " + DATA_RULE +
    "The numbered English is the working copy. The earlier English draft is reference only. Read the Chinese "
    "with its neighbors, then the working copy as one scene. Repair the exact points where they diverge. "
    "Find lost images, wordplay, callbacks or emphasis, ambiguous pronouns made definite, changes in degree, "
    "time or direction, shifts of thought into speech, misread titles and roles, invented specifics, omitted "
    "causes or consequences. Restore a telling physical detail or deliberate hesitation without explaining "
    "what it means. Keep natural, economical diction. Give the line the speaker's social register and the "
    "right weight at the end. Keep silence and implication. Do not turn a concise line into an explanation. "
    "Preserve each listed expression verbatim within its numbered paragraph. The two English readings agree "
    "on it. In particular, do not translate a technical name anew from the surface sense of its characters. "
    "Use only details licensed by zh_focus. A neighboring passage can share its edge. No additions from context. "
    "Only replace paragraphs that benefit from a substantive repair. Return at most one complete replacement "
    "per local paragraph number, preserving unrelated wording, dialogue boundaries and any verse line breaks. "
    "Give ONE short verbatim Chinese cue for each correction from a single zh_focus paragraph without adding "
    "punctuation or quotation marks. Return corrections=[] when the working passage stands.\n"
)
# Conservatively use complete title-case runs. A list of ordinary sentence openers
# prevents a leading article or conjunction from becoming part of a protected name.
WORD = r"[A-Z][a-zA-Z]+(?:[-’'][A-Za-z]+)*"
PHRASE = re.compile(rf"(?<!\w){WORD}(?: (?:of (?:the )?|the |and )?{WORD})+(?!\w)")
OPENERS = set("A An The At As When Then But Yet And Or So His Her My Its Your Their If It For With "
              "To In From On Of By He She They We That This Once Only Now After Before Even Whether Outside Inside Under Over Behind Beyond Towards Across Around Near Into During Upon Since".split())


def contains(line, phrase):
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", line) is not None


def protected(earlier, working, glossary):
    options = set()
    for match_ in PHRASE.finditer(working):
        words = match_.group().split()
        while words and (words[0] in OPENERS or words[0].islower()):
            words.pop(0)
        if len(words) >= 2:
            options.add(" ".join(words))
    options.update(en for _, en in glossary if en and contains(working, en))
    return sorted((p for p in options if contains(earlier, p)), key=lambda x: (-len(x), x))


def prepare(case, draft):
    info = card(case, draft)
    info["id"] = digest(["anchored-1", case["id"]])[:16]
    info["earlier_english"] = case["english"]
    info["preserve"] = [
        {"number": i, "expressions": terms}
        for i, (old, text) in enumerate(zip(case["english"], draft["english"], strict=True), 1)
        if (terms := protected(old, text, case["terms"]))
    ]
    return info


def combine(case, draft, focus, answer):
    text = draft["english"].copy()
    bindings = {r["number"]: r["expressions"] for r in focus["preserve"]}
    seen = set()
    withheld, accepted = [], []
    for entry in answer["corrections"]:
        n, cue, new = entry["number"], entry["cue"], entry["replacement"]
        if (type(n) is not int or n in seen or not 1 <= n <= len(text) or not new.strip()
                or "\r" in new or new.count("\n") != text[n-1].count("\n")):
            return render(case, {"english": []}, "anchored")
        seen.add(n)
        if new == text[n - 1]:
            continue
        missing = [term for term in bindings.get(n, []) if not contains(new, term)]
        proof = {"paragraph": case["start"] + n - 1, "cue": cue}
        if not cue.strip() or not any(cue in line for line in focus["zh_focus"]):
            withheld.append({**proof, "reason": "unsupported_cue", "suggestion": new})
            continue
        if missing:
            withheld.append({**proof, "missing": missing, "suggestion": new})
            continue
        accepted.append(proof)
        text[n - 1] = new
    result = render(case, {"english": text}, "anchored")
    if result["status"] != "invalid":
        result.update(evidence=accepted, withheld=withheld, protected=focus["preserve"])
    return result


def process(cases, args, runner=None):
    ordered = match(cases, load(args.economy))
    drafts = {r["id"]: r for r in ordered}
    focus = {c["id"]: prepare(c, d) for c, d in zip(cases, ordered, strict=True)}
    chunks = batches(cases, args.batch)
    packets = [[focus[c["id"]] for c in part] for part in chunks]
    replies = trials(args, [(PROMPT + compact(p), SCHEMA) for p in packets], runner)
    rows = [combine(c, drafts[c["id"]], focus[c["id"]], a)
            for part, packet, reply in zip(chunks, packets, replies, strict=True)
            for c, a in zip(part, match(packet, reply["edits"]), strict=True)]
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--economy", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
