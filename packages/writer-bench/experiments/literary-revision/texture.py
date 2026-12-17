"""Recover concrete imagery and rhetorical turns lost in polished English."""
import argparse
from pathlib import Path

from edit import batches, publish
from finish import finish
from proof import prepare
from protocol import DATA_RULE, compact, digest, load, match, options, trials
from restore import SCHEMA


PROMPT = (
    "You are a Chinese-English literary translator with an ear for the individual writer. " + DATA_RULE +
    "Read zh_focus with its neighbors before reading the numbered working English. Picture what the "
    "Chinese actually makes visible. Follow the body, the object, the direction of a movement and the "
    "physical action of the verb, even where the image is strange. Listen for a sentence that accumulates "
    "detail then breaks off, a question answered in kind, a word that returns with a different force. "
    "Notice who can be blunt with whom and where formality, intimacy, irony or narrative distance shifts. "
    "Now read the working prose. Where did the reader get the gist but lose the particular thing seen, "
    "the shape of the thought or the speaker's way of saying it? The earlier English is reference only. "
    "Recover those losses in living English. Recast a clause so the image itself does the work. Let "
    "syntax carry a turn of feeling. Give a reply its exact register and timing. Preserve deliberate "
    "parallelism and meaningful repetition. A conventional idiom may have no live image in context. "
    "Distinguish it from a fresh metaphor and from a literal event in this cultivation world. "
    "Keep the passage plain where the writer is plain. Add no image, gesture, motive, emphasis or gloss. "
    "Respect silence and uncertainty. Keep the facts, agency, relationships, chronology, scale and "
    "technical distinctions exact. Read the revised lines into their surroundings. Retain a change only "
    "when the Chinese warrants it and the English carries the effect naturally. Keep the rest verbatim. "
    "The focus edges can overlap context and paragraph breaks can differ. Never import neighboring "
    "material. Keep each listed expression verbatim within its numbered working paragraph. Preserve "
    "paragraph order, verse line breaks, dialogue boundaries and quotation marks. "
    "Return one edit per ID with corrections=[] if nothing is lost. For each changed local number give "
    "one complete replacement paragraph and one short, exact cue from within a single zh_focus paragraph "
    "where the effect occurs. Copy the cue with its punctuation intact and no added quotes. No commentary.\n"
)


def process(cases, args, runner=None):
    drafts = {d["id"]: d for d in match(cases, load(args.finish))}
    chunks = batches(cases, args.batch)
    packets = []
    for chunk in chunks:
        packet = []
        for case in chunk:
            card = prepare(case, drafts[case["id"]])
            card["id"] = digest(["texture", case["id"]])[:20]
            packet.append(card)
        packets.append(packet)
    replies = trials(args, [(PROMPT + compact(packet), SCHEMA) for packet in packets], runner)
    rows = []
    for chunk, packet, reply in zip(chunks, packets, replies, strict=True):
        answers = match(packet, reply["edits"])
        for case, card, answer in zip(chunk, packet, answers, strict=True):
            result = finish(case, drafts[case["id"]], card, answer)
            rows.append({**result, "method": "texture"})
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
