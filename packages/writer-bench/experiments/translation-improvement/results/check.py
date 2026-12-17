"""Reconcile public aggregates without loading any book or private record."""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def check(condition, key):
    if not condition:
        raise ValueError(f"Failed check for {key}")


def compare(key, pair, expected):
    base, candidate = pair["baseline"], pair["candidate"]
    check((base["target"], candidate["target"]) == ("direct", "proofread"), key)
    for row in (base, candidate):
        check(row["n"] == sum(row["statuses"].values()) == expected, key)
        check(row["probes"] == (expected if key.endswith("-probe") else 0), key)
        check(sum(row["local"].values()) == row["probes"], key)
        check(sum(c["n"] for c in row["categories"]) == row["probes"], key)
        check(row["exact"] <= row["restored"] <= row["local"]["recovered"], key)
        for field in ("exact", "restored", "recovered"):
            count = row["local"]["recovered"] if field == "recovered" else row[field]
            check(sum(c[field] for c in row["categories"]) == count, key)
    for field, delta in pair["candidateMinusBaseline"].items():
        if delta is None:
            check(key.endswith("-natural") and field in ("recovered", "exact", "restored", "collateral"), key)
            continue
        left, right = (base["local"], candidate["local"]) if field == "recovered" else (base, candidate)
        diff = right[field] - left[field]
        check(delta["chapters"] == delta["n"] == expected, key)
        check(delta["plus"] - delta["minus"] == diff, key)
        check(math.isclose(delta["mean"], diff / expected, abs_tol=1e-10), key)
        check(-1 <= delta["low"] <= delta["high"] <= 1, key)
    extra = pair["proofreading"]
    check(extra["firstInvalid"] == extra["retries"], key)
    check(extra["invalid"] == candidate["statuses"].get("invalid", 0), key)


def tokens(pair, target):
    counts = pair[target]["usage"]
    return counts["input"] + counts["output"]


def gates(split, natural, probe, limits):
    delta = probe["candidateMinusBaseline"]
    checks = {
        "exact": delta["exact"]["mean"] >= limits["minExactDelta"],
        "lowerBound": delta["exact"]["low"] > limits["minLowerBoundExclusive"],
        "local": delta["recovered"]["mean"] >= limits["minLocalDelta"],
        "collateral": delta["collateral"]["mean"] <= limits["maxCollateralIncrease"],
        "flags": natural["candidateMinusBaseline"]["flagged"]["mean"] <= limits["maxFlagIncrease"],
    }
    for arm, pair in (("natural", natural), ("probe", probe)):
        checks[arm + "Alignment"] = pair["candidate"]["unaligned"] <= limits["unaligned"]
        checks[arm + "Invalid"] = pair["proofreading"]["invalid"] / pair["candidate"]["n"] <= limits["maxInvalidRate"]
    total = [tokens(natural, name) + tokens(probe, name) for name in ("baseline", "candidate")]
    ratio = total[1] / total[0]
    checks["cost"] = ratio <= limits["maxTokenRatio"]
    for name, passed in checks.items():
        check(passed, split + " " + name)
    print(f"{split} English numeric gates passed with {total[1]:,} vs {total[0]:,} tokens ({ratio:.3f}x)")


def main():
    plan = read("../freeze.json")
    samples = read("paired.json")
    for split in ("validation", "sealed"):
        for corpus, size in (("ri", 70), ("ml", 12)):
            if split == "sealed":
                start, end = plan["split"]["ranges"][corpus]
                size = end - start + 1
            for arm in ("natural", "probe"):
                key = f"{split}-{corpus}-{arm}"
                compare(key, samples[key], size)
        gates(split, samples[split + "-ri-natural"], samples[split + "-ri-probe"], plan["gates"])
    totals = read("chapters.json")
    for c, chapters in plan["wholeChapters"].items():
        for part in ("whole", "full", "style"):
            key = part + "-" + c
            rows = totals[key]
            candidate = rows["sparse-guarded" if part == "style" else "proofread"]
            check(rows["direct"]["paragraphs"] == candidate["paragraphs"], key)
            check(rows["direct"]["windows"] == candidate["windows"], key)
            if part == "whole":
                check(candidate["chapters"] == len(chapters), key)
            if part == "style":
                check(rows["direct"] == totals["full-" + c]["direct"], key)
            for row in rows.values():
                check(row["returned"] == row["paragraphs"] + row["surplus"] - row["deficit"], key)
                check(row["seams"] == row["windows"] - row["chapters"], key)
                check(row["seamsTouched"] + row["seamsUnaligned"] <= row["seams"], key)
                check(sum(row["statuses"].values()) == row["windows"], key)
    print("Paired and whole-chapter counts reconciled.")


if __name__ == "__main__":
    main()
