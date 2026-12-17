"""Give the working English a selective read-aloud pass against the Chinese."""
import argparse
from pathlib import Path
import re

from anchored import contains, protected
from edit import batches, evidence, publish, render
from protocol import DATA_RULE, compact, digest, load, match, options, trials
from restore import SCHEMA

PROMPT = (
    "You are a bilingual novelist giving a translated Chinese cultivation novel its last line edit. "
    + DATA_RULE +
    "Read the numbered working English aloud in your mind, from the preceding lines through the next beat. "
    "Listen for where your ear stumbles or the spell breaks. Which words would this particular speaker "
    "really use here, with this listener? Where does a line explain the very thing its image or silence "
    "has just conveyed? Where does the stress fall on the wrong word? "
    "Check those places against zh_focus in context. The earlier English is reference only. "
    "For a real weakness, try a bolder recasting and a quiet cut. Keep whichever makes the writing more "
    "alive and exact. Find the verb that carries the action. Give a long sentence a shape a reader can "
    "follow in one hearing. Let an answer take its timing from the question. Keep the weight of a formal "
    "address, a deliberate echo, a withheld thought or a sudden change of pace. Preserve the writer's "
    "strangeness where it belongs. Leave strong lines alone. Avoid cosmetic synonyms, automatic shortening, "
    "stock gestures, added imagery, literal glosses and generic dramatic flourishes. "
    "Read every proposed change back against the Chinese, which governs meaning. Keep the concrete details, "
    "logic, scale, viewpoint, agency, rank, speaker, certainty, names and technical distinctions. Never "
    "make an implication explicit just to smooth the sentence. Do not draw content from neighboring clauses "
    "or assume English and Chinese paragraph breaks coincide. Keep each listed expression verbatim in its "
    "working paragraph. Preserve dialogue boundaries, quotation marks, verse breaks and paragraph order. "
    "Return one edit per ID. Give corrections only for paragraphs with a clear gain that survives the "
    "Chinese check, otherwise corrections=[]. Each correction needs its local number, the complete working "
    "paragraph with the change in place, and one short cue copied exactly from within ONE zh_focus "
    "paragraph at the point of the change. Keep the cue's punctuation exact and add no quotation marks. "
    "At most one correction per paragraph. Leave unrelated sentences intact. No commentary.\n"
)


def _layout(old, new):
    return (isinstance(new, str) and bool(new.strip()) and not re.search(r"[\r\0\u2028\u2029]", new)
            and [bool(s.strip()) for s in old.split("\n")] == [bool(s.strip()) for s in new.split("\n")])


def prepare(case, draft):
    view = evidence(case)
    lines = draft.get("english")
    if (not isinstance(lines, list) or len(lines) != len(case["english"])
            or any(not _layout(a, b) for a, b in zip(case["english"], lines))):
        raise ValueError("Invalid working paragraph map")
    expected = render(case, draft, "anchored")
    if expected["status"] == "invalid" or any(draft.get(k) != expected[k] for k in expected):
        raise ValueError("Invalid or mismatched upstream proposal")

    # Retain inherited locks even when the working sentence now begins differently.
    locks = {n: set(protected(line, line, case["terms"])) for n, line in enumerate(lines, 1)}
    for binding in draft.get("protected", []):
        n, terms = binding["number"], binding["expressions"]
        if (type(n) is not int or n not in locks or not isinstance(terms, list)
                or not all(isinstance(t, str) and t.strip() and contains(lines[n - 1], t) for t in terms)):
            raise ValueError("Inconsistent protected expressions")
        locks[n].update(terms)
    view["id"] = digest(["finish", case["id"]])[:20]
    view["earlier_english"] = view["english"]
    view["english"] = list(enumerate(lines, 1))
    view["preserve"] = [{"number": n, "expressions": sorted(terms)} for n, terms in locks.items() if terms]
    return view


def finish(case, draft, card, answer):
    lines = draft["english"].copy()
    locks = {b["number"]: b["expressions"] for b in card["preserve"]}
    seen = set()
    accepted, withheld = [], []
    for change in answer["corrections"]:
        n, cue, new = change["number"], change["cue"], change["replacement"]
        if (type(n) is not int or n in seen or not 1 <= n <= len(lines)
                or not _layout(lines[n - 1], new)):
            return render(case, {"english": []}, "finish")
        seen.add(n)
        old = lines[n - 1]
        if old == new:
            continue
        proof = {"paragraph": case["start"] + n - 1, "cue": cue}
        missing = [term for term in locks.get(n, []) if not contains(new, term)]
        unsupported = not cue.strip() or not any(cue in line for line in card["zh_focus"])
        quotes = re.findall('[“”"]', old) != re.findall('[“”"]', new)
        if missing or unsupported or quotes:
            withheld.append({**proof, "missing": missing, "unsupported": unsupported,
                             "quotation_change": quotes, "suggestion": new})
            continue
        accepted.append(proof)
        lines[n - 1] = new
    return {**render(case, {"english": lines}, "finish"), "protected": card["preserve"],
            "evidence": accepted, "withheld": withheld}


def process(cases, args, runner=None):
    ordered = match(cases, load(args.anchored))
    drafts = {d["id"]: d for d in ordered}
    cards = {c["id"]: prepare(c, d) for c, d in zip(cases, ordered, strict=True)}
    chunks = batches(cases, args.batch)
    packets = [[cards[c["id"]] for c in chunk] for chunk in chunks]
    replies = trials(args, [(PROMPT + compact(packet), SCHEMA) for packet in packets], runner)
    rows = [finish(case, drafts[case["id"]], card, answer)
            for chunk, packet, reply in zip(chunks, packets, replies, strict=True)
            for case, card, answer in zip(chunk, packet, match(packet, reply["edits"]), strict=True)]
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--anchored", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
