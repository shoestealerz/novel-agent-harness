"""Find and independently verify bilingual references across a complete chapter."""
import argparse
from collections import Counter
import fcntl
import os
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory

import bootstrap
import audit_proof
import baseline
import chapter
import evidence
from accounting import require
from anchored import contains
from inference import InferenceError, _check
from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, digest, object_schema, private_dir, save, trials


SCAN = (
    "Read both languages through in order, including previous when supplied. Trace what the English "
    "reader would believe at a later mention of someone or something introduced earlier. Check ordinary "
    "objects, images, names, titles, terms of address, relationships, speakers, and facts or states that "
    "matter again. Look for concrete contradictions in the English that the Chinese does not support. "
    "A different word can evoke the same thing. Allow synonyms, deliberate uncertainty, changes of speaker "
    "or perspective and real developments in the story. Check intervening action before raising a concern. "
    "Return the id and up to eight distinct candidate pairs. Each must reach into current. Use two "
    "separate paragraphs in each language in reading order. The first may be in previous. The second "
    "must be in current. Indices en and zh are independent one-based paragraph numbers within the "
    "indicated chapter. At each end copy a short literal phrase from each corresponding paragraph, "
    "at most 120 English and 60 Chinese characters. Use whole English words. Give the suspected end "
    "(first, second, both or uncertain) and a concise English reason up to 280 characters. No rewrites. "
    "Use pairs=[] if nothing qualifies. Set complete false if you could not assess the whole reading "
    "or had to leave other concerns out. "
)
VERIFY = (
    "Read the full bilingual text independently. Examine the two marked references in context. "
    "Determine whether the Chinese actually links them, whether the English breaks that link, and "
    "where, if anywhere, the English creates a contradiction. Establish who is speaking or acting, "
    "what words refer to, how much is left implicit, and whether intervening events explain a change. "
    "Allow legitimate shifts of role, register or imagery and different words for the same thing. "
    "Do not assume that either paragraph is wrong. Set linked and broken to yes, no or uncertain. "
    "If there is no source link, use broken=no. Report fault as first, second, both, neither or uncertain. "
    "Use neither for a consistent reading. Identify an earlier-chapter fault as such if it alone is "
    "responsible. Give a brief English explanation in at most 280 characters. No proposed edits. "
    "Return the id and both anchors again. Keep previous, en and zh exactly as given. For each, independently "
    "copy the most informative literal English and Chinese cues from those numbered paragraphs, even on "
    "a negative or uncertain reading. Use whole English words, at most 120 English and 60 Chinese characters. "
)
BOOLEAN = {"type": "boolean"}
ANCHOR = object_schema(previous=BOOLEAN, en=INTEGER, zh=INTEGER, english=STRING, chinese=STRING)
SUSPECT = {**STRING, "enum": ["first", "second", "both", "uncertain"]}
PAIR = object_schema(first=ANCHOR, second=ANCHOR, suspect=SUSPECT, reason=STRING)
SCAN_SCHEMA = object_schema(id=STRING, complete=BOOLEAN, pairs=array_schema(PAIR))
ANSWER = {**STRING, "enum": ["yes", "no", "uncertain"]}
VERIFY_SCHEMA = object_schema(
    id=STRING, first=ANCHOR, second=ANCHOR, linked=ANSWER, broken=ANSWER,
    fault={**STRING, "enum": [*SUSPECT["enum"], "neither"]}, reason=STRING,
)
RESULTS = {"bindings.json", "scan.json", "verifications.jsonl", "findings.jsonl", "summary.json"}


def _numbered(edition):
    require(isinstance(edition, dict) and set(edition) == {"previous", "chinese", "english", "control"})
    previous = edition["previous"]
    require(previous is None or isinstance(previous, dict) and set(previous) == {"chinese", "english"})
    languages = ("chinese", "english")
    for book, fields in ((edition, (*languages, "control")), (previous, languages)):
        if book is None:
            continue
        for name in fields:
            lines = book[name]
            require(isinstance(lines, list) and lines and all(
                isinstance(s, str) and s.strip() and "\r" not in s and "\n" not in s and not chapter.UNSUPPORTED.search(s)
                for s in lines
            ))
            require(sum(map(len, lines)) <= (40_000 if name == "chinese" else 80_000))
    require(len(edition["english"]) == len(edition["control"]))

    def text(book):
        return {name: list(enumerate(book[name], 1)) for name in languages}

    return dict(previous=text(previous) if previous else None, current=text(edition))


