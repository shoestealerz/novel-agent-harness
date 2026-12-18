"""Use earlier turns of phrase to edit the voice of the current scene."""
from collections import Counter, defaultdict
import re

import workshop
from context_window import _grams, _prior_terms, _titles, _validate_pair
from edit import evidence
from protocol import compact, digest, load, save
from restore import SCHEMA

LIMIT = 2400
QUOTED = re.compile(r'["“「『]')
ADDRESS = re.compile(r'["“「『]\s*([\u3400-\u9fff]{2,3})[，,！!？?：:]')
SPEAKER = re.compile(
    r'(?<![\u3400-\u9fff])([\u3400-\u9fff]{2,3}?)(?:低声|沉声|轻声|朗声|应声|笑着|笑|反|又)?'
    r'[说问答道喝喊][，,:：]?["“「『]'
)
LIGHT = set("了的得地也就在有是个这那着过又都便才把被和与而但却还将去来他她你我它们说向为到一不只些下上")
COMMON = re.compile(
    "点了点头|摇了摇头|开口说道|看了一眼|过了一会|与此同时|就在此时|听到这话|怎么可能|"
    "不知道|不由得|原来如此|没想到|这时候|说完这话|只见他|可是|不过|然后|就是"
)
PROMPT = (
    "Edit the numbered English passage of a Chinese novel. Hear who is speaking to whom in zh_focus, "
    "what each can afford to say and what each leaves unsaid. Give a memorable voice its own timing. "
    "A subordinate may be blunt with one listener and exquisitely careful with another. Preserve shifts "
    "in respect, intimacy, irony and restraint. Let the narrator keep a different distance. "
    "Optional echoes are separate extracts from earlier in the book sharing a phrase. A repeated phrase "
    "does not identify a speaker. Even the tentative English companions can be misaligned or wrong. "
    "Use them only where the current Chinese supports the same usage, relationship or deliberate callback. "
    "Avoid imposing a catchphrase or archaic register. Bring no earlier events, imagery, explanations "
    "or later revelations into the scene. Read neighbors as context only. A partial boundary can overlap "
    "neighboring action. Earlier English and term hints can be mistaken. "
    "Choose the most natural line that preserves the present meaning, ambiguity, emphasis and order of "
    "discovery. Keep strong lines and unrelated wording intact. Preserve listed expressions, quotation "
    "marks, speaker boundaries, verse breaks and paragraph divisions. Return one edit per ID, with "
    "corrections=[] when nothing earns a change. For each changed paragraph give its local number, full "
    "replacement and one short exact cue from a single zh_focus paragraph at the change. A quote from "
    "an earlier scene cannot support a correction. At most one correction per paragraph."
)


def _companions(previous, pairs):
    """Require two independent recurring terms and a unique intersection on each side."""
    if len(pairs) < 2:
        return {}
    chinese, english = defaultdict(list), defaultdict(list)
    for i, line in enumerate(previous["chinese"]):
        signature = tuple(zh for zh, _ in pairs if zh in line)
        if len(signature) >= 2:
            chinese[signature].append(i)
    for i, line in enumerate(previous["english"]):
        titles = {term for term, _ in _titles(line)}
        signature = tuple(zh for zh, en in pairs if en in titles)
        if len(signature) >= 2:
            english[signature].append(i)
    matches = {}
    for signature, sources in chinese.items():
        targets = english.get(signature, [])
        if len(sources) != 1 or len(targets) != 1:
            continue
        i, j = sources[0], targets[0]
        zh, en = previous["chinese"][i], previous["english"][j]
        spans = sorted((zh.index(term), len(term)) for term in signature)
        if any(a + length > b for (a, length), (b, _) in zip(spans, spans[1:])):
            continue
        if bool(QUOTED.search(zh)) == bool(QUOTED.search(en)):
            matches[i] = j
    return matches


