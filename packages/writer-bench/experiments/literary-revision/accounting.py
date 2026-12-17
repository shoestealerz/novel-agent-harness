"""Reconcile local split costs and outcomes without publishing private run data."""
import argparse
from collections import Counter
import math
from pathlib import Path
import re

from inference import COUNTS, InferenceError, _decode, _usage
from protocol import compact, digest, keyed, load
from reader import versions

CONTROLS = ("original", "standard", "contrast", "reference")
METHODS = (*CONTROLS, "direct", "voice", "source", "economy", "synthesis", "restore", "scene", "anchored", "finish", "proof",
           "texture", "reconcile", "detail", "refinish", "line", "splice", "selective", "refine", "repeat",
           "third", "fourth", "precision", "fifth", "sixth")
FLAGS = ("layout", "unavailable", "proposal_status", "term_count", "quote_balance",
         "number_change", "duplicate_boundary")
VERDICTS = ("screen_only", "unsupported", "inconsistent", "uncertain", "dismissed", "disputed",
            "downgraded", "confirmed")
INVALID = (ValueError, TypeError, KeyError, OSError, InferenceError, OverflowError, RecursionError, AttributeError)
COST = (*COUNTS, "seconds", "calls", "receipts", "retries", "failed_attempts", "unknown_usage", "unknown_seconds")


def require(condition):
    if not condition:
        raise ValueError("Invalid aggregate")


def read(path):
    require(not path.is_symlink() and path.is_file())
    data = _decode(path.read_bytes())
    require(isinstance(data, dict))
    return data


def counts(data, fields):
    result = {name: data[name] for name in fields}
    require(all(type(n) is int and n >= 0 for n in result.values()))
    return result


def sparse(data, fields):
    require(isinstance(data, dict))
    return counts(data, (key for key in fields if key in data))


def number(value, low, high=math.inf):
    require(type(value) in (int, float) and math.isfinite(value) and low <= value <= high)
    return value


def outcome(data, label, kind):
    if kind in ("prose", "fidelity"):
        require(data["rubric"] == kind and data["left"] in METHODS and data["right"] in METHODS)
        require(label == "-".join([kind, data["left"], data["right"]]))
        result = counts(data, ("n", "chapters"))
        votes = counts(data["counts"], ("left", "right", "tie", "identical", "disagreement", "abstain"))
        require(sum(votes.values()) == data["n"] and 0 < data["chapters"] <= data["n"])
        net = (votes["right"] - votes["left"]) / data["n"]
        require(net == number(data["net"], -1, 1))
        ci = data["ci95"]
        if ci is not None:
            require(isinstance(ci, list) and len(ci) == 2 and number(ci[0], -1, 1) <= number(ci[1], -1, 1))
        failures = counts(data["failures"], ("opposed", "split_tie", "one_abstain", "both_abstain"))
        require(failures["opposed"] + failures["split_tie"] == votes["disagreement"])
        require(failures["one_abstain"] + failures["both_abstain"] == votes["abstain"])
        agree = votes["left"] + votes["right"] + votes["tie"]
        eligible = agree + votes["disagreement"]
        return dict(result, counts=votes, failures=failures, net=net, ci95=ci, agreements=agree,
                    agreement_n=eligible, agreement_rate=agree / eligible if eligible else None)

    if kind == "terminology":
        categories = ("clear", "review", "unavailable")
        cautions = ("recurrent", "possible_substitutions", "speech", "pronoun")
        result = counts(data, ("passages", *categories, "flags", *cautions))
        require(sum(result[k] for k in categories) == result["passages"])
        require(result["review"] <= result["flags"] and all(result[k] <= result["flags"] for k in cautions))
        return result

    statuses = ("clear", "review", "invalid") if kind == "continuity" else (
        "complete", "unresolved", "invalid", "withheld")
    result = counts(data, ("passages", *statuses))
    require(result["passages"] == sum(result[k] for k in statuses))
    if kind == "continuity":
        return dict(result, flags=sparse(data["flags"], FLAGS))

    result.update(counts(data, ("screened_issues", "checks")))
    result["verdicts"] = sparse(data["verdicts"], VERDICTS)
    require(result["checks"] <= result["screened_issues"] == sum(result["verdicts"].values()))
    for group in ("introduced", "repaired", "pre_existing"):
        result[group] = counts(data[group], ("minor", "material", "critical"))
    require(sum(sum(result[k].values()) for k in ("introduced", "repaired", "pre_existing")) == result["screened_issues"])
    for group in ("introduced", "repaired"):
        total, affected = "confirmed_material_" + group, "passages_material_" + group
        result.update(counts(data, (total, affected)))
        require(result[affected] <= min(result["passages"], result[total]) and result[total] <= sum(result[group].values()))
    return result