def _address(anchor):
    return (anchor["previous"], anchor["en"], anchor["zh"])


def _supported(edition, anchor):
    previous, en, zh = _address(anchor)
    book = edition["previous"] if previous else edition
    if not book or not 1 <= en <= len(book["english"]) or not 1 <= zh <= len(book["chinese"]):
        return False
    english, chinese = anchor["english"], anchor["chinese"]
    return (len(english) <= 120 and english == english.strip() and any(c.isalnum() for c in english)
            and contains(book["english"][en - 1], english)
            and len(chinese) <= 60 and chinese == chinese.strip() and any(c.isalnum() for c in chinese)
            and chinese in book["chinese"][zh - 1])


def _reason(text):
    return len(text) <= 280 and re.search("[A-Za-z]", text) and not chapter.UNSUPPORTED.search(text)


def _valid(schema, answer):
    try:
        _check(schema, answer)
        return True
    except InferenceError:
        return False


def _candidates(edition, card, answer):
    """Retain every raw nomination, including failures and repeated paragraph pairs."""
    # Check the envelope separately so one malformed pair cannot invalidate its
    # neighbors. Keep unsuccessful responses even when the caller injects a runner.
    pairs = answer.get("pairs") if isinstance(answer, dict) else None
    envelope = isinstance(pairs, list) and _valid(SCAN_SCHEMA, dict(answer, pairs=[]))
    bad_scan = not envelope or answer["id"] != card["id"] or len(pairs) > 8
    seen, valid, codes = set(), [], []
    for i, pair in enumerate(pairs if isinstance(pairs, list) else []):
        if bad_scan or not _valid(PAIR, pair):
            codes.append("invalid_scan" if bad_scan else "malformed")
            continue
        first, second = pair["first"], pair["second"]
        key = _address(first), _address(second)
        if second["previous"] or not first["previous"] and (
                first["en"] >= second["en"] or first["zh"] >= second["zh"]):
            code = "order"
        elif not _supported(edition, first) or not _supported(edition, second):
            code = "evidence"
        elif not _reason(pair["reason"]):
            code = "reason"
        elif key in seen:
            code = "duplicate"
        else:
            seen.add(key)
            valid.append(i)
            code = "verify"
        codes.append(code)
    return valid, dict(answer=answer, invalid_scan=bad_scan, complete=envelope and answer["complete"], codes=codes)


def _assess(edition, card, answer):
    first, second = card["first"], card["second"]
    row = dict(first=first, second=second, status="unsupported", targets=[],
               reason="The second reading did not provide verifiable evidence for this pair.")
    if not _valid(VERIFY_SCHEMA, answer):
        return row, "malformed"
    if answer["id"] != card["id"]:
        return row, "id"
    for name in ("first", "second"):
        if _address(answer[name]) != _address(card[name]) or not _supported(edition, answer[name]):
            return row, "evidence"
    if not _reason(answer["reason"]):
        return row, "reason"

    linked, broken, fault = answer["linked"], answer["broken"], answer["fault"]
    row.update(status="uncertain", reason=answer["reason"].strip())
    if "uncertain" in (linked, broken, fault):
        return row, "uncertain"
    if broken == "no" and fault == "neither":
        row["status"] = "dismissed"
        return row, "unlinked" if linked == "no" else "consistent"
    if linked != "yes" or broken != "yes" or fault == "neither":
        return row, "inconsistent"
    targets = [card[name]["en"] for name in ("first", "second")
               if fault in (name, "both") and not card[name]["previous"]]
    if not targets:
        return row, "previous_only"
    row.update(status="confirmed", targets=targets)
    return row, "confirmed"


def _save(path, rows, replay):
    if replay or path.exists():
        evidence._secure(path)
        require(path.read_bytes() == "".join(compact(row) + "\n" for row in rows).encode())
    else:
        save(path, rows)


