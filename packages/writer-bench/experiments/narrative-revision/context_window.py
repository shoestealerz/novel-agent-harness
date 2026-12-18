"""Collect bounded, chapter-local evidence around an original bilingual case."""
from collections import Counter, defaultdict
import re

import bootstrap
from terminology import phrase, words


def context(case, chapter, previous=None, *, budget=3000):
    """Return whole neighbors and optional earlier usage within a shared character limit."""
    if type(budget) is not int or budget < 0:
        raise ValueError("Expected a nonnegative character budget")
    _validate_pair(chapter)
    _validate_pair(case)
    if case["chapter"] != chapter["chapter"]:
        raise ValueError("Wrong focus chapter")
    if previous is not None:
        _validate_pair(previous)
        if previous["chapter"] != chapter["chapter"] - 1:
            raise ValueError("Expected the immediately preceding chapter")

    bounds = case.get("zh_focus")
    if not isinstance(bounds, list) or len(bounds) != 2:
        raise ValueError("Missing Chinese focus range")
    first, last = bounds
    start, base = case.get("start"), case.get("zh_start")
    if any(type(n) is not int or n < 1 for n in (start, base, first, last)):
        raise ValueError("Invalid paragraph index")
    zh, en = chapter["chinese"], chapter["english"]
    end = start - 1 + len(case["english"])
    if (en[start - 1:end] != case["english"]
            or zh[base - 1:base - 1 + len(case["chinese"])] != case["chinese"]
            or not base <= first <= last < base + len(case["chinese"])):
        raise ValueError("Focus differs from the original chapter")
    proof = case.get("alignment", {})
    if not isinstance(proof, dict):
        raise ValueError("Invalid alignment record")
    for key, index in (("first", first), ("last", last)):
        if key in proof and (type(proof[key]) is not int or proof[key] != index):
            raise ValueError("Focus conflicts with the alignment range")
        if key + "_cue" in proof:
            cue = proof[key + "_cue"]
            if not isinstance(cue, str) or not cue.strip() or cue.strip() not in zh[index - 1]:
                raise ValueError("Unsupported alignment boundary")

    # Pop nearest first. Each stack is a copy, including when the focus is at an edge.
    stacks = {
        "zh_before": zh[:first - 1], "zh_after": zh[last:][::-1],
        "en_before": en[:start - 1], "en_after": en[end:][::-1],
    }
    result = {key: [] for key in stacks}
    result["prior_terms"] = []
    nearest = sum(len(stacks[k][-1]) for k in ("zh_before", "zh_after") if stacks[k])
    allowance = min(180, budget // 10, budget - nearest)
    if previous is not None and allowance > 0:
        for pair in _prior_terms(previous, zh[first - 1:last], case["english"]):
            cost = sum(map(len, pair))
            if cost <= allowance:
                result["prior_terms"].append(pair)
                allowance -= cost
                budget -= cost

    while budget and any(stacks.values()):
        for key in ("zh_before", "zh_after", "zh_before", "zh_after", "en_before", "en_after"):
            if not stacks[key]:
                continue
            line = stacks[key].pop()
            if len(line) > budget:
                # Never make an older paragraph look adjacent by skipping over a gap.
                stacks[key].clear()
                continue
            result[key].append(line)
            budget -= len(line)
    result["zh_before"].reverse()
    result["en_before"].reverse()
    return result


def _validate_pair(row):
    if not isinstance(row, dict) or type(row.get("chapter")) is not int or row["chapter"] < 1:
        raise ValueError("Invalid chapter number")
    for key in ("english", "chinese"):
        lines = row.get(key)
        if (not isinstance(lines, list) or not lines
                or any(not isinstance(s, str) or not s.strip() or "\r" in s or "\0" in s for s in lines)):
            raise ValueError("Expected nonempty original paragraphs")


def _titles(line):
    parsed = words(line)
    for start, end in parsed[3]:
        term = phrase(parsed, start, end).removesuffix("'s")
        offset = parsed[1][start].start()
        if len(term) <= 60 and line.startswith(term, offset):
            yield term, offset


def _grams(line):
    for run in re.finditer(r"[\u3400-\u9fff]{2,}", line):
        for i in range(run.start(), run.end() - 1):
            # Length nine is only a check for a clipped eight-character candidate.
            for j in range(i + 2, min(run.end(), i + 9) + 1):
                yield line[i:j], i


def _repeated(lines, extract):
    total = sum(map(len, lines))
    offset = 0
    mentions = defaultdict(list)
    for i, line in enumerate(lines):
        for term, position in extract(line):
            mentions[term].append((i, (offset + position + len(term) / 2) / total))
        offset += len(line)
    return {term: hits for term, hits in mentions.items()
            if len(hits) >= 2 and len({lines[i] for i, _ in hits}) >= 2}


def _prior_terms(previous, chinese, english):
    local = Counter(title for line in english for title, _ in _titles(line))
    if not local:
        return []
    titles = _repeated(previous["english"], _titles)
    if not local.keys() & titles.keys():
        return []
    grams = _repeated(previous["chinese"], _grams)
    # If an extension always occurs, never present the shared fragment as a term.
    nested = {part for term, hits in grams.items() if len(term) > 2
              for part in (term[1:], term[:-1]) if len(grams[part]) == len(hits)}
    same_count = len(previous["english"]) == len(previous["chinese"])
    sources = Counter()
    targets = Counter()
    candidates = {}
    for zh, source in grams.items():
        if zh in nested or len(zh) > 8:
            continue
        for en, target in titles.items():
            if len(source) != len(target):
                continue
            # Require matching distributions, even for competitors absent from this focus.
            if same_count:
                match = all(i == j for (i, _), (j, _) in zip(source, target))
            else:
                match = (source[-1][1] - source[0][1] > 0.08 and target[-1][1] - target[0][1] > 0.08
                         and all(abs(x - y) <= 0.04 for (_, x), (_, y) in zip(source, target)))
            if match:
                sources[zh] += 1
                targets[en] += 1
                if en in local:
                    candidates[en] = zh

    raw = "\n".join(previous["chinese"])
    result = []
    for en, zh in candidates.items():
        if sources[zh] > 1 or targets[en] > 1:
            continue
        if sum(line.count(zh) for line in chinese) != local[en]:
            continue
        # Demand evidence for each word boundary, possibly in different mentions.
        if re.search(r"(?<!\w)" + zh, raw) and re.search(zh + r"(?!\w)", raw):
            result.append([zh, en])
    return sorted(result, key=lambda pair: (-len(grams[pair[0]]), -len(pair[0]), pair))
