"""Suggest a single, unverified English repair at either end of a bilingual reference."""
import fcntl
import os
import re
import secrets
import unicodedata

import bootstrap
from accounting import require
import evidence
from protocol import INTEGER, STRING, digest, object_schema, private_dir
import reference_audit as audit


PROMPT = (
    "Read the complete bilingual chapters in order. Trace the two marked references through the intervening "
    "action. What, if anything, would an English reader understand differently from the Chinese? Consider "
    "the point of view and the moment at which a reader is meant to learn something. Allow natural variation "
    "in language, deliberate ambiguity and changes in the story. Decide independently whether a concrete "
    "inconsistency exists. Choose unchanged if the English works. Choose uncertain if the link, the fault "
    "or a safe repair is in doubt. A plausible alternative alone is insufficient. "
    "Only for a clear contradiction, choose first or second to repair that one English reference. Either "
    "end can be at fault. Never edit previous. Use the chosen current English paragraph number. Repair "
    "the smallest phrase that recovers the source connection. Keep the speaker's voice, register, restraint, "
    "cadence and every other detail. Do not polish elsewhere, explain an implication or add a new fact. "
    "Copy before exactly and uniquely, including whole words. The change itself must touch the marked "
    "English phrase. Give only its replacement in after. Each span must have 1 to 12 words, at most 96 "
    "characters, with at most six words changing on either side. Keep quotation boundaries. Use plain "
    "English, single spaces, no outer spaces, markup, Han characters or line breaks. "
    "For first_cue and second_cue copy short exact Chinese phrases supporting the repair, each overlapping "
    "the marked Chinese words in its own numbered paragraph, at most 60 characters each. For unchanged "
    "or uncertain use number 0 and leave both spans and cues empty. Return the id and a short English "
    "reason describing your reading in at most 280 characters. Make no claim of approval. "
)
PAIR = object_schema(first=audit.ANCHOR, second=audit.ANCHOR)
SCHEMA = object_schema(
    id=STRING, choice={**STRING, "enum": ["first", "second", "unchanged", "uncertain"]},
    number=INTEGER, before=STRING, after=STRING, first_cue=STRING, second_cue=STRING, reason=STRING,
)
RESULTS = {"bindings.json", "responses.jsonl", "patches.jsonl", "summary.json"}
WORD = re.compile(r"\w+(?:[-‐‑'’]\w+)*")
QUOTES = re.compile(r"""["“”„‟«»‹›‘‚‛「」『』＂]|(?<!\w)['’]|['’](?!\w)""")
MARKUP = re.compile(r"[<>&\[\]{}*_#|~\\\x60]|://|(?:javascript|mailto|data):|www\.", re.I)
EMBEDDED = re.compile(
    r"<[^<>]*>|\[[^\[\]]*\]\([^()]*\)|&[#a-z0-9]+;|(?:\w{1,16}://|www\.|mailto:|javascript:|data:)\S+", re.I,
)


def _validate(edition, pairs):
    text = audit._numbered(edition)
    require(isinstance(pairs, list) and len(pairs) <= 8)
    seen = set()
    for pair in pairs:
        require(audit._valid(PAIR, pair))
        a, b = pair["first"], pair["second"]
        require(audit._supported(edition, a) and audit._supported(edition, b))
        require(not b["previous"] and (a["previous"] or a["en"] < b["en"] and a["zh"] < b["zh"]))
        key = audit._address(a), audit._address(b)
        require(key not in seen)
        seen.add(key)
    return text


def _plain(text):
    return (text and text == text.strip() and "  " not in text
            and not any(unicodedata.category(c)[0] in "CM" or c.isspace() and c != " " for c in text)
            and not MARKUP.search(unicodedata.normalize("NFKC", text)))


def _touches(line, cue, start, end, *, english=False):
    """Only look for occurrences that could share a lexical character with the change."""
    pattern = re.escape(cue)
    if english:
        pattern = r"(?<!\w)" + pattern + r"(?!\w)"
    # A lookahead includes overlapping literal occurrences.
    lower, upper = max(0, start - len(cue) + 1), min(len(line), end + len(cue))
    for hit in re.compile("(?=" + pattern + ")").finditer(line, lower, upper):
        pos = hit.start()
        if pos >= end:
            break
        if any(c.isalnum() for c in line[max(pos, start):min(pos + len(cue), end)]):
            return True
    return False


def _evidence(edition, anchor, cue):
    if not audit._supported(edition, dict(anchor, chinese=cue)):
        return False
    book = edition["previous"] if anchor["previous"] else edition
    line = book["chinese"][anchor["zh"] - 1]
    return any(_touches(line, anchor["chinese"], hit.start(), hit.start() + len(cue))
               for hit in re.finditer("(?=" + re.escape(cue) + ")", line))


def _whole(line, start, end):
    return not any(m.start() < start < m.end() or m.start() < end < m.end() for m in WORD.finditer(line))


def _change(before, after):
    """Isolate the words affected, excluding unchanged wording used to locate a span."""
    old, new = list(WORD.finditer(before)), list(WORD.finditer(after))
    if not 1 <= len(old) <= 12 or not 1 <= len(new) <= 12:
        return None
    left, a, b = 0, len(old), len(new)
    while left < min(a, b) and old[left][0] == new[left][0]:
        left += 1
    while min(a, b) > left and old[a - 1][0] == new[b - 1][0]:
        a -= 1
        b -= 1
    if not 1 <= max(a, b) - left <= 6:
        return None
    # For a word insertion the cue must touch a word immediately beside the insertion.
    if a == left:
        return old[max(0, left - 1)].start(), old[min(left, len(old) - 1)].end()
    return old[left].start(), old[a - 1].end()


