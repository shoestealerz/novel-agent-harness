"""Verify a registered locator search and export uninterrupted pairs for sampling."""
import argparse
from collections import Counter
from pathlib import Path

import bootstrap
import audit_proof
import correspondence
import evidence
import locate
from accounting import require
from inference import RecordedFailure
from protocol import compact, digest, match, private_dir, save
from verify import _rows


RANGES = ((111, 195), (259, 378))
RADIUS = 18
BATCH = 3
MODEL = "gpt-6.3-astra"
EFFORT = "high"


def _answer(folder, index, prompt):
    """Only the frozen CLI request can discharge a saved attempt. Never run the CLI."""
    for attempt in range(5):
        name = f"{index:04d}" + (f"-retry-{attempt}" if attempt else "")
        try:
            result = audit_proof._offline(folder.parent, {folder.name}, prompt, locate.SCHEMA,
                                          folder / "calls" / name, model=MODEL, effort=EFFORT)
        except RecordedFailure:
            continue
        return result["answer"]["matches"]
    raise ValueError("Missing completed search attempt")


def _verify_search(folder, english, chinese, rows):
    """Rebuild locator cards in memory, including candidate eligibility and anonymous ordering."""
    targets = {n: locate._card(r, 450) for n, r in english.items() if r["status"] == "ok"}
    cards = {n: locate._card(r, 240) for n, r in chinese.items() if r["status"] == "ok"}
    by_id = {q["id"]: n for n, q in targets.items()}
    candidates = {c["id"]: n for n, c in cards.items()}
    require(len(by_id) == len(targets) and len(candidates) == len(cards) and not by_id.keys() & candidates.keys())
    config = dict(english=digest(english), chinese=digest(chinese), start=min(english), end=max(english),
                  radius=RADIUS, batch=BATCH, targets=by_id, candidates=candidates)
    require(compact(evidence._record(folder / "search.json")) == compact(config))
    eligible = {n: [key for key, source in candidates.items() if abs(source - n) <= RADIUS] for n in targets}
    source_rows = {key: chinese[n] for key, n in candidates.items()}
    batches = list(locate._batches(eligible, BATCH))
    if batches:
        totals, plan, _ = evidence._stage(folder, {})
        require(not totals["incomplete_stages"] and len(plan["requests"]) == len(batches))
        require(plan["model"] == MODEL and plan["effort"] == EFFORT)
    else:
        require(not any((folder / name).exists() or (folder / name).is_symlink() for name in evidence.STAGE))

    checks = {n: [] for n in english}
    for i, (pending, pool) in enumerate(batches):
        queries = sorted((dict(targets[n], eligible=ids) for n, ids in pending.items()), key=lambda q: q["id"])
        packet = dict(english=queries, chinese=[cards[candidates[key]] for key in pool])
        prompt = locate.PROMPT + compact(packet)
        require(plan["requests"][i] == digest([prompt, locate.SCHEMA]))
        answers = match(queries, _answer(folder, i, prompt))
        for q, answer in zip(queries, answers, strict=True):
            n = by_id[q["id"]]
            assessment = locate._assess(answer, q["eligible"], eligible[n], english[n], source_rows)
            checks[n].append(dict(job=i, assessment=assessment, answer=answer))

    path = folder / "evidence.jsonl"
    evidence._secure(path)
    logs = _rows(path)
    for row, log in zip(rows, logs, strict=True):
        n = row["chapter"]
        require(compact(log) == compact(dict(chapter=n, checks=checks[n])))
        # The registered radius gives at most 37 candidates, below the single-query limit.
        require(len(checks[n]) == int(bool(eligible.get(n))))
        status = "absent" if n in targets else "missing"
        if checks[n]:
            check, = checks[n]
            status = check["assessment"]
            if status == "exact":
                answer = check["answer"]
                require(row["source"] == candidates[answer["source"]])
                require(all(row[key] == answer[key] for key in locate.CUES))
            elif status not in ("absent", "partial"):
                status = "unsupported"
        require(row["status"] == status)
    return config


