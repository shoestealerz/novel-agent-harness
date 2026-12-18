"""Reconcile private model receipts and reconstruct blinded comparisons offline."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import stat

import bootstrap
import blind
import evaluate
import joint
import verify
from accounting import INVALID, number, read, require, usage
from baseline import validated
from inference import COUNTS, DISABLED, INSTRUCTIONS, _check, _private, _usage
from protocol import DATA_RULE, compact, digest, groups, keyed, match


COST = (*COUNTS, "seconds", "stages", "incomplete_stages", "requests", "pending", "calls",
        "receipts", "retries", "complete", "failed_attempts", "running", "unknown_seconds",
        "unknown_usage", "proposal_only", "proposal_only_rows", "automatic_reviews")
HASH = re.compile("[0-9a-f]{64}")
STAGE = {"plan.json", "calls", "usage.json"}
UNSAFE = (*INVALID, IndexError, RuntimeError)


def inventory(root):
    """Count physical attempts across phase directories, independent of method names."""
    try:
        root = Path(root)
        _outside(root)
        _secure(root, directory=True)
        counts = Counter(dict.fromkeys(COST, 0))
        _visit(root, counts, {})
        require(counts["stages"] or counts["proposal_only"] or counts["automatic_reviews"])
        counts["seconds"] = round(number(counts["seconds"], 0), 3)
        return dict(counts)
    except UNSAFE:
        raise ValueError("Invalid private study inventory") from None


def _outside(path):
    resolved = path.resolve(strict=True)
    require(not any((folder / ".git").exists() for folder in (resolved, *resolved.parents)))


def _secure(path, directory=False):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    _private(info)


def _record(path):
    _secure(path)
    return read(path)


def _visit(folder, counts, bindings):
    entries = {path.name: path for path in folder.iterdir()}
    require(".git" not in entries and "receipt.json" not in entries)
    initial = counts["stages"]
    if STAGE.intersection(entries):
        cost, _, _ = _stage(folder, bindings)
        counts.update(cost)
    for name, path in sorted(entries.items()):
        if name in STAGE:
            continue
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            _visit(path, counts, bindings)
        else:
            require(stat.S_ISREG(mode))
    if "ballots.jsonl" in entries and initial == counts["stages"]:
        _secure(entries["ballots.jsonl"])
        require(joint.presentations(entries["ballots.jsonl"]) == [[], []])
        summary = _record(entries["summary.json"])
        require(type(summary["n"]) is int and summary["n"] > 0)
        require(type(summary["counts"]["identical"]) is int and summary["counts"]["identical"] == summary["n"])
        counts["automatic_reviews"] += 1
    if "proposals.jsonl" in entries:
        path = entries["proposals.jsonl"]
        _secure(path)
        rows = verify._rows(path)
        keyed(rows)
        for row in rows:
            require(isinstance(row["method"], str) and row["method"].strip() and row["method"] == rows[0]["method"])
            require(HASH.fullmatch(row["input"]))
            lines = row["english"]
            require(isinstance(lines, list) and lines and all(isinstance(s, str) and s.strip() for s in lines))
            require(type(row["changed"]) is int and 0 <= row["changed"] <= len(lines))
            require(row["status"] == ("edited" if row["changed"] else "unchanged"))
        if initial == counts["stages"]:
            counts["proposal_only"] += 1
            counts["proposal_only_rows"] += len(rows)


def _stage(folder, bindings):
    _secure(folder, directory=True)
    plan = _record(folder / "plan.json")
    require(set(plan) == {"model", "effort", "requests"})
    for key in ("model", "effort"):
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", plan[key]))
    jobs = plan["requests"]
    require(isinstance(jobs, list) and jobs and all(HASH.fullmatch(job) for job in jobs))
    calls = folder / "calls"
    _secure(calls, directory=True)
    paths = defaultdict(dict)
    for path in calls.iterdir():
        _secure(path, directory=True)
        require({p.name for p in path.iterdir()} == {"receipt.json"})
        name = re.fullmatch(r"([0-9]{4,})(?:-retry-([1-9][0-9]*))?", path.name)
        require(name)
        index, attempt = int(name[1]), int(name[2] or 0)
        require(name[1] == f"{index:04d}" and index < len(jobs))
        paths[index][attempt] = path / "receipt.json"

    totals = Counter(stages=1, requests=len(jobs), pending=len(jobs) - len(paths))
    failures = []
    complete = {}
    for index, sequence in sorted(paths.items()):
        for attempt in range(len(sequence)):
            record = _record(sequence[attempt])
            require(record.pop("sha256") == digest(record))
            require(type(record["version"]) is int and record["version"] == 1)
            require(record["model"] == plan["model"] and record["effort"] == plan["effort"])
            request = record["request_sha256"]
            require(HASH.fullmatch(request))
            # The plan hashes prompt and schema. The receipt also hashes CLI flags.
            job = (plan["model"], plan["effort"], jobs[index])
            require(bindings.setdefault(job, request) == request and bindings.setdefault(request, job) == job)
            state = record["status"]
            require(state == "failed" or attempt == len(sequence) - 1)
            totals["calls"] += 1
            totals["receipts"] += 1
            totals["retries"] += int(attempt > 0)
            fields = {"model", "effort", "request_sha256", "status", "version"}
            if state == "running":
                require(set(record) == fields)
                totals["running"] += 1
                totals["unknown_usage"] += 1
                totals["unknown_seconds"] += 1
                continue
            elapsed = number(record["seconds"], 0)
            totals["seconds"] += elapsed
            fields.update(("seconds", "usage"))
            if state == "failed":
                require(set(record) == fields | {"reason"} and isinstance(record["reason"], str) and record["reason"])
                totals["failed_attempts"] += 1
                failures.append(elapsed)
                if record["usage"] is None:
                    totals["unknown_usage"] += 1
                    continue
            else:
                require(state == "complete" and set(record) == fields | {"answer"} and isinstance(record["answer"], dict))
                totals["complete"] += 1
                complete[index] = record
            require(set(record["usage"]) == set(COUNTS))
            totals.update(_usage(record["usage"]))

    if len(complete) < len(jobs):
        totals["incomplete_stages"] += 1
        for name in ("usage.json", "summary.json", "proposals.jsonl", "ballots.jsonl", "decisions.json"):
            require(not (folder / name).exists() and not (folder / name).is_symlink())
    else:
        # protocol.trials rounds successful elapsed time before adding failed attempts.
        seconds = round(sum(record["seconds"] for record in complete.values()), 3)
        expected = {key: totals[key] for key in (*COUNTS, "calls")}
        expected["seconds"] = seconds
        if failures:
            expected.update(failed_attempts=len(failures), unknown_usage=totals["unknown_usage"],
                            seconds=round(seconds + sum(failures), 3))
        saved = _record(folder / "usage.json")
        usage(saved)
        require(saved == expected)
    return totals, plan, complete


def pair(cases, left, right, prose, fidelity):
    """Bind both anonymous reviews to the supplied editions and replay their raw votes."""
    try:
        paths = [Path(path) for path in (cases, left, right)]
        folders = {"prose": Path(prose), "fidelity": Path(fidelity)}
        for path in paths:
            _outside(path)
            _secure(path)
        for folder in folders.values():
            _outside(folder)
            _secure(folder, directory=True)
            for name in ("summary.json", "seed.json", "private-keys.jsonl", "ballots.jsonl", "decisions.json"):
                _secure(folder / name)
        result = verify.verify(*paths, **folders)
        inputs, first, second = map(verify._rows, paths)
        for rows in (first, second):
            validated(inputs, rows, rows[0]["method"])
        for rubric, folder in folders.items():
            pairs = evaluate.compare(inputs, first, second, rubric)
            seed = read(folder / "seed.json")["seed"]
            sessions = [blind.packet(pairs, seed, reverse) for reverse in (False, True)]
            discarded = _ballots(folder, rubric, sessions)
            scores = joint.assessment(folder, rubric)[3]
            summary = read(folder / "summary.json")
            require(set(summary) == set(scores) - {"outcomes"} | {
                "left", "right", "rubric", "positions", "left_status", "right_status"})
            fields = ("net", "ci95", "agreements", "agreement_n", "agreement_rate")
            for key in fields:
                require(compact(summary[key]) == compact(scores[key]))
                result[rubric][key] = scores[key]
            result[rubric]["discarded"] = discarded
        return result
    except UNSAFE:
        raise ValueError("Invalid private paired reviews") from None


def _ballots(folder, rubric, sessions):
    ballots = [[], []]
    discarded = []
    cards = sessions[0][0]
    if cards:
        totals, plan, complete = _stage(folder, {})
        require(not totals["incomplete_stages"])
        prefix = DATA_RULE + evaluate.RUBRICS[rubric] + evaluate.QUESTION
        # Infer the batch size from the frozen first job, then verify every batch.
        batches, remainder = divmod(len(plan["requests"]), 2)
        require(not remainder and 1 <= batches <= len(cards))
        minimum = (len(cards) + batches - 1) // batches
        maximum = (len(cards) - 1) // (batches - 1) if batches > 1 else len(cards)
        size = next((n for n in range(minimum, maximum + 1)
                     if digest([prefix + compact(cards[:n]), evaluate.SCHEMA]) == plan["requests"][0]), 0)
        require(size)
        jobs = [(i, batch) for i, (group, _) in enumerate(sessions) for batch in groups(group, size)]
        require(len(jobs) == len(complete))
        for job, (i, batch) in enumerate(jobs):
            prompt = prefix + compact(batch)
            record = complete[job]
            require(digest([prompt, evaluate.SCHEMA]) == plan["requests"][job])
            require(record["request_sha256"] == _request_hash(plan, prompt))
            answer = record["answer"]
            _check(evaluate.SCHEMA, answer)
            try:
                ordered = match(batch, answer["votes"])
                flag = "blank_rationale" if any(not vote["reason"].strip() for vote in ordered) else None
            except ValueError:
                flag = "card_coverage"
            if flag:
                discarded.append({"job": job, "reverse": bool(i), "flag": flag, "ballots": len(batch)})
                ordered = [{"id": card["id"], "choice": "abstain", "invalid_batch": flag,
                            "reason": "Entire review batch discarded by the evaluator."} for card in batch]
            ballots[i].extend(ordered)
    else:
        require(not STAGE.intersection(p.name for p in folder.iterdir()))
    require(joint.presentations(folder / "ballots.jsonl") == ballots)
    counts = {"batches": len(discarded), "ballots": sum(item["ballots"] for item in discarded)}
    path = folder / "invalid-batches.json"
    if discarded or path.exists() or path.is_symlink():
        saved = json.dumps(_record(path), sort_keys=True)
        require(saved == json.dumps({**counts, "details": discarded}, sort_keys=True))
    return counts


def _request_hash(plan, prompt):
    # Rebuild the frozen inference.run_model v1 invocation without executing it.
    args = [
        "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
        "-s", "read-only", "--json", "--output-schema", "schema.json", "-m", plan["model"],
        "-c", f'model_reasoning_effort="{plan["effort"]}"', "-c", 'web_search="disabled"',
        "-c", 'approval_policy="never"', "-c", "project_doc_max_bytes=0",
        "-c", "developer_instructions=" + json.dumps(INSTRUCTIONS),
        *(flag for feature in DISABLED for flag in ("--disable", feature)), "-",
    ]
    return digest([args, prompt, evaluate.SCHEMA])


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Expected a private, consistent study directory with --root")


def main():
    parser = Parser(prog="evidence.py", description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(compact(inventory(args.root)))
    except ValueError:
        parser.error("")


if __name__ == "__main__":
    main()
