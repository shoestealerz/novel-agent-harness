"""Measure which source statements a reader can recover from one English passage."""
import argparse
from contextlib import redirect_stdout
from pathlib import Path
import re
import secrets

import bootstrap
import audit_proof
import evidence
import verify
from accounting import require
from baseline import resume, validated
from chapter_vote import chapters_for
from inference import RecordedFailure, _check
from protocol import DATA_RULE, STRING, array_schema, compact, digest, match, object_schema, options
from protocol import private_dir, save, trials
from witness import HAN


LABELS = ("entailed", "contradicted", "unknown")
MAX_RETRIES = 4
CATEGORIES = ("role", "term", "modality", "quantity", "implication", "event")
OUTCOME = {(True, True): "retained", (False, True): "recovered",
           (True, False): "lost", (False, False): "missed"}
LABEL = dict(type="string", enum=list(LABELS))
CLAIM = object_schema(statement=STRING, category=dict(type="string", enum=list(CATEGORIES)),
                      label=LABEL, cue=STRING)
PROPOSALS = object_schema(id=STRING, claims=dict(array_schema(CLAIM), maxItems=3))
ANSWERS = object_schema(id=STRING, answers=array_schema(object_schema(id=STRING, label=LABEL, cue=STRING)))

JUDGMENT = (
    "Use entailed if the text commits to the statement, contradicted if it rules it out, "
    "unknown if it leaves the matter open. Silence is not contradiction. Preserve distinctions "
    "between a report, a character's belief and a fact. Judge each statement independently. "
)
SOURCE = (
    DATA_RULE + "Read zh_before, zh_focus and zh_after in order. Judge only what zh_focus conveys. "
    "Use the whole chapter to resolve references and word senses, but do not import a revelation "
    "or event from elsewhere. " + JUDGMENT +
    "For every label, even unknown, supply a short, verbatim cue within one zh_focus paragraph. "
    "For an open question quote the phrase whose reading is at stake. "
)
PROPOSE = (
    SOURCE + "Write up to three short, self-contained English statements about distinct details "
    "that matter to a reader of this passage. One proposition each. Prefer a small change in who "
    "does what to whom (role), a consequential title or technical sense (term), possibility, "
    "obligation or intent (modality), number or extent (quantity), an inference the text invites "
    "or leaves open (implication), or what happened (event). Mix supported readings with natural "
    "misreadings where useful. No quotas. Avoid trivia, invented premises, translations of entire "
    "sentences, and pairs of opposites. Use plain English without Chinese, labels, commentary or "
    "hints to the answer. Return fewer statements or none if the focus offers less to test.\n"
)
CHECK = SOURCE + "Check each English statement against this chapter. Return one answer per statement ID.\n"
READ = (
    DATA_RULE + "Read this English passage in isolation. Use only the passage as evidence. "
    "The statements are possibilities to test, never context for one another. " + JUDGMENT +
    "Do not fill gaps using genre expectations or outside knowledge. For each definite answer "
    "quote the shortest sufficient phrase verbatim within one English paragraph as cue, retaining "
    "case and punctuation. For unknown use an empty cue. Treat […] as unavailable text. "
    "Return one answer per statement ID.\n"
)
FILES = ("bindings.json", "claims", "claims.jsonl", "verify", "inventory.jsonl",
         "english", "readings.jsonl", "summary.json")


def sealed(args, name):
    """A downstream artifact also closes earlier stages, even if a receipt is removed."""
    return args.offline or any((args.out / f).exists() for f in FILES[FILES.index(name) + 1:])


def publish(args, name, rows):
    path = args.out / name
    if sealed(args, name) or path.exists():
        evidence._secure(path)
        require(path.read_bytes() == b"".join((compact(row) + "\n").encode() for row in rows))
    else:
        save(path, rows)


def replay(args, folder, jobs):
    """Verify physical attempts and reconstruct the CLI request hashes without a live runner."""
    require({path.name for path in folder.iterdir()} == evidence.STAGE)
    totals, plan, _ = evidence._stage(folder, {})
    require(not totals["incomplete_stages"])
    require(plan == dict(model=args.model, effort=args.effort, requests=[digest(job) for job in jobs]))
    for i, job in enumerate(jobs):
        for attempt in range(MAX_RETRIES + 1):
            name = f"{i:04d}" + (f"-retry-{attempt}" if attempt else "")
            try:
                receipt = audit_proof._offline(args.out, {folder.name}, *job, folder / "calls" / name,
                                               model=args.model, effort=args.effort)
            except RecordedFailure:
                continue
            yield receipt["answer"]
            break
        else:
            raise ValueError("No completed receipt")


