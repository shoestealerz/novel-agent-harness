"""Read two anonymous versions of a single English paragraph in bilingual context."""
import argparse
from hashlib import sha256
import hmac
import re
import secrets

import bootstrap
import audit_proof
import chapter
import evidence
from accounting import require
from baseline import resume
from inference import RecordedFailure, _check
from protocol import DATA_RULE, INTEGER, STRING, compact, digest, object_schema, private_dir, save, trials


ANCHOR = object_schema(previous={"type": "boolean"}, en=INTEGER, zh=INTEGER, english=STRING, chinese=STRING)
SCHEMA = object_schema(
    id=STRING, choice={**STRING, "enum": ["A", "B", "neither", "uncertain"]},
    finding={**STRING, "enum": ["repair", "variation", "meaning_damage", "english_damage",
                               "both_faulty", "uncertain"]},
    meaning_ok={"type": "boolean"}, english_ok={"type": "boolean"},
    target=ANCHOR, link=ANCHOR, reason=STRING,
)
PROMPT = (
    "Read two English translations of the same scene against the complete Chinese. The numbered "
    "paragraph marked null in current.english takes A in one reading and B in the other. Everything "
    "else is shared. Read both in place with the preceding chapter if available. Paragraph numbers "
    "are local to each chapter and language. The translation may join or divide source paragraphs. "
    "Trace a specific reference beyond the marked paragraph, looking both earlier and later. Does "
    "one wording restore a material connection that the other actually breaks? Check who is speaking, "
    "which person, relationship, thing or image recurs, and how actions or states develop. Distinguish "
    "a genuine contradiction from synonyms, a change of address, an intentional echo, an ambiguity "
    "or a real turn in the story. A repeated noun alone proves nothing. "
    "Choose A or B with finding repair only if it fixes the connection and introduces no other loss. "
    "Check meaning_ok for all source details and implications and english_ok for idiomatic English, "
    "character voice and rhythm in context. Neither more literal wording nor smoother style wins by "
    "itself. If both readings work, choose neither with variation. Also choose neither if both are "
    "faulty (both_faulty) or a possible repair comes at a cost (meaning_damage or english_damage). "
    "If context or reference is unclear choose uncertain with finding uncertain. "
    "For A or B provide two short literal bilingual anchors. At target quote distinctive words in "
    "the preferred paragraph that do not also occur in the other version, plus exact supporting "
    "Chinese. At link quote another English paragraph and its own Chinese evidence. For both give "
    "previous (true only for the preceding chapter), en and zh (one-based paragraph numbers), "
    "english and chinese (contiguous verbatim excerpts, whole English words, at most 160 characters "
    "each). Otherwise use false, zeroes and empty quotes for unused anchors. Give a brief English "
    "reason in one line and copy the id. " + DATA_RULE + "\n"
)
REASONS = {
    "control": "Both readings found that the alternative restores a source connection without other loss.",
    "proposal": "Both readings preferred the current paragraph for the source connection.",
    "tie": "Neither reading found a safe, material improvement over the other version.",
    "disagreement": "The two readings did not agree on which wording preserves the connection.",
    "abstain": "At least one reading lacked sufficient evidence for a decision.",
    "identical": "The two paragraphs are identical.",
}


def _line(value):
    return (isinstance(value, str) and value and value == value.strip() and "\n" not in value
            and "\r" not in value and not chapter.UNSUPPORTED.search(value))


def _validate(edition, args):
    require(isinstance(edition, dict) and set(edition) == {"chinese", "english", "control", "previous"})
    books = [edition]
    if edition["previous"] is not None:
        previous = edition["previous"]
        require(isinstance(previous, dict) and set(previous) == {"chinese", "english"})
        books.append(previous)
    for book in books:
        for language in book.keys() - {"previous"}:
            lines = book[language]
            require(isinstance(lines, list) and lines and all(map(_line, lines)))
            require(sum(map(len, lines)) <= (40_000 if language == "chinese" else 80_000))
    english, control = edition["english"], edition["control"]
    require(len(english) == len(control))
    require(isinstance(args.targets, list))
    size = sum(map(len, english))
    previous_number = 0
    for n in args.targets:
        require(type(n) is int and previous_number < n <= len(english))
        require(size - len(english[n - 1]) + len(control[n - 1]) <= 80_000)
        previous_number = n
    require(type(args.workers) is int and args.workers > 0)
    require(type(args.retry_failed) is int and 0 <= args.retry_failed <= 4)
    require(type(args.offline) is bool and args.effort in ("medium", "high", "xhigh", "max"))
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", args.model))


def _context(book, slot=None):
    return dict(chinese=list(enumerate(book["chinese"], 1)),
                english=[(n, None if n == slot else line) for n, line in enumerate(book["english"], 1)])


