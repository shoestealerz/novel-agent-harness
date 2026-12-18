"""Recompute the registered selection and release decision from public aggregates."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
QUALIFICATION = "results/qualification.json"
CANDIDATES = ("reprise", "proofread", "council")
OUTCOMES = ("left", "right", "tie", "identical", "disagreement", "abstain")
VERDICTS = {"confirmed", "screen_only", "unsupported", "inconsistent", "uncertain",
            "dismissed", "disputed", "downgraded"}


def _require(condition):
    if not condition:
        raise ValueError("Inconsistent public counts or commitments")


def _count(number):
    _require(type(number) is int and number >= 0)
    return number


def _counts(record, *fields):
    return tuple(_count(record[key]) for key in fields)


def _total(counts, fields):
    _require(isinstance(counts, dict) and set(counts) == set(fields))
    return sum(_counts(counts, *fields))


def _matrix(table, rows, columns):
    """Verify each margin, including the direction of the comparison."""
    _require(set(table) == set(rows))
    for key, n in rows.items():
        _require(_total(table[key], columns) == n)
    for key, n in columns.items():
        _require(sum(row[key] for row in table.values()) == n)
    if "identical" in rows:
        _require(table["identical"]["identical"] == rows["identical"] == columns["identical"])


def _axis(data, n, identical):
    votes = data["counts"]
    _require(_total(votes, OUTCOMES) == n and votes["identical"] == identical)
    margin = votes["right"] - votes["left"]
    _require(type(data["net"]) in (float, int) and data["net"] == margin / n)
    return votes, margin


def _strata(axis, votes, partial):
    # Every chapter supplies two passages. Opposed wins can cancel only in
    # zero-net chapters. Check that at least one such allocation exists.
    signs = axis["chapter_net_sign"]
    _require(_total(signs, ("positive", "negative", "zero")) == sum(votes.values()) // 2)
    pos, neg = signs["positive"], signs["negative"]
    wins, losses = votes["right"], votes["left"]
    least = max(0, wins - 2 * pos, losses - 2 * neg)
    most = min(signs["zero"], wins - pos, losses - neg)
    _require(least <= most)
    lengths = axis["length"]
    totals = {k: _total(lengths[k], OUTCOMES) for k in ("longer", "shorter", "equal")}
    _matrix(lengths, totals, votes)
    _require(lengths["equal"]["identical"] == votes["identical"])
    _matrix(axis["alignment"], dict(clear=sum(votes.values()) - partial, partial=partial), votes)
    # One abstaining pair can contain a discarded ballot in either or both orders.
    batches, ballots = _counts(axis["discarded"], "batches", "ballots")
    _require(batches <= ballots <= min(5 * batches, 2 * votes["abstain"]))


def _reader(data, n, identical, partial):
    _require(_counts(data, "n", "chapters") == (n, n // 2))
    margins = {}
    joint = []
    for name in ("prose", "fidelity"):
        axis = data[name]
        counts, margin = _axis(axis, n, identical)
        _strata(axis, counts, partial)
        margins[name] = margin
        wins, losses = counts["right"], counts["left"]
        joint.append(dict(win=wins, loss=losses, other=n - wins - losses))

    table = data["table"]
    _matrix(table, *joint)
    _require(table["other"]["other"] >= identical)
    _require(_counts(data, "both_wins", "prose_wins_fidelity_losses") ==
             (table["win"]["win"], table["win"]["loss"]))
    return margins


def _agreement(pair, axis):
    data = pair["agreement"][axis]
    table = data["table"]
    _matrix(table, pair["primary"][axis]["counts"], pair["secondary"][axis]["counts"])
    _require(_counts(data, "both_win", "both_lose", "opposed") ==
             (table["right"]["right"], table["left"]["left"], table["right"]["left"] + table["left"]["right"]))


def _chapter(pair, n, identical):
    chapter = pair["chapter"]
    _require(_count(chapter.get("n", n)) == n and _count(chapter.get("chapters", n // 2)) == n // 2)
    counts, margin = _axis(chapter, n, identical)
    transitions = chapter["transitions"]
    table = transitions["matrix"]
    _matrix(table, pair["primary"]["fidelity"]["counts"], counts)
    decisive = ("left", "right")
    other = OUTCOMES[2:]
    _require(_counts(transitions, "n", "flips", "newly_decided", "newly_inconclusive") == (
        n, table["left"]["right"] + table["right"]["left"],
        sum(table[i][j] for i in other for j in decisive),
        sum(table[i][j] for i in decisive for j in other),
    ))
    return margin


def _audit(row, n, changes=None):
    """Status counts are passages. Issue counts can exceed the number of passages."""
    _require(_count(row["passages"]) == n)
    complete, unresolved, invalid, withheld = _counts(row, "complete", "unresolved", "invalid", "withheld")
    total = complete + unresolved + invalid + withheld
    extra = ("identical", "changed", "changed_paragraphs")
    if changes is None:
        _require(not set(extra).intersection(row) and total == n)
    else:
        _require(_counts(row, *extra) == (n - total, changes["changed_passages"], changes["changed_paragraphs"]))
        _require(total == changes["changed_passages"])

    issues, checks = _counts(row, "screened_issues", "checks")
    verdicts = row["verdicts"]
    _require(set(verdicts) <= VERDICTS and _total(verdicts, verdicts) == issues)
    levels = ("minor", "material", "critical")
    _require(sum(_total(row[k], levels) for k in ("introduced", "repaired", "pre_existing")) == issues)
    _require(not issues or complete + unresolved > 0)
    confirmed = verdicts.get("confirmed", 0)
    _require(confirmed <= checks <= issues - verdicts.get("screen_only", 0))
    _require(unresolved or issues == confirmed + verdicts.get("screen_only", 0))
    material = {}
    for kind in ("introduced", "repaired"):
        count, affected = _counts(row, "confirmed_material_" + kind, "passages_material_" + kind)
        _require(count <= row[kind]["material"] + row[kind]["critical"])
        _require(affected <= min(count, complete + unresolved) and bool(affected) == bool(count))
        material[kind] = count
    _require(sum(material.values()) <= confirmed <= sum(material.values()) + row["repaired"]["minor"])
    # The verifier can upgrade a material screen to critical.
    critical = _count(row["confirmed_critical_introduced"])
    _require(critical <= material["introduced"])
    return material["introduced"], critical, invalid + withheld


def _tokens(row):
    inputs, cached, outputs, reasoning = _counts(
        row, "input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")
    _require(cached <= inputs and reasoning <= outputs)
    _require(type(row["seconds"]) in (int, float) and math.isfinite(row["seconds"]) and row["seconds"] >= 0)
    return inputs + outputs


def _usage(row):
    _tokens(row)
    _counts(row, "proposal_only", "proposal_only_rows", "automatic_reviews")
    stages, incomplete, requests, pending = _counts(row, "stages", "incomplete_stages", "requests", "pending")
    calls, receipts, retries = _counts(row, "calls", "receipts", "retries")
    complete, running, failed = _counts(row, "complete", "running", "failed_attempts")
    unknown, untimed = _counts(row, "unknown_usage", "unknown_seconds")
    _require(calls == receipts == complete + running + failed)
    _require(calls + pending == requests + retries and retries <= failed)
    _require(bool(stages) == bool(requests))
    _require(running <= unknown <= failed + running and untimed == running)
    _require(incomplete <= stages <= requests and incomplete <= requests - complete)
    _require(bool(incomplete) == (complete < requests))
    return incomplete > 0


def _costs(editing, candidates, selecting):
    required = {"direct", "fourth", *candidates}
    _require(isinstance(editing, dict) and required <= set(editing))
    costs = {}
    for method in required:
        row = editing[method]
        total = _tokens(row)
        calls, failed, unknown = _counts(row, "calls", "failed_attempts", "unknown_usage")
        _require(unknown <= failed < calls and total == _count(row["total_tokens"]) and total > 0)
        if method in candidates and selecting:
            _require(unknown == 0)
        costs[method] = total
    return costs


def _changes(pair, n):
    changes = pair["changes"]
    paragraphs, changed, passages = _counts(changes, "paragraphs", "changed_paragraphs", "changed_passages")
    _require(paragraphs >= n and passages <= n and passages <= changed <= paragraphs - (n - passages))
    _require(bool(changed) == bool(passages))
    left, right, removed, inserted, absolute = _counts(
        changes, "left_words", "right_words", "removed_words", "inserted_words", "absolute_word_count_difference")
    _require(left - removed == right - inserted >= 0)
    _require(abs(left - right) <= absolute <= inserted + removed)
    return n - passages


def _evaluate(data, selecting):
    n = 24 if selecting else 64
    candidates = CANDIDATES if selecting else ("proofread",)
    _require(_counts(data, "n", "chapters") == (n, n // 2))
    partial = _count(data["partial"])
    _require(partial <= n)
    incomplete = [_usage(data[k]) for k in ("usage", "reviewer_usage")]
    costs = _costs(data["editing"], candidates, selecting)
    comparisons = data["comparisons"]
    _require(set(comparisons) == {"direct-fourth", *("fourth-" + name for name in candidates)})
    scale = comparisons["direct-fourth"]
    _reader(scale["primary"], n, _changes(scale, n), partial)
    audits = data["audits"]
    _require(isinstance(audits, dict) and set(audits) == (set() if selecting else {"fourth", "proofread"}))

    results = {}
    for name in candidates:
        pair = comparisons["fourth-" + name]
        identical = _changes(pair, n)
        _require(pair["changes"]["left_words"] == scale["changes"]["right_words"])
        _require(pair["changes"]["paragraphs"] == scale["changes"]["paragraphs"])
        primary = _reader(pair["primary"], n, identical, partial)
        secondary = _reader(pair["secondary"], n, identical, partial)
        for axis in ("prose", "fidelity"):
            _agreement(pair, axis)
        chapter = _chapter(pair, n, identical)
        material, critical, unavailable = _audit(pair["delta"], n, pair["changes"])

        # Common sample sizes let us compare signed vote counts directly, even
        # for the five-point threshold and the two preference tiebreaks.
        failed = []
        if any(incomplete):
            failed.append("incomplete_work")
        if 100 * primary["prose"] < 5 * n:
            failed.append("primary_prose")
        if primary["fidelity"] < 0:
            failed.append("primary_fidelity")
        if secondary["prose"] <= 0:
            failed.append("secondary_prose")
        if secondary["fidelity"] < 0:
            failed.append("secondary_fidelity")
        if chapter < 0:
            failed.append("chapter_fidelity")
        if material:
            failed.append("change_material")
        if critical:
            failed.append("change_critical")
        if not selecting:
            old, _, missing = _audit(audits["fourth"], n)
            new, severe, omitted = _audit(audits["proofread"], n)
            unavailable += missing + omitted
            if new > old:
                failed.append("material_increase")
            if severe:
                failed.append("critical_introduction")
        if unavailable:
            failed.append("incomplete_proposals")
        results[name] = dict(primary=primary, secondary=secondary, chapter=chapter,
                             tokens=costs[name], failed=failed)
    return results


def qualification(data):
    """Return the eligible ranking, the winner if any and signed margins in votes."""
    try:
        results = _evaluate(data, selecting=True)
    except (AttributeError, KeyError, TypeError, OverflowError):
        raise ValueError("Missing or malformed qualification evidence") from None

    def rank(name):
        row = results[name]
        prose = min(row["primary"]["prose"], row["secondary"]["prose"])
        fidelity = min(row["primary"]["fidelity"], row["secondary"]["fidelity"])
        return -prose, -fidelity, row["tokens"], name

    order = sorted((name for name in results if not results[name]["failed"]), key=rank)
    return dict(n=24, candidates=results, order=order, winner=order[0] if order else None)


def confirmation(data):
    """Check a single frozen comparison. A consistent failure is a valid report."""
    try:
        result = _evaluate(data, selecting=False)["proofread"]
        passed = int(not result["failed"])
        _require(_count(data["passed"]) == passed)
        return dict(n=64, **result, passed=passed, recommendation="proofread" if passed else "fourth")
    except (AttributeError, KeyError, TypeError, OverflowError):
        raise ValueError("Missing or malformed confirmation evidence") from None


def _unique(pairs):
    values = dict(pairs)
    _require(len(values) == len(pairs))
    return values


def _read(path):
    _require(path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    _require(isinstance(value, dict))
    json.dumps(value, allow_nan=False, ensure_ascii=False).encode("utf-8")
    return value, sha256(raw).hexdigest()


def run(args):
    """Verify the qualification commitment and optionally the reported promotion."""
    try:
        data, checksum = _read(args.qualification)
        freeze, _ = _read(args.freeze)
        selection = qualification(data)
        _require(_counts(freeze, "format", "passages", "chapters") == (1, 64, 32))
        _require(freeze["primary"] == selection["winner"] == "proofread")
        _require(freeze["control"] == "fourth" and freeze["context_control"] == "direct")
        _require(freeze["model"] == "gpt-6.3-astra" and freeze["second_reviewer"] == "gpt-6.2-astra")
        _require(freeze["implementation_sha256"][QUALIFICATION] == checksum)
        report = dict(qualification=selection)
        if args.confirmation is not None:
            final, _ = _read(args.confirmation)
            report["confirmation"] = confirmation(final)
        return report
    except (ValueError, TypeError, KeyError, OSError, OverflowError, RecursionError, AttributeError):
        raise ValueError("Missing or inconsistent public evidence, freeze or reported decision") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check the public qualification, freeze and optional confirmation records")


def parser():
    cli = Parser(prog="decision.py", description=__doc__)
    cli.add_argument("--qualification", type=Path, default=ROOT / QUALIFICATION)
    cli.add_argument("--freeze", type=Path, default=ROOT / "freeze.json")
    cli.add_argument("--confirmation", type=Path)
    return cli


if __name__ == "__main__":
    cli = parser()
    try:
        print(json.dumps(run(cli.parse_args()), separators=(",", ":")))
    except ValueError:
        cli.error("")
