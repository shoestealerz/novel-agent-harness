"""Compose one English reading from the Chinese, existing prose and two anonymous alternatives."""
import argparse
from pathlib import Path

from edit import SCHEMA, batches, evidence, publish, render
from protocol import DATA_RULE, compact, digest, load, match, options, trials

BRIEF = (
    "You are the final bilingual literary editor of a Chinese xianxia novel. "
    + DATA_RULE +
    "Make the scene live in English as the same writer's work. Read zh_focus in context first. "
    "Locate the turn of thought or action. Hear the narrator's distance, who has power, what a speaker "
    "won't say and which word or image carries the reply. Then read the existing translation (english) "
    "and the two unranked alternatives. All three can be wrong in the same place. "
    "Where they differ, return to the Chinese. Track who acts, speaks, knows or merely suspects what. "
    "Check pronouns, negation, degree, numbers, comparisons, chronology, causation, rank, kinship and "
    "cultivation mechanics. Recover dropped particulars. Keep established names, titles and terms unless "
    "clearly contradicted. Preserve genuine ambiguity. Never fill a silence with a motive or gloss. "
    "Choose the strongest faithful reading of each beat. Keep a line or an entire passage intact when "
    "it works. Write past all three versions when you can do better. Give the scene one continuous ear. "
    "Let each character's diction and syntax reveal them. Keep the precise image, the deliberate echo, "
    "the formal courtesy or the abrupt stop that gives a line its force. Free stiff English from Chinese "
    "word order. Cut redundant scaffolding and easy intensifiers. Resist added color and stock drama. "
    "Read through the joins with before and after. Check every added claim and every loss against Chinese. "
    "The Chinese paragraph breaks need not match the English. Leave neighboring material outside the focus. "
    "Follow english for paragraph count, order, speech turns, quotation style and embedded verse breaks. "
    "Check opening and closing marks across paragraphs, including dialogue continuing outside the excerpt. "
    "Return one edit per ID with the full English focus as an array of nonempty paragraphs, even when "
    "unchanged. No notes, headings or commentary.\n"
)


def _drafts(cases, path, method):
    proposals = match(cases, load(path))
    drafts = {}
    for case, proposal in zip(cases, proposals, strict=True):
        lines = proposal.get("english")
        if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
            raise ValueError("Expected English paragraph arrays")
        expected = render(case, proposal, method)
        if expected["status"] == "invalid" or any(
            proposal.get(k) != expected[k] for k in ("method", "input", "status", "changed")
        ):
            raise ValueError("Invalid or mismatched upstream proposal")
        drafts[case["id"]] = lines
    return drafts


def process(cases, args, runner=None):
    if not cases:
        raise ValueError("No passages to synthesize")
    chunks = batches(cases, args.batch)
    voice = _drafts(cases, args.voice, "voice")
    source = _drafts(cases, args.source, "source")
    # Balance order across the comparison independently of row order and draft contents.
    ranked = sorted(voice, key=lambda key: digest(["synthesis-order", key]))
    swapped = set(ranked[::2])
    cards = {}
    for case in cases:
        key = case["id"]
        versions = [voice[key], source[key]]
        if key in swapped:
            versions.reverse()
        cards[key] = {**evidence(case), "id": digest(["synthesis-card", key])[:20], "alternatives": versions}

    packets = [[cards[c["id"]] for c in part] for part in chunks]
    answers = trials(args, [(BRIEF + compact(packet), SCHEMA) for packet in packets], runner)
    rows = []
    for part, packet, answer in zip(chunks, packets, answers, strict=True):
        edits = match(packet, answer["edits"])
        rows.extend(render(case, edit, "synthesis") for case, edit in zip(part, edits, strict=True))
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--voice", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