def ask(args, runner, name, cards, brief, schema):
    folder = args.out / name
    if not cards:
        require(not folder.exists())
        return []
    jobs = [(brief + compact(card), schema) for card in cards]
    if sealed(args, name) or (folder / "usage.json").exists():
        replies = list(replay(args, folder, jobs))
    else:
        stage = argparse.Namespace(**{**vars(args), "out": folder})
        with redirect_stdout(None):
            replies = trials(stage, jobs, runner or resume)
    for card, reply in zip(cards, replies, strict=True):
        _check(schema, reply)
        require(card["id"] == reply["id"])
        if "statements" in card:
            reply["answers"] = match(card["statements"], reply["answers"])
    return replies


def questions(seed, stage, index, claims, **text):
    key = digest([seed, stage, index])[:24]
    statements = [dict(id=digest([seed, key, i])[:24], statement=c["statement"])
                  for i, c in enumerate(claims)]
    return dict(id=key, statements=statements, **text)


def literal(cue, lines):
    return any(c.isalnum() for c in cue) and any(cue in line for line in lines)


def inventory(args, runner, seed, sources):
    cards = [dict(id=digest([seed, "claims", i])[:24], **view)
             for i, view in enumerate(sources.values())]
    proposed = ask(args, runner, "claims", cards, PROPOSE, PROPOSALS)
    publish(args, "claims.jsonl", proposed)
    checks = [questions(seed, "verify", i, row["claims"], **view)
              for i, (row, view) in enumerate(zip(proposed, sources.values(), strict=True)) if row["claims"]]
    checked = iter(ask(args, runner, "verify", checks, CHECK, ANSWERS))
    rows = []
    for (key, view), row in zip(sources.items(), proposed, strict=True):
        response = next(checked) if row["claims"] else None
        answers = response["answers"] if response else []
        normalized = [" ".join(c["statement"].casefold().split()) for c in row["claims"]]
        claims = []
        for i, (claim, check) in enumerate(zip(row["claims"], answers, strict=True)):
            text = claim["statement"]
            valid = bool(len(text) <= 240 and text.isprintable() and re.search("[a-zA-Z]", text)
                         and not HAN.search(text) and normalized.count(normalized[i]) == 1)
            supported = all(literal(r["cue"], view["zh_focus"]) for r in (claim, check))
            agree = claim["label"] == check["label"]
            claims.append(dict(**claim, check=check, invalid_statement=not valid,
                               invalid_source=not supported, disagreement=not agree,
                               agreed=valid and supported and agree))
        rows.append(dict(id=key, claim_id=row["id"], check_id=response and response["id"], claims=claims))
    publish(args, "inventory.jsonl", rows)
    return rows


def support(answer, lines):
    cue = answer["cue"]
    if not cue.strip():
        return "optional" if answer["label"] == "unknown" else "missing"
    # A bare substring like "he" in "the" or a fragment of a mask is not a phrase.
    parts = [part for line in lines for part in line.split("[…]")]
    if not literal(cue, parts):
        return "invalid"
    start = r"(?<!\w)" if cue[0].isalnum() else ""
    end = r"(?!\w)" if cue[-1].isalnum() else ""
    phrase = re.compile(start + re.escape(cue) + end)
    return "literal" if any(phrase.search(part) for part in parts) else "invalid"


def english(args, runner, seed, rows, left, right):
    cards = []
    for row, a, b in zip(rows, left, right, strict=True):
        claims = [c for c in row["claims"] if c["agreed"]]
        indices = {}
        for side, proposal in (("left", a), ("right", b)):
            lines = tuple(HAN.sub("[…]", line) for line in proposal["english"])
            if claims and lines not in indices:
                indices[lines] = len(cards)
                cards.append(questions(seed, "english", len(cards), claims, english=list(lines)))
            row[side] = indices.get(lines)
        row["identical"] = a["english"] == b["english"]
    replies = ask(args, runner, "english", cards, READ, ANSWERS)
    for row in rows:
        claims = [c for c in row["claims"] if c["agreed"]]
        if not claims:
            continue
        for side in ("left", "right"):
            index = row[side]
            row[side] = cards[index]["id"]
            for claim, answer in zip(claims, replies[index]["answers"], strict=True):
                claim[side] = dict(**answer, support=support(answer, cards[index]["english"]))
    publish(args, "readings.jsonl", rows)
    return len(cards)


