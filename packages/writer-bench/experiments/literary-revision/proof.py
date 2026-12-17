"""Check what the polished English implies against the Chinese before making local repairs."""
import argparse
from pathlib import Path

import finish
from edit import batches, publish
from protocol import DATA_RULE, compact, digest, load, match, options, trials
from restore import SCHEMA


PROMPT = (
    "You are a bilingual proofreader of Chinese cultivation fiction. " + DATA_RULE +
    "Read zh_focus in context. Establish what the Chinese reader knows, suspects and has yet to learn. "
    "Read the numbered working English on its own terms. What would an attentive English reader now "
    "believe happened, to whom, why, and with what certainty? The earlier English is a fallible reference. "
    "If the readings differ, locate the exact words responsible. Follow changes of subject, who speaks "
    "or merely thinks, kinship, loyalties, titles and rank. Trace parallel references back to the right "
    "people, objects or techniques. Test the direction of a cause or comparison, timing, negation, degree "
    "and scale. Look for an omitted relationship, a motive supplied by the translation, an inference "
    "treated as witnessed fact or a genuine ambiguity closed off. Check what a repeated image or a form "
    "of address tells us. A difference in wording alone is no reason to intervene. "
    "Repair only a clear, consequential difference supported by Chinese. If the English already carries "
    "the meaning or the evidence is inconclusive, leave it alone. Make the smallest natural change that "
    "restores the reading, keeping the cadence, wit, silence and the speaker's manner. Preserve the "
    "surrounding prose verbatim. Never append a gloss, flatten an idiom or explain a deliberate hint. "
    "Read the repaired sentence in its paragraph and check it again against Chinese. "
    "Neighbors are context only. The Chinese may overlap an edge of the English focus and their paragraph "
    "breaks can differ. Keep each listed expression verbatim within its working paragraph. Preserve speech "
    "boundaries, quotation marks and internal verse breaks. Return one edit per ID with corrections=[] "
    "if no repair is needed. For each changed paragraph return its local number, the complete replacement "
    "paragraph and one short verbatim cue at the point of the repair from a single zh_focus paragraph. "
    "Copy the cue exactly, including internal punctuation, without adding quotation marks. Give at most "
    "one correction per paragraph. No commentary.\n"
)


def prepare(case, draft):
    if draft.get("method") != "finish" or type(draft.get("changed")) is not int:
        raise ValueError("Expected finished proposals with integer change counts")
    # The shared validator expects the previous stage's method name. Adapt only
    # a local copy after checking the actual method, retaining all other checks.
    card = finish.prepare(case, {**draft, "method": "anchored"})
    card["id"] = digest(["proof", case["id"]])[:20]
    return card


def process(cases, args, runner=None):
    ordered = match(cases, load(args.finish))
    drafts = {d["id"]: d for d in ordered}
    cards = {c["id"]: prepare(c, d) for c, d in zip(cases, ordered, strict=True)}
    chunks = batches(cases, args.batch)
    packets = [[cards[c["id"]] for c in chunk] for chunk in chunks]
    replies = trials(args, [(PROMPT + compact(packet), SCHEMA) for packet in packets], runner)
    rows = []
    for chunk, packet, reply in zip(chunks, packets, replies, strict=True):
        answers = match(packet, reply["edits"])
        for case, card, answer in zip(chunk, packet, answers, strict=True):
            result = finish.finish(case, drafts[case["id"]], card, answer)
            rows.append({**result, "method": "proof"})
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--finish", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