def _draw(edition, settings, seed):
    """Use separate secret draws for the initial position and both public identifiers."""
    secret = bytes.fromhex(seed)
    signature = digest(settings)

    def token(purpose, n):
        return hmac.digest(secret, compact([signature, purpose, n]).encode(), "sha256").hex()

    previous = _context(edition["previous"]) if edition["previous"] is not None else None
    bindings, jobs = [], []
    for number in settings["targets"]:
        versions = dict(proposal=edition["english"][number - 1], control=edition["control"][number - 1])
        if versions["proposal"] == versions["control"]:
            continue
        current = _context(edition, number)
        sides = list(versions)
        if int(token("position", number)[0], 16) % 2:
            sides.reverse()
        for order in range(2):
            key = token(order, number)[:32]
            a, b = sides[order], sides[1 - order]
            bindings.append(dict(number=number, id=key, a=a))
            card = dict(id=key, paragraph=number, previous=previous, current=current, A=versions[a], B=versions[b])
            jobs.append((PROMPT + compact(card), SCHEMA))
    require(len({b["id"] for b in bindings}) == len(jobs))
    return bindings, jobs


def _literal(quote, line, english=False):
    if (not _line(quote) or len(quote) > 160 or not any(c.isalnum() for c in quote)
            or quote not in line):
        return False
    return not english or re.search(r"(?<!\w)" + re.escape(quote) + r"(?!\w)", line) is not None


def _supported(edition, number, side, target, link):
    if target["previous"] or target["en"] != number:
        return False
    preferred = "control" if side == "control" else "english"
    other = "english" if preferred == "control" else "control"
    quote = target["english"]
    if not _literal(quote, edition[preferred][number - 1], True) or _literal(quote, edition[other][number - 1], True):
        return False
    source = edition["chinese"]
    if not 1 <= target["zh"] <= len(source) or not _literal(target["chinese"], source[target["zh"] - 1]):
        return False
    book = edition["previous"] if link["previous"] else edition
    if book is None or not link["previous"] and link["en"] == number:
        return False
    if not 1 <= link["en"] <= len(book["english"]) or not 1 <= link["zh"] <= len(book["chinese"]):
        return False
    line = book["chinese"][link["zh"] - 1]
    if not _literal(link["english"], book["english"][link["en"] - 1], True) or not _literal(link["chinese"], line):
        return False
    if not link["previous"] and target["zh"] == link["zh"]:
        # Two English paragraphs may split one source paragraph. Require two
        # non-overlapping occurrences there, even for a word repeated verbatim.
        a, b = target["chinese"], link["chinese"]
        return line.find(a) + len(a) <= line.rfind(b) or line.find(b) + len(b) <= line.rfind(a)
    return True


def _verdict(edition, binding, answer):
    _check(SCHEMA, answer)
    reason = answer["reason"]
    if answer["id"] != binding["id"] or not _line(reason) or not re.search("[A-Za-z]", reason):
        return "unsupported"
    choice, finding = answer["choice"], answer["finding"]
    if choice == "uncertain":
        return "uncertain"
    if choice == "neither":
        return "tie" if finding in ("variation", "meaning_damage", "english_damage", "both_faulty") else "unsupported"
    if finding != "repair" or not answer["meaning_ok"] or not answer["english_ok"]:
        return "unsupported"
    side = binding["a"]
    if choice == "B":
        side = "control" if side == "proposal" else "proposal"
    if not _supported(edition, binding["number"], side, answer["target"], answer["link"]):
        return "unsupported"
    return side


