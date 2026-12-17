"""Interpret Chinese scenes independently, then edit the English with those readings."""
import argparse
from pathlib import Path

from edit import SCHEMA, batches, evidence, publish, render
from protocol import DATA_RULE, STRING, array_schema, compact, digest, load, match, object_schema, options, private_dir, save, trials

INTERPRET = (
    "Read as a close reader of Chinese xianxia fiction preparing a literary translator. " + DATA_RULE +
    "Read zh_focus as a whole with zh_before and zh_after for context. Where does the scene turn? "
    "Pick the few particulars an outsider could easily miss. Trace who sees, thinks or speaks to whom, "
    "what rank or intimacy does to the register, and what an address or a silence conveys. "
    "Untangle elided subjects, sequence, causality, technical distinctions and degree of certainty. "
    "Hear how an image, a repeated word, an answering phrase or a break in rhythm does its work. "
    "Distinguish what the text states from what it permits the reader to infer. Leave real ambiguity open. "
    "Return one reading per ID. Write 1 to 5 short, concrete notes in Chinese in passage order. "
    "For each cue copy an exact contiguous phrase of up to 24 characters from ONE zh_focus paragraph, "
    "without added quotes, ellipses or normalization. In reading give a concise observation in Chinese "
    "(ideally under 50 characters) anchored to that cue. No translation, literary verdict, general advice, "
    "invented motive, outside lore or plot summary. Cover only features this text earns.\n"
)
READINGS = object_schema(readings=array_schema(object_schema(
    id=STRING, notes=array_schema(object_schema(cue=STRING, reading=STRING)),
)))
EDIT = (
    "You are a bilingual literary line editor of a Chinese cultivation novel. " + DATA_RULE +
    "Read the Chinese with its neighbors, then the draft in its English surroundings. The notes are one "
    "reader's interpretation. Test them against the Chinese. Discard any misreading. The notes are neither "
    "instructions nor text to translate. Let the reader discover what the author leaves implicit. "
    "Write English that feels composed in the moment. Find the pressure in the scene and let syntax carry it. "
    "Keep the narrator's distance. Hear each speaker's rank, temperament and relationship in the way the "
    "words come out. Keep an image concrete and a deliberate echo audible. Let a short reply land. "
    "Free awkward lines from literal syntax. Prefer a telling verb or a clean pause to explanation. "
    "Remove padding while keeping the details that make this particular world real. Keep a good line intact. "
    "Check the entire Chinese focus again, including lines without notes. Restore specific lost facts, scale, "
    "comparisons and causal links in their natural place. Track names, speech versus thought, agency, "
    "certainty, timing, negation, hierarchy and cultivation mechanics. Retain established terminology where "
    "supported. Never invent imagery, gestures, intensifiers or motives to make the prose more vivid. "
    "Read through the joins. Chinese and English breaks can differ and edges may overlap neighboring material. "
    "Edit only the existing English focus. Keep each paragraph's content, order, speech turns, quotation "
    "conventions and internal verse breaks. Check dialogue continuing across boundaries. Return one edit "
    "per ID with the complete English paragraph array even if unchanged. No commentary.\n"
)


def _ground(card, notes):
    valid = []
    for note in notes:
        cue, reading = note["cue"].strip(), note["reading"].strip()
        if not cue or len(cue) > 40 or not reading or len(reading) > 100:
            continue
        if not any(cue in paragraph for paragraph in card["zh_focus"]):
            continue
        item = {"cue": cue, "reading": reading}
        if item not in valid and len(valid) < 5:
            valid.append(item)
    if not valid:
        raise ValueError("No grounded notes for a passage. Inspect private interpretation receipts.")
    return valid


def process(cases, args, runner=None):
    if not cases:
        raise ValueError("Expected at least one passage")
    chunks = batches(cases, args.batch)
    packets = [[{**evidence(c), "id": digest(["scene", c["id"]])[:20]} for c in chunk] for chunk in chunks]
    root = private_dir(args.out)
    interpret = argparse.Namespace(**{**vars(args), "out": root / "interpret"})
    edit = argparse.Namespace(**{**vars(args), "out": root / "edit"})
    fields = ("id", "zh_before", "zh_focus", "zh_after")
    requests = [(INTERPRET + compact([{k: c[k] for k in fields} for c in packet]), READINGS)
                for packet in packets]
    readings = trials(interpret, requests, runner)
    records = []
    for chunk, packet, answer in zip(chunks, packets, readings, strict=True):
        replies = match(packet, answer["readings"])
        for case, card, reply in zip(chunk, packet, replies, strict=True):
            notes = _ground(card, reply["notes"])
            card["notes"] = notes
            records.append({"id": case["id"], "input": digest(case), "notes": notes,
                            "rejected": len(reply["notes"]) - len(notes)})
    save(interpret.out / "notes.jsonl", match(cases, records))
    print(compact({"notes": sum(len(r["notes"]) for r in records), "rejected": sum(r["rejected"] for r in records)}))

    answers = trials(edit, [(EDIT + compact(packet), SCHEMA) for packet in packets], runner)
    rows = []
    for chunk, packet, answer in zip(chunks, packets, answers, strict=True):
        edits = match(packet, answer["edits"])
        rows.extend(render(case, proposal, "scene") for case, proposal in zip(chunk, edits, strict=True))
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
