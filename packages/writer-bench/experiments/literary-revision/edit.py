"""Batch matched English revisions using aligned Chinese evidence."""
import argparse
from pathlib import Path

from protocol import DATA_RULE, STRING, STRINGS, array_schema, compact, digest, groups, keyed, load, match, object_schema, options, save, trials

BASE = (
    "You are an expert Chinese-to-English literary translator and meticulous editor of xianxia fiction. "
    + DATA_RULE +
    "Polish the existing translation into absorbing, idiomatic English fiction. Chinese governs meaning. "
    "Preserve narrator distance, character voice, implication, agency, status, point of view, exact facts, "
    "chronology, technical distinctions, wordplay, intentional repetition and uncertainty. Keep the book's "
    "names, titles and terminology unless contradicted by the source. No explanations, added imagery, "
    "lost details, generic embellishment, Westernization, or smoothing away deliberate strangeness. "
    "Repair genuine mistranslations where the source is clear. A good line can stay. "
    "Only revise the English focus. Before/after and surrounding Chinese are context. Chinese focus bounds "
    "can include a neighboring clause. Do not import it. Preserve each English paragraph's content, order, "
    "count and any embedded verse breaks, without merging turns. Return each case's full proposed English "
    "paragraph array in the same order, even if unchanged.\n"
)
BRIEFS = {
    "direct": (
        "Give this your best publication-quality line edit. Resolve translationese, awkward syntax, dialogue, "
        "pace and rhythm. Prefer precise, vivid English that preserves the source and fits the adjacent prose."
    ),
    "voice": (
        "Edit by ear, scene by scene. Hear who is speaking to whom, who has power, what is withheld, and how "
        "far the narrator stands from the action. Trace the beat where a thought or feeling turns. "
        "Give each speaker their own syntax. Keep the physical image and the repeated word that earns a reply. "
        "Let line endings land on what matters. Read the passage aloud in your mind. Undo any stylistic "
        "flourish that displaces a fact or alters the intent in Chinese. Return only finished prose."
    ),
    "source": (
        "Read the Chinese first. Resolve elided subjects, speaker intent, rank, modality, motives, comparisons, "
        "metaphor, emphasis, time and causal direction. Hear the effect of each line before looking to the "
        "English for the book's terminology and voice. Where translation syntax leaks through, write the line "
        "as an English novelist would to achieve that effect. Check back against the Chinese for what changed "
        "or disappeared. Keep exact details without wooden literalism. Return only finished prose."
    ),
}
SCHEMA = object_schema(edits=array_schema(object_schema(id=STRING, english=STRINGS)))


def validate(case):
    for key in ("english", "chinese"):
        lines = case[key]
        if not isinstance(lines, list) or not lines or any(not isinstance(s, str) or not s.strip() for s in lines):
            raise ValueError("Expected a nonempty list of paragraphs")
    lo, hi = case["zh_focus"]
    if not 1 <= case["zh_start"] <= lo <= hi < case["zh_start"] + len(case["chinese"]):
        raise ValueError("Focus outside evidence")


def evidence(case):
    validate(case)
    start = case["zh_start"]
    source = case["chinese"]
    left, right = case["zh_focus"]
    return {
        "id": case["id"], "zh_before": source[:left-start], "zh_focus": source[left-start:right-start+1],
        "zh_after": source[right-start+1:], "names_and_terms": case["terms"],
        "before": case["before"], "english": case["english"], "after": case["after"],
    }


def batches(cases, size):
    keyed(cases)
    by_chapter = {}
    for case in cases:
        by_chapter.setdefault(case["chapter"], []).append(case)
    layers = [[g[i] for g in by_chapter.values() if i < len(g)]
              for i in range(max(map(len, by_chapter.values())))]
    if len(by_chapter) == 1:
        return groups(cases, size)
    return [batch for layer in layers for batch in groups(layer, size)]


def request(batch, method):
    return BASE + BRIEFS[method] + "\n" + compact([evidence(c) for c in batch]), SCHEMA


def render(case, proposal, method):
    old = case["english"]
    lines = proposal["english"]
    invalid = (len(lines) != len(old) or
               any(not line.strip() or "\r" in line or line.count("\n") != original.count("\n")
                   for original, line in zip(old, lines)))
    if invalid:
        lines = old
    return {
        "id": case["id"], "input": digest(case), "method": method,
        "status": "invalid" if invalid else "unchanged" if old == lines else "edited",
        "english": lines, "changed": sum(a != b for a, b in zip(lines, old, strict=True)),
    }


def process(cases, args, runner=None):
    chunks = batches(cases, args.batch)
    if args.method == "original":
        return [render(case, case, args.method) for case in cases]
    results = trials(args, [request(part, args.method) for part in chunks], runner)
    edited = [render(case, proposal, args.method)
              for chunk, answer in zip(chunks, results, strict=True)
              for case, proposal in zip(chunk, match(chunk, answer["edits"]), strict=True)]
    return match(cases, edited)


def publish(args, rows):
    save(args.out / "proposals.jsonl", rows)
    print(compact({"passages": len(rows), "paragraphs": sum(len(r["english"]) for r in rows),
                   "changed": sum(r["changed"] for r in rows),
                   "invalid": sum(r["status"] == "invalid" for r in rows)}))


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--method", required=True, choices=["original", *BRIEFS])
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    publish(args, process(load(args.cases), args))


if __name__ == "__main__":
    main()