def _decisions(edition, targets, bindings, answers):
    readings = []
    votes = {n: [] for n in targets}
    for binding, answer in zip(bindings, answers, strict=True):
        verdict = _verdict(edition, binding, answer)
        reading = dict(id=binding["id"], verdict=verdict, answer=answer)
        readings.append(reading)
        votes[binding["number"]].append(reading)
    rows = []
    for number, group in votes.items():
        pair = [r["verdict"] for r in group]
        if not pair:
            outcome = "identical"
        elif "unsupported" in pair or "uncertain" in pair:
            outcome = "abstain"
        elif pair[0] != pair[1]:
            outcome = "disagreement"
        else:
            outcome = pair[0]
        reason = REASONS[outcome]
        if outcome in ("control", "proposal"):
            links = [r["answer"]["link"] for r in group]
            locations = {(link["previous"], link["en"], link["zh"]) for link in links}
            if len(locations) == 1:
                previous, en, zh = locations.pop()
                where = "the preceding chapter" if previous else "this chapter"
                reason += f" See English paragraph {en} and Chinese paragraph {zh} in {where}."
        rows.append(dict(number=number, outcome=outcome, reason=reason))
    summary = dict(n=len(rows), compared=len(bindings) // 2, requests=len(bindings))
    summary.update({name: sum(row["outcome"] == name for row in rows) for name in REASONS})
    summary.update({k: sum(r["verdict"] == k for r in readings) for k in ("unsupported", "uncertain")})
    return rows, readings, summary


def _external(runner, prompt, schema, out, **kwargs):
    """Keep injected test results separate from signed-in CLI receipts."""
    path = out.parent.parent / f"external-{out.name}.json"
    request = digest([prompt, schema, kwargs])
    if path.exists():
        record = evidence._record(path)
        require(record.pop("sha256") == digest(record) and record["request"] == request)
        if record["status"] == "failed":
            raise RecordedFailure(record)
        require(record["status"] == "complete")
        return dict(record["result"], cached=True)
    require(runner is not None)
    try:
        result = runner(prompt, schema, out, **kwargs)
    except RecordedFailure as failure:
        record = dict(request=request, status="failed", reason="External runner failed",
                      seconds=failure.seconds, usage=failure.usage)
        save(path, [dict(record, sha256=digest(record))])
        raise
    record = dict(request=request, status="complete", result={k: result[k] for k in ("answer", "usage", "seconds")})
    save(path, [dict(record, sha256=digest(record))])
    return dict(record["result"], cached=False)


def _exact(path, records):
    evidence._secure(path)
    require(path.read_bytes() == "".join(compact(r) + "\n" for r in records).encode())


def _replay(root, jobs, settings):
    """Only read receipts, including all failed attempts before each success."""
    stage = root / "compare"
    if not jobs:
        require(not stage.exists())
        return []
    kwargs = dict(model=settings["model"], effort=settings["effort"])
    _exact(stage / "plan.json", [dict(**kwargs, requests=[digest(job) for job in jobs])])
    if not settings["external"]:
        totals, _, _ = evidence._stage(stage, {})
        require(not totals["incomplete_stages"])
    answers = []
    calls = 0
    for i, (prompt, schema) in enumerate(jobs):
        for attempt in range(5):
            calls += 1
            suffix = f"-retry-{attempt}" if attempt else ""
            path = stage / "calls" / f"{i:04d}{suffix}"
            try:
                if settings["external"]:
                    result = _external(None, prompt, schema, path, **kwargs)
                else:
                    result = audit_proof._offline(root, {"compare"}, prompt, schema, path, **kwargs)
            except RecordedFailure:
                continue
            answers.append(result["answer"])
            break
        else:
            raise ValueError("Missing successful reading")
    require(evidence._record(stage / "usage.json")["calls"] == calls)
    return answers


def _seal(root):
    # Pin file bytes as well as structured request and answer checks. This
    # catches a missing result even if the other artifacts remain replayable.
    files = {}
    for path in sorted(root.rglob("*")):
        if path == root / "seal.json":
            continue
        evidence._secure(path, directory=path.is_dir())
        files[str(path.relative_to(root))] = None if path.is_dir() else sha256(path.read_bytes()).hexdigest()
    return dict(sha256=digest(files))


def run(edition, args, runner=None):
    """Return private target decisions and public counts. Never apply an alternative."""
    try:
        _validate(edition, args)
        root = args.out.expanduser()
        require(not root.is_symlink())
        if not args.offline:
            root = private_dir(root)
        evidence._outside(root)
        evidence._secure(root, directory=True)
        for path in root.rglob("*"):
            evidence._secure(path, directory=path.is_dir())

        fresh = not any(root.iterdir())
        completed = args.offline or any((root / name).exists() for name in
                                        ("seal.json", "summary.json", "choices.jsonl", "readings.jsonl"))
        path = root / "bindings.json"
        if fresh:
            require(not completed)
            seed, external = secrets.token_hex(32), runner is not None
        else:
            saved = evidence._record(path)
            seed, external = saved["seed"], saved["external"]
            require(re.fullmatch("[a-f0-9]{64}", seed) and type(external) is bool)
            if completed:
                _exact(root / "seal.json", [_seal(root)])
            else:
                require(external == (runner is not None))

        settings = dict(version=1, edition=digest(edition), targets=args.targets, model=args.model,
                        effort=args.effort, external=external)
        bindings, jobs = _draw(edition, settings, seed)
        manifest = dict(**settings, seed=seed, bindings=bindings)
        if fresh:
            save(path, [manifest])
        else:
            _exact(path, [manifest])

        stage = root / "compare"
        if completed or (stage / "usage.json").exists():
            answers = _replay(root, jobs, settings)
        elif jobs:
            options = argparse.Namespace(out=stage, workers=args.workers, retry_failed=args.retry_failed,
                                         model=args.model, effort=args.effort)

            def call(prompt, schema, out, **kwargs):
                if external:
                    return _external(runner, prompt, schema, out, **kwargs)
                return resume(prompt, schema, out, **kwargs)

            answers = trials(options, jobs, call)
        else:
            require(not stage.exists())
            answers = []

        rows, readings, summary = _decisions(edition, args.targets, bindings, answers)
        publish = _exact if completed else save
        publish(root / "readings.jsonl", readings)
        publish(root / "choices.jsonl", rows)
        publish(root / "summary.json", [summary])
        if not completed:
            save(root / "seal.json", [_seal(root)])
        return rows, summary
    except evidence.UNSAFE:
        raise ValueError("Check the bilingual paragraphs, target numbers and private comparison records") from None