def _ranked(focus, previous, terms, excluded):
    addresses = {s for line in focus for s in ADDRESS.findall(line)}
    # Remove routine turns before indexing so a repeated fragment cannot qualify on its own.
    wanted = Counter(s for line in focus for s, _ in _grams(COMMON.sub("。", line)))
    hits, frequency, unique = {}, Counter(), {}
    for i, line in enumerate(previous):
        if len(line) > 220:
            excluded["long"] += 1
            continue
        key = re.sub(r"\W", "", line)
        if key in unique:
            excluded["duplicate"] += 1
            if not QUOTED.search(line) or QUOTED.search(previous[unique[key]]):
                continue
        unique[key] = i
    for i in unique.values():
        shared = {s for s, _ in _grams(COMMON.sub("。", previous[i])) if s in wanted}
        if shared:
            hits[i] = shared
            frequency.update(shared)
        else:
            excluded["unmatched"] += 1

    ranked = []
    for i, shared in hits.items():
        line = previous[i]
        spoken = bool(QUOTED.search(line))
        voices = addresses.intersection(ADDRESS.findall(line)) | set(SPEAKER.findall(line))
        scores = {}
        for s in shared:
            repeated = frequency[s] >= 2 or wanted[s] >= 2
            if s not in terms:
                if len(set(s) - LIGHT) < 2:
                    continue
                if s not in voices and len(s) < (3 if repeated else 4):
                    continue
            score = len(s) + 4 * (s in terms or s in voices) + 3 * repeated + 3 * spoken
            scores[s] = score
        if not scores:
            excluded["weak"] += 1
            continue
        ordered = sorted(scores, key=lambda s: (-scores[s], -len(s), s))
        ranked.append((scores[ordered[0]], i, ordered))
    return sorted(ranked, reverse=True)


def _cost(items):
    # Include the added comma, field name, JSON punctuation, escapes and local indices.
    return len(compact({"echoes": items})) - 1 if items else 0


def retrieve(case, previous, *, budget=LIMIT):
    """Build the private retrieval record. Only its excerpts may reach the model."""
    if type(budget) is not int or not 0 <= budget <= LIMIT:
        raise ValueError("Invalid earlier-scene budget")
    _validate_pair(case)
    if any(type(n) is not int for n in (case["zh_start"], *case["zh_focus"])):
        raise ValueError("Invalid focus bounds")
    focus = evidence(case)["zh_focus"]
    items, locations = [], []
    excluded = dict.fromkeys(("long", "duplicate", "unmatched", "weak", "covered", "limit", "budget"), 0)
    omitted = dict.fromkeys(("no_anchor", "long", "budget"), 0)
    if previous is not None:
        _validate_pair(previous)
        if previous["chapter"] != case["chapter"] - 1:
            raise ValueError("Expected the immediately preceding chapter")
        pairs = _prior_terms(previous, focus, case["english"])
        terms = {zh for zh, _ in pairs + case["terms"]}
        companions = _companions(previous, pairs)
        covered = set()
        for _, i, shared in _ranked(focus, previous["chinese"], terms, excluded):
            phrase = next((s for s in shared if s not in covered), None)
            if phrase is None:
                excluded["covered"] += 1
                continue
            if len(items) == 8:
                excluded["limit"] += 1
                continue
            entry = {"index": len(items) + 1, "phrase": phrase, "zh": previous["chinese"][i]}
            if _cost([*items, entry]) > budget:
                excluded["budget"] += 1
                continue
            location = {"index": entry["index"], "zh": i + 1}
            if i not in companions:
                omitted["no_anchor"] += 1
            else:
                j = companions[i]
                en = previous["english"][j]
                with_english = dict(entry, tentative_english=en)
                if len(en) > 360:
                    omitted["long"] += 1
                elif _cost([*items, with_english]) > budget:
                    omitted["budget"] += 1
                else:
                    entry = with_english
                    location["en"] = j + 1
            items.append(entry)
            locations.append(location)
            covered.update(shared)
    return {"previous": digest(previous) if previous is not None else None,
            "echoes": items, "locations": locations, "characters": _cost(items),
            "excluded": excluded, "omitted_english": omitted}


def process(cases, args, runner=None):
    drafts, cards = workshop.prepare(cases, args)
    chapters = {row["chapter"]: row for row in load(args.chapters)}
    records = []
    for case, draft, card in zip(cases, drafts, cards, strict=True):
        record = retrieve(case, chapters.get(case["chapter"] - 1))
        records.append({"id": case["id"], "input": draft["input"], "draft": digest(draft), **record})
        if record["echoes"]:
            card["echoes"] = record["echoes"]
    save(args.out / "echoes.jsonl", records)
    answers = workshop.ask(cases, cards, args, "recall", PROMPT, SCHEMA, "edits", runner)
    return workshop.apply(cases, drafts, cards, answers, "echoes")


if __name__ == "__main__":
    workshop.main(process, __doc__)