def usage(data):
    totals = _usage(data)
    totals["seconds"] = number(data["seconds"], 0)
    totals.update(counts({"failed_attempts": 0, "unknown_usage": 0, **data},
                         ("calls", "failed_attempts", "unknown_usage")))
    require(totals["unknown_usage"] <= totals["failed_attempts"] <= totals["calls"])
    return totals


def attempts(path, aggregates_only):
    """Count each numbered attempt once, including failed retries and partial runs."""
    total = Counter(dict.fromkeys(COST, 0))
    issues = set()
    calls = path / "calls"
    if calls.is_symlink():
        issues.add("invalid_inventory")
    elif calls.is_dir():
        for entry in calls.iterdir():
            match = re.fullmatch(r"[0-9]{4,}(-retry-[1-9][0-9]*)?", entry.name)
            if not match or entry.is_symlink() or not entry.is_dir():
                issues.add("invalid_inventory")
                continue
            receipt = entry / "receipt.json"
            if receipt.is_symlink() or not receipt.is_file():
                issues.add("missing_receipt")
                continue
            total["receipts"] += 1
            total["retries"] += int(bool(match[1]))
            if aggregates_only:
                continue
            try:
                record = read(receipt)
                require(record.pop("sha256") == digest(record))
                require(record["status"] in ("complete", "failed", "running"))
                if record["status"] == "running":
                    issues.add("unfinished_attempt")
                    total["unknown_usage"] += 1
                    total["unknown_seconds"] += 1
                    continue
                failed = record["status"] == "failed"
                seconds = number(record["seconds"], 0)
                tokens = None if failed and record["usage"] is None else _usage(record["usage"])
                total["failed_attempts"] += int(failed)
                total["seconds"] += seconds
                if tokens is None:
                    total["unknown_usage"] += 1
                else:
                    total.update(tokens)
            except INVALID:
                issues.add("invalid_receipt")
                total["unknown_usage"] += 1
                total["unknown_seconds"] += 1

    total["calls"] = total["receipts"]
    try:
        stored = usage(read(path / "usage.json"))
    except INVALID:
        issues.add("missing_or_invalid_usage")
        if aggregates_only:
            total["unknown_usage"] = total["unknown_seconds"] = total["calls"]
    else:
        if stored["calls"] != total["receipts"] or stored["failed_attempts"] != total["retries"]:
            issues.add("inventory_mismatch")
        if aggregates_only or not total["receipts"]:
            total = {**total, **stored}
        elif any(abs(total[k] - value) > (0.0011 if k == "seconds" else 0) for k, value in stored.items()):
            issues.add("usage_mismatch")
    total["seconds"] = round(total["seconds"], 3)
    return dict(total), issues


def volume(rows):
    require(all(isinstance(r["english"], list) and r["english"] for r in rows))
    lines = [line for row in rows for line in row["english"]]
    require(rows and lines and all(isinstance(line, str) and line.strip() for line in lines))
    return {"passages": len(rows), "paragraphs": len(lines), "words": sum(len(line.split()) for line in lines)}


def labels():
    for method in METHODS:
        yield method, "edit"
        for prefix in ("audit", "continuity", "terminology"):
            yield f"{prefix}-{method}", prefix
        for right in METHODS:
            if method != right:
                for prefix in ("prose", "fidelity"):
                    yield f"{prefix}-{method}-{right}", prefix