def _ask(args, root, phase, cards, brief, schema, replay, runner):
    folder = root / phase
    if not cards:
        require(not folder.exists())
        return []
    if folder.exists():
        require({p.name for p in folder.iterdir()} <= evidence.STAGE)
        if (folder / "calls").exists() and any((folder / "calls").iterdir()):
            require((folder / "plan.json").is_file())
    jobs = [(brief + DATA_RULE + "\n" + compact(card), schema) for card in cards]
    stage = argparse.Namespace(**{**vars(args), "out": folder})
    if replay or (folder / "usage.json").exists():
        counts, _, _ = evidence._stage(folder, {})
        require(not counts["incomplete_stages"])

        def offline(prompt, schema, out, **kwargs):
            return audit_proof._offline(root, {phase}, prompt, schema, out, **kwargs)

        with TemporaryDirectory() as tmp:
            stage.out = Path(tmp) / phase
            stage.retry_failed = 4
            answers = trials(stage, jobs, offline)
            for name in ("plan.json", "usage.json"):
                require((stage.out / name).read_bytes() == (folder / name).read_bytes())
            return answers
    return trials(stage, jobs, runner or baseline.resume)


def _run(edition, text, args, root, runner):
    for path in root.rglob("*"):
        evidence._secure(path, directory=path.is_dir())
    files = {p.name for p in root.iterdir()}
    require(files <= RESULTS | {"scan", "verify"})
    replay = args.offline or "summary.json" in files
    if replay:
        require(RESULTS <= files)
    if files & {"verify", "verifications.jsonl", "findings.jsonl"}:
        require("scan.json" in files)
    if "findings.jsonl" in files:
        require("verifications.jsonl" in files)
    if files:
        seed = evidence._record(root / "bindings.json")["seed"]
        require(isinstance(seed, str) and re.fullmatch("[0-9a-f]{64}", seed))
    else:
        seed = secrets.token_hex(32)
    binding = dict(version=1, seed=seed, edition=digest(edition), model=args.model, effort=args.effort)
    _save(root / "bindings.json", [binding], replay)
    scan = dict(id=digest([seed, "scan"])[:24], **text)
    raw, = _ask(args, root, "scan", [scan], SCAN, SCAN_SCHEMA, replay or "scan.json" in files, runner)
    require(digest(edition) == binding["edition"])
    indices, log = _candidates(edition, scan, raw)
    _save(root / "scan.json", [log], replay)
    # The second reader sees no initial assessment, suspected end or prior reasoning.
    cards = [dict(id=digest([seed, "verify", j])[:24], **text,
                  first=raw["pairs"][i]["first"], second=raw["pairs"][i]["second"])
             for j, i in enumerate(indices)]
    require(len({c["id"] for c in [scan, *cards]}) == len(cards) + 1)
    answers = _ask(args, root, "verify", cards, VERIFY, VERIFY_SCHEMA, replay or "verifications.jsonl" in files, runner)
    rows, judgments = [], []
    for i, card, answer in zip(indices, cards, answers, strict=True):
        row, code = _assess(edition, card, answer)
        rows.append(row)
        judgments.append(dict(index=i, answer=answer, code=code))
    require(digest(edition) == binding["edition"])
    _save(root / "verifications.jsonl", judgments, replay)
    _save(root / "findings.jsonl", rows, replay)

    reasons = Counter(j["code"] for j in judgments)
    statuses = Counter(r["status"] for r in rows)
    duplicates = log["codes"].count("duplicate")
    invalid = len(log["codes"]) - duplicates - len(rows)
    summary = dict(
        candidates=len(log["codes"]), invalid=invalid, duplicates=duplicates, verified=len(rows),
        **{status: statuses[status] for status in ("confirmed", "dismissed", "uncertain", "unsupported")},
        targets=len({n for row in rows for n in row["targets"]}),
        invalid_scan=int(log["invalid_scan"]), incomplete_scan=int(not log["complete"]),
        invalid_evidence=log["codes"].count("evidence") + reasons["evidence"],
        malformed=log["codes"].count("malformed") + reasons["malformed"],
        disputed=reasons["consistent"] + reasons["unlinked"], previous_only=reasons["previous_only"],
        inconsistent=reasons["inconsistent"],
        incomplete=int(bool(log["invalid_scan"] or not log["complete"] or invalid
                            or statuses["unsupported"] or statuses["uncertain"])),
    )
    _save(root / "summary.json", [summary], replay)
    return rows, summary


def run(edition, args, runner=None):
    """Return private pairs and numeric counts. The control is bound but never shown."""
    try:
        text = _numbered(edition)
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
        raise ValueError("Check the bilingual edition, private records and saved reference readings.") from None