def select(english, chinese, rows):
    """Keep overlapping verified triples, leaving an English gap at a change of shift."""
    bounds = min(english), max(english)
    require(bounds in RANGES and list(english) == list(chinese) == [r["chapter"] for r in rows])
    require(all(r["radius"] == RADIUS for r in rows))
    starts = correspondence.validate(english, chinese, rows)
    sources = {r["chapter"]: r["source"] for r in rows if r["status"] == "exact"}
    rejected = {n for n, m in sources.items() if bounds == RANGES[0] and n == m}
    selected, gaps = set(), set()
    for n in starts:
        # Consecutive triples have a constant displacement, so all three share this test.
        if n in rejected:
            continue
        if n - 1 in selected and sources[n - 1] + 1 != sources[n]:
            gaps.add(n)
            continue
        selected.update(range(n, n + 3))

    mapping, chapters = [], []
    for row in rows:
        n, m = row["chapter"], row["source"]
        if n in selected:
            if n - 1 in selected:
                require(sources[n - 1] == m - 1)
                reason = "candidate"
            else:
                reason = "context"
            chapters.append(dict(chapter=n, english=english[n]["paragraphs"], chinese=chinese[m]["paragraphs"]))
        elif n in rejected:
            reason = "same_number"
        elif n in gaps:
            reason = "shift_gap"
        elif n in sources:
            reason = "short_run"
        else:
            reason = row["status"]
        mapping.append(dict(chapter=n, source=m, status="selected" if n in selected else "excluded", reason=reason))
    return mapping, chapters


def _publish(root, files, offline):
    require(not root.is_symlink())
    if not offline:
        private_dir(root)
    evidence._outside(root)
    evidence._secure(root, directory=True)
    # A publication can stop between files. Only its trailing files may be absent.
    pending = []
    for name, records in files.items():
        path = root / name
        if offline or path.exists() or path.is_symlink():
            require(not pending)
            evidence._secure(path)
            require(path.read_bytes() == b"".join((compact(row) + "\n").encode() for row in records))
        else:
            pending.append((path, records))
    for path, records in pending:
        save(path, records)


def run(args):
    try:
        for path in (args.english, args.chinese, args.matches):
            evidence._outside(path)
            evidence._secure(path)
        require(args.matches.name == "matches.jsonl" and args.english.resolve() != args.chinese.resolve())
        folder = args.matches.parent
        evidence._secure(folder, directory=True)
        english, chinese = locate.edition(args.english), locate.edition(args.chinese)
        rows = _rows(args.matches)
        mapping, chapters = select(english, chinese, rows)
        config = _verify_search(folder.resolve(), english, chinese, rows)
        bindings = dict(english=digest(english), chinese=digest(chinese), search=digest(config),
                        matches=digest(rows), mapping=digest(mapping), chapters=digest(chapters))
        _publish(args.out, {"bindings.json": [bindings], "mapping.jsonl": mapping,
                            "chapters.jsonl": chapters}, args.offline)
        excluded = Counter(r["reason"] for r in mapping if r["status"] == "excluded")
        runs = sum(r["reason"] == "context" for r in mapping)
        return dict(examined=len(rows), exact=sum(r["status"] == "exact" for r in rows), runs=runs,
                    selected=len(chapters), candidates=len(chapters) - runs, exclusions=dict(excluded))
    except evidence.UNSAFE:
        raise ValueError("Invalid or incomplete private correspondence records") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check the registered editions, completed locator search and private output")


def parser():
    cli = Parser(prog="pair_runs.py", description=__doc__)
    for name in ("english", "chinese", "matches", "out"):
        cli.add_argument("--" + name, required=True, type=Path)
    cli.add_argument("--offline", action="store_true")
    return cli


if __name__ == "__main__":
    cli = parser()
    try:
        print(compact(run(cli.parse_args())))
    except ValueError:
        cli.error("")