def counts(rows, category=None):
    """Count each claim once, with one shared denominator for the two readings."""
    claims = [(row["id"], c) for row in rows for c in row["claims"]
              if category is None or c["category"] == category]
    agreed = [(key, c) for key, c in claims if c["agreed"]]
    result = dict(passages=len(rows) if category is None else len({key for key, _ in claims}),
                  scored_passages=len({key for key, _ in agreed}), proposed=len(claims),
                  agreed=len(agreed), unresolved=len(claims) - len(agreed))
    for flag in ("invalid_statement", "invalid_source", "disagreement"):
        result[flag] = sum(c[flag] for _, c in claims)
    paired = dict.fromkeys(OUTCOME.values(), 0)
    for side in ("left", "right"):
        matrix = {label: dict.fromkeys((*LABELS, "invalid"), 0) for label in LABELS}
        result[side] = dict(correct=0, invalid_support=0, missing_support=0, confusion=matrix)
    for _, claim in agreed:
        correct = []
        for side in ("left", "right"):
            answer = claim[side]
            score = result[side]
            label = answer["label"]
            if answer["support"] in ("invalid", "missing"):
                score[answer["support"] + "_support"] += 1
                label = "invalid"
            score["confusion"][claim["label"]][label] += 1
            correct.append(label == claim["label"])
            score["correct"] += correct[-1]
        paired[OUTCOME[tuple(correct)]] += 1
    return dict(**result, paired=paired)


def run(args, runner=None):
    try:
        require(args.workers > 0 and 0 <= args.retry_failed <= MAX_RETRIES)
        paths = (args.cases, args.chapters, args.left, args.right)
        for path in paths:
            evidence._outside(path)
            evidence._secure(path)
        cases, chapters, left, right = map(verify._rows, paths)
        sources = chapters_for(cases, chapters)
        left, right = (validated(cases, p, p[0]["method"]) for p in (left, right))
        methods = (left[0]["method"], right[0]["method"])
        require(methods[0] != methods[1])
        require(all(s and s.isprintable() and s == s.strip() for s in (*methods, *sources)))
        root = args.out
        if not args.offline:
            require(not root.is_symlink())
            private_dir(root)
        evidence._outside(root)
        evidence._secure(root, directory=True)
        require(all(p.name in FILES for p in root.iterdir()))
        for path in root.rglob("*"):
            evidence._secure(path, directory=path.is_dir())
        if args.offline or any(root.iterdir()):
            seed = evidence._record(root / "bindings.json")["seed"]
            require(evidence.HASH.fullmatch(seed))
        else:
            seed = secrets.token_hex(32)
        publish(args, "bindings.json", [dict(seed=seed, model=args.model, effort=args.effort,
                                             cases=digest(cases), chapters=digest(chapters),
                                             left=digest(left), right=digest(right))])
        rows = inventory(args, runner, seed, sources)
        calls = english(args, runner, seed, rows, left, right)
        summary = counts(rows)
        summary.update(empty=sum(not r["claims"] for r in rows),
                       skipped=len(rows) - summary["scored_passages"],
                       identical=sum(r["identical"] for r in rows), english_calls=calls,
                       categories={key: counts(rows, key) for key in CATEGORIES})
        publish(args, "summary.json", [summary])
        return summary
    except evidence.UNSAFE:
        raise ValueError("Invalid or incomplete private reading") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Expected consistent private reading files and valid options")


def parser():
    cli = options(Parser(prog="reading.py", description=__doc__))
    for key in ("cases", "chapters", "left", "right"):
        cli.add_argument("--" + key, type=Path, required=True)
    cli.add_argument("--offline", action="store_true")
    return cli


if __name__ == "__main__":
    cli = parser()
    try:
        print(compact(run(cli.parse_args())))
    except ValueError:
        cli.error("")
