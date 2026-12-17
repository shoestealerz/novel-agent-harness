"""Edit short, uniquely located phrases of a working translation against Chinese."""
import argparse
from collections import defaultdict
from pathlib import Path
import re

from anchored import OPENERS
from detail import _prepare
from edit import batches, publish, render
from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, digest, load, match, object_schema, options, trials


PROMPT = (
    "You are a bilingual novelist editing a Chinese cultivation novel in English. " + DATA_RULE +
    "Read zh_focus with its neighbors, then listen to the numbered working English as a scene. "
    "The earlier English is fallible reference material. Find the few words that cost a line its music, "
    "weight or precision. Try a living verb in place of an abstract phrase, an idiom this speaker would "
    "use, or a cleaner landing for a sentence. Let an image or silence do its work. Keep the writer's "
    "specific imagery, diction, wit and deliberate repetitions. Avoid stock drama and cosmetic synonyms. "
    "Check the sentence with the substitution in place. Does the Chinese still say exactly this, about "
    "these people and objects, with this degree of force or doubt? Preserve agency, timing, quantities, "
    "scope, technical meanings and what the reader must infer. Never import neighboring content. "
    "Do not explain an implication, invent a detail or omit a modifier to make the prose flow. "
    "Leave the line alone unless both meaning and voice survive and the reading improves. "
    "Return one edit per ID with spans=[] when nothing earns a change. For each span give the local "
    "paragraph number, before copied exactly once from that working paragraph, after as its replacement "
    "and a short exact supporting cue from a single zh_focus paragraph, including its punctuation. "
    "Copy the smallest unique phrase. Both phrases must be nonempty, at most 12 words and 96 characters, "
    "with no outer whitespace, line breaks or quotation marks. Use whole words. Keep all names and "
    "listed expressions verbatim. Use at most three nonoverlapping spans per paragraph against the "
    "unchanged working text, covering at most half its words in total. Never return a full paragraph. "
    "Give no explanations.\n"
)
SCHEMA = object_schema(edits=array_schema(object_schema(
    id=STRING, spans=array_schema(object_schema(number=INTEGER, before=STRING, after=STRING, cue=STRING)),
)))
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ufeff]")
QUOTE = re.compile(r"""["“”‘«»]|(?<!\w)['’]|['’](?!\w)""")
WORD = re.compile(r"\w+(?:[’'-]\w+)*")


def prepare(case, draft):
    card = _prepare(case, draft, "direct")
    card["id"] = digest(["splice", case["id"]])[:20]
    # Preserve singleton names too. A capitalized common noun can be a false positive.
    locks = {item["number"]: set(item["expressions"]) for item in card["preserve"]}
    for n, line in card["english"]:
        names = {word for word in WORD.findall(line) if word[0].isupper() and word not in OPENERS}
        if names:
            locks.setdefault(n, set()).update(names)
    card["preserve"] = [{"number": n, "expressions": sorted(locks[n])} for n in sorted(locks)]
    return card


def validate_span(line, change, source, *, lexical_cue=False):
    old, new, cue = change["before"], change["after"], change["cue"]
    for text in (old, new):
        if not text.strip() or text.strip() != text or CONTROL.search(text):
            return "layout"
        if len(text) > 96 or len(WORD.findall(text)) > 12:
            return "length"
        if QUOTE.search(text):
            return "quotation_change"
    if lexical_cue and not any(c.isalnum() for c in cue):
        return "unsupported_cue"
    if not cue.strip() or not any(cue in paragraph for paragraph in source):
        return "unsupported_cue"
    start = line.find(old)
    if start < 0 or start != line.rfind(old):
        return "ambiguous_or_absent"
    end = start + len(old)
    if any(a < start < b or a < end < b for a, b in (m.span() for m in WORD.finditer(line))):
        return "partial_word"
    return None


def substitute(line, changes, source, expressions, paragraph, *, lexical_cue=False):
    accepted, withheld = [], []
    positions = []
    for change in changes:
        before, after = change["before"], change["after"]
        if before == after and before.strip():
            continue
        item = {"paragraph": paragraph, "before": before, "suggestion": after, "cue": change["cue"]}
        reason = "too_many" if len(changes) > 3 else validate_span(
            line, change, source, lexical_cue=lexical_cue)
        if reason:
            withheld.append({**item, "reason": reason, "quotation_change": reason == "quotation_change"})
            continue
        start = line.index(before)
        positions.append((start, start + len(before), item))

    # Resolve all conflicts on the unchanged draft. Neither side of an overlap wins.
    positions.sort(key=lambda span: span[0])
    for i, (start, end, item) in enumerate(positions):
        if any(a < end and b > start for j, (a, b, _) in enumerate(positions) if j != i):
            withheld.append({**item, "reason": "overlap"})
        else:
            accepted.append({**item, "start": start, "end": end})

    coverage = sum(len(WORD.findall(item["before"])) for item in accepted)
    if coverage * 2 > len(WORD.findall(line)) or any(item["before"] == line.strip() for item in accepted):
        withheld.extend({**item, "reason": "coverage"} for item in accepted)
        return line, [], withheld

    result = line
    for item in reversed(accepted):
        result = result[:item["start"]] + item["suggestion"] + result[item["end"]:]
    missing = []
    for term in expressions:
        pattern = re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)")
        if len(pattern.findall(result)) < len(pattern.findall(line)):
            missing.append(term)
    if missing:
        withheld.extend({**item, "reason": "protected", "missing": missing} for item in accepted)
        return line, [], withheld
    return result, accepted, withheld


def apply(case, draft, card, answer, *, lexical_cue=False):
    lines = draft["english"].copy()
    locks = {item["number"]: item["expressions"] for item in card["preserve"]}
    groups = defaultdict(list)
    for change in answer["spans"]:
        n = change["number"]
        if type(n) is not int or not 1 <= n <= len(lines):
            return render(case, {"english": []}, "splice")
        groups[n].append(change)
    evidence, withheld = [], []
    for n, changes in groups.items():
        lines[n - 1], accepted, rejected = substitute(
            lines[n - 1], changes, card["zh_focus"], locks.get(n, []), case["start"] + n - 1,
            lexical_cue=lexical_cue)
        evidence.extend(accepted)
        withheld.extend(rejected)
    return {**render(case, {"english": lines}, "splice"), "protected": card["preserve"],
            "evidence": evidence, "withheld": withheld}


def process(cases, args, runner=None):
    if not cases:
        raise ValueError("Expected aligned cases")
    ordered = match(cases, load(args.direct))
    drafts = {row["id"]: row for row in ordered}
    cards = {c["id"]: prepare(c, d) for c, d in zip(cases, ordered, strict=True)}
    chunks = batches(cases, args.batch)
    packets = [[cards[c["id"]] for c in group] for group in chunks]
    replies = trials(args, [(PROMPT + compact(packet), SCHEMA) for packet in packets], runner)
    rows = [apply(case, drafts[case["id"]], card, answer)
            for group, packet, reply in zip(chunks, packets, replies, strict=True)
            for case, card, answer in zip(group, packet, match(packet, reply["edits"]), strict=True)]
    return match(cases, rows)


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--direct", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