def report(root, *, aggregates_only=False):
    root = Path(root)
    require(not root.is_symlink() and root.is_dir())
    known = dict(labels())
    totals = Counter(dict.fromkeys(COST, 0))
    runs = {}
    skipped = 0
    cases = []

    # The split root carries alignment. Only known study labels can enter the result.
    folders = [("alignment", "alignment", root)]
    for path in sorted(root.iterdir()):
        if path.name == "calls" or not (path.is_dir() or path.is_symlink()):
            continue
        if path.name not in known or path.is_symlink():
            skipped += 1
            continue
        folders.append((path.name, known[path.name], path))

    for label, kind, path in folders:
        issues = set()
        run = {"stages": {}}
        runs[label] = run
        try:
            if kind in ("alignment", "edit"):
                file = path / ("cases.jsonl" if kind == "alignment" else "proposals.jsonl")
                require(file.is_file() and not file.is_symlink())
                if not aggregates_only:
                    rows = load(file)
                    if kind == "alignment":
                        keyed(rows)
                        run["counts"] = volume(rows)
                        cases = rows
                    else:
                        require(list(versions(cases, [rows])) == [label])
                        run["counts"] = volume(rows)
                        run["counts"]["changed"] = sum(row["changed"] for row in rows)
                        require(all(isinstance(r.get("withheld", []), list) for r in rows))
                        run["counts"]["withheld_suggestions"] = sum(len(r.get("withheld", [])) for r in rows)
                        run["counts"]["statuses"] = sparse(Counter(row["status"] for row in rows),
                            ("edited", "unchanged", "invalid", "partial", "review", "withheld"))
            else:
                result = outcome(read(path / "summary.json"), label, kind)
                if cases:
                    require(result.get("passages", result.get("n")) == len(cases))
                rejected = path / "invalid-batches.json"
                if kind in ("prose", "fidelity") and rejected.exists():
                    excluded = counts(read(rejected), ("batches", "ballots"))
                    require(0 <= excluded["batches"] <= excluded["ballots"] <= 2 * result["counts"]["abstain"])
                    require(bool(excluded["ballots"]) == bool(excluded["batches"]))
                    result["discarded"] = excluded
                run["summary"] = result
        except INVALID:
            issues.add("missing_or_invalid_output")

        summary = run.get("summary", {})
        if kind == "audit":
            # Verification can legitimately be absent when screening finds no checkable issues.
            stages = [(name, path / name) for name, required in (
                ("screen", summary.get("complete", 0) + summary.get("unresolved", 0)),
                ("verify", summary.get("checks", 0)),
            ) if required or (path / name).exists()]
        elif label == "scene":
            stages = [(name, path / name) for name in ("interpret", "edit")]
        elif kind == "alignment" and not any((path / name).exists() for name in ("plan.json", "calls", "usage.json")):
            # Independently supplied cases (e.g. transfer) have no alignment invocation.
            stages = []
        elif kind in ("continuity", "terminology") or (label in CONTROLS and not (path / "calls").exists()):
            stages = []
        elif (kind in ("prose", "fidelity") and summary and summary["counts"]["identical"] == summary["n"]
              and not (path / "calls").exists()):
            stages = []
        else:
            stages = [(kind, path)]

        for name, stage in stages:
            if stage.is_symlink():
                issues.add("invalid_inventory")
                continue
            cost, problems = attempts(stage, aggregates_only)
            totals.update(cost)
            run["stages"][name] = cost
            issues.update(problems)
        run["issues"] = sorted(issues)

    totals["seconds"] = round(totals["seconds"], 3)
    return {
        "totals": dict(totals), "aggregates_only": aggregates_only, "local_replays": None,
        "incomplete_runs": sum(bool(run["issues"]) for run in runs.values()),
        "unrecognized_directories": skipped, "runs": runs,
    }


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse includes raw arguments in some error messages.
        super().error("Expected --root followed by a readable local study split")


def main():
    parser = Parser(prog="accounting.py", description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--aggregates-only", action="store_true")
    args = parser.parse_args()
    try:
        print(compact(report(args.root, aggregates_only=args.aggregates_only)))
    except INVALID:
        parser.error("")


if __name__ == "__main__":
    main()