def _boundaries(span):
    """Keep enclosing quotes on their original side. Never edit across a speech boundary."""
    boundaries = []
    for quote in QUOTES.finditer(span):
        after_word = bool(WORD.search(span[:quote.start()]))
        if after_word and WORD.search(span[quote.end():]):
            return None
        boundaries.append((quote[0], after_word))
    return boundaries


def _replace(line, anchor, before, after):
    if not all(len(s) <= 96 and _plain(s) for s in (before, after)):
        return None
    if any(unicodedata.name(c, "").startswith(("CJK", "IDEOGRAPHIC"))
           for c in unicodedata.normalize("NFKC", after)):
        return None
    start = line.find(before)
    end = start + len(before)
    if start < 0 or start != line.rfind(before) or not _whole(line, start, end):
        return None
    changed = _change(before, after)
    if not changed or not _touches(line, anchor, start + changed[0], start + changed[1], english=True):
        return None
    result = line[:start] + after + line[end:]
    if not _whole(result, start, start + len(after)):
        return None
    # Plain words can still complete a tag or link that straddles the chosen span.
    if any(mark.start() < start + len(after) and start < mark.end() for mark in EMBEDDED.finditer(result)):
        return None
    boundaries = _boundaries(before)
    if boundaries is None or boundaries != _boundaries(after) or QUOTES.findall(line) != QUOTES.findall(result):
        return None
    return result


def _evaluate(index, card, edition, answer):
    row = dict(index=index, status="withheld", number=0, before="", after="", text="",
               reason="The proposed edit could not be validated.")
    if not audit._valid(SCHEMA, answer) or answer["id"] != card["id"]:
        return row, "response"
    reason, choice = answer["reason"], answer["choice"]
    if not audit._reason(reason) or not _plain(reason):
        return row, "reason"
    n, before, after = answer["number"], answer["before"], answer["after"]
    if choice == "uncertain":
        row["reason"] = "The editor could not establish a definite repair."
        return row, "uncertain"
    if choice == "unchanged":
        if n or before or after or answer["first_cue"] or answer["second_cue"]:
            return row, "contradiction"
        return dict(row, status="unchanged", reason=reason), "unchanged"
    target = card[choice]
    if target["previous"] or n != target["en"]:
        return row, "target"
    if not all(_evidence(edition, card[k], answer[k + "_cue"]) for k in ("first", "second")):
        return row, "evidence"
    result = _replace(edition["english"][n - 1], target["english"], before, after)
    if result is None or sum(map(len, edition["english"])) - len(before) + len(after) > 80_000:
        return row, "span"
    return dict(index=index, status="proposed", number=n, before=before, after=after,
                text=result, reason=reason), "proposed"


def _run(edition, text, args, root, runner):
    for path in root.rglob("*"):
        evidence._secure(path, directory=path.is_dir())
    files = {p.name for p in root.iterdir()}
    require(files <= RESULTS | {"edit"})
    replay = args.offline or "summary.json" in files
    if replay:
        require(RESULTS <= files)
    require("patches.jsonl" not in files or "responses.jsonl" in files)
    if files:
        seed = evidence._record(root / "bindings.json")["seed"]
        require(isinstance(seed, str) and re.fullmatch("[0-9a-f]{64}", seed))
    else:
        seed = secrets.token_hex(32)
    binding = dict(version=1, seed=seed, edition=digest(edition), pairs=digest(args.pairs),
                   model=args.model, effort=args.effort)
    audit._save(root / "bindings.json", [binding], replay)
    cards = [dict(id=digest([seed, "patch", i])[:24], **text, first=p["first"], second=p["second"])
             for i, p in enumerate(args.pairs)]
    require(len({card["id"] for card in cards}) == len(cards))
    answers = audit._ask(args, root, "edit", cards, PROMPT, SCHEMA, replay or "responses.jsonl" in files, runner)
    require(binding["edition"] == digest(edition) and binding["pairs"] == digest(args.pairs))
    records, rows = [], []
    for i, (card, answer) in enumerate(zip(cards, answers, strict=True)):
        row, code = _evaluate(i, card, edition, answer)
        records.append(dict(index=i, id=card["id"], answer=answer, code=code))
        rows.append(row)
    counts = {label: sum(r["status"] == label for r in rows) for label in ("proposed", "unchanged", "withheld")}
    summary = dict(n=len(rows), **counts)
    audit._save(root / "responses.jsonl", records, replay)
    audit._save(root / "patches.jsonl", rows, replay)
    audit._save(root / "summary.json", [summary], replay)
    return rows, summary


def run(edition, args, runner=None):
    """Return independent candidate repairs for separate comparison, without applying them."""
    try:
        text = _validate(edition, args.pairs)
        require(type(args.workers) is int and args.workers > 0 and type(args.offline) is bool)
        require(type(args.retry_failed) is int and 0 <= args.retry_failed <= 4)
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.model))
        require(args.effort in ("medium", "high", "xhigh", "max"))
        root = args.out.expanduser()
        require(not root.is_symlink())
        if args.offline:
            evidence._outside(root)
        else:
            root = private_dir(root)
        evidence._secure(root, directory=True)
        fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH if args.offline else fcntl.LOCK_EX)
            return _run(edition, text, args, root, runner)
        finally:
            os.close(fd)
    except evidence.UNSAFE:
        raise ValueError("Check the edition, literal anchor pairs and private repair records.") from None
