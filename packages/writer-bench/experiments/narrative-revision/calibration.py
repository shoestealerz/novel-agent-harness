"""Reconstruct the two WMT fidelity panels and primary source audits offline."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import bootstrap
import blind
import edit
import evaluate
import evidence
import fidelity
import joint
import verify
from accounting import require
from baseline import validated
from calibrate import assemble
from inference import _check
from protocol import compact, digest, groups, match


PRIMARY = "gpt-6.3-astra"
REVIEWER = "gpt-6.2-astra"


def report(root):
    """Return aggregate counts only. Audit flags have no implied human error match."""
    try:
        root = Path(root)
        evidence._outside(root)
        evidence._secure(root, directory=True)
        results = {}
        seen = set()
        for panel in ("positive", "negative"):
            folder = root / panel
            evidence._secure(folder, directory=True)
            cases = _rows(folder / "cases.jsonl")
            require(len(cases) == 29)
            reference = validated(cases, _rows(folder / "reference/proposals.jsonl"), "reference")
            contrast = validated(cases, _rows(folder / "contrast/proposals.jsonl"), "contrast")
            # Recover the original text, side and numbered-panel binding of every opaque ID.
            expected = assemble((i, case["english"], other["english"], case["chinese"])
                                for i, (case, other) in enumerate(zip(cases, contrast, strict=True), 1))
            require(compact(expected) == compact([cases, reference, contrast]))
            labels = match(cases, _rows(folder / "key.jsonl"))
            for case, other, label in zip(cases, contrast, labels, strict=True):
                require(len(case["english"]) == len(case["chinese"]) == 1 and case["id"] not in seen)
                seen.add(case["id"])
                _label(label, other["english"][0], panel == "positive")

            unflagged = [item["id"] for item in labels if not item["fluency_or_style"]]
            require(len(unflagged) == (16 if panel == "positive" else 29))
            first = _review(folder, cases, contrast, reference, PRIMARY)
            second = _review(root / (panel + "-reviewer"), cases, contrast, reference, REVIEWER)
            audit = _audit(folder / "audit-contrast", cases, contrast)
            results[panel] = _counts(list(audit), first, second, audit)
            if panel == "positive":
                results["positive_unflagged"] = _counts(unflagged, first, second, audit)
        return results
    except evidence.UNSAFE:
        raise ValueError("Invalid private calibration records") from None


def _rows(path):
    require(not path.parent.is_symlink())
    evidence._secure(path)
    return verify._rows(path)


def _label(row, text, positive):
    require(set(row) == {"id", "fluency_or_style", "major"} and type(row["fluency_or_style"]) is bool)
    require(isinstance(row["major"], list) and len(row["major"]) == 3)
    for ratings in row["major"]:
        require(isinstance(ratings, list) and bool(ratings) == positive)
        for error in ratings:
            require(set(error) == {"category", "spans"} and error["category"].startswith("Accuracy/"))
            require(isinstance(error["spans"], list) and all(span.strip() in text for span in error["spans"]))


def _review(panel, cases, contrast, reference, model):
    folder = panel / "fidelity-contrast-reference"
    require(not panel.is_symlink())
    evidence._secure(folder, directory=True)
    for name in ("summary.json", "seed.json", "private-keys.jsonl", "ballots.jsonl", "decisions.json"):
        evidence._secure(folder / name)
    plan = evidence._record(folder / "plan.json")
    require(plan["model"] == model and plan["effort"] == "high")
    require(len(plan["requests"]) == 2 * len(groups(cases, 5)))
    verify._verify_rubric(folder, "fidelity", cases, contrast, reference)
    pairs = evaluate.compare(cases, contrast, reference, "fidelity")
    seed = evidence._record(folder / "seed.json")["seed"]
    evidence._ballots(folder, "fidelity", [blind.packet(pairs, seed, reverse) for reverse in (False, True)])
    scores = joint.assessment(folder, "fidelity")[3]
    summary = evidence._record(folder / "summary.json")
    require(set(summary) == set(scores) - {"outcomes"} | {
        "left", "right", "rubric", "positions", "left_status", "right_status"})
    for key in ("net", "ci95", "agreements", "agreement_n", "agreement_rate"):
        require(compact(summary[key]) == compact(scores[key]))
    require(not scores["counts"]["identical"])
    return scores["outcomes"]


def _audit(folder, cases, contrast):
    evidence._secure(folder, directory=True)
    rows = match(cases, _rows(folder / "audit.jsonl"))
    screens = []
    layers = defaultdict(list)
    for case, proposal, row in zip(cases, contrast, rows, strict=True):
        require(set(row) == {"id", "input", "proposal", "status", "issues", "screen"})
        require(set(row["screen"]) == {"id", "status", "note"})
        require(row["input"] == digest(case) and row["proposal"] == digest(proposal))
        card = edit.evidence(case)
        card["id"] = digest(["screen", case["id"], proposal["input"]])[:20]
        card["original"] = card.pop("english")
        card["revision"] = proposal["english"]
        require(row["screen"]["id"] == card["id"] and isinstance(row["issues"], list))
        findings = []
        unresolved = row["screen"]["status"] != "complete"
        layer = 0
        for i, issue in enumerate(row["issues"]):
            finding = {key: issue[key] for key in fidelity.ISSUE["properties"]}
            findings.append(finding)
            verdict = fidelity._check_issue(card, finding)
            expected = finding.copy()
            if verdict == "pending":
                question, side = fidelity._blind(card, finding, i)
                check = issue["verification"]
                layers[layer].append((question, check))
                layer += 1
                verdict = fidelity._verdict(finding, question, side, check)
                expected.update(verification=check, revision_side=side)
            require(issue == dict(expected, verdict=verdict))
            unresolved |= verdict not in ("confirmed", "screen_only")
        require(row["status"] == ("unresolved" if unresolved else "complete"))
        screens.append((card, dict(row["screen"], issues=findings)))

    _phase(folder / "screen", [screens], fidelity.SCREEN, fidelity.SCREEN_SCHEMA)
    _phase(folder / "verify", layers.values(), fidelity.VERIFY, fidelity.VERIFY_SCHEMA)
    summary = evidence._record(folder / "summary.json")
    require(json.dumps(summary, sort_keys=True) == json.dumps(fidelity.summarize(rows), sort_keys=True))
    return {row["id"]: row for row in rows}


def _phase(folder, layers, instruction, schema):
    # The frozen audit places successive checks of a passage in separate layers.
    batches = [batch for layer in layers for batch in groups(layer, 5)]
    if not batches:
        require(not folder.exists() and not folder.is_symlink())
        return
    totals, plan, complete = evidence._stage(folder, {})
    require(plan["model"] == PRIMARY and plan["effort"] == "high")
    require(not totals["incomplete_stages"] and len(complete) == len(batches))
    for i, batch in enumerate(batches):
        cards, reviews = zip(*batch)
        require(plan["requests"][i] == digest([instruction + compact(cards), schema]))
        answer = complete[i]["answer"]
        _check(schema, answer)
        require(match(cards, answer["reviews"]) == list(reviews))


def _counts(ids, first, second, audit):
    result = {"n": len(ids), "both_reference": sum(first[i] == second[i] == "right" for i in ids)}
    for name, scores in (("primary", first), ("reviewer", second)):
        result[name] = {key: sum(scores[i] == side for i in ids) for key, side in (
            ("reference", "right"), ("contrast", "left"), ("tie", "tie"),
            ("disagreement", "disagreement"), ("abstain", "abstain"))}
    summary = fidelity.summarize([audit[i] for i in ids])
    result["audit"] = {key: summary[key] for key in (
        "confirmed_material_introduced", "passages_material_introduced", "unresolved")}
    return result


if __name__ == "__main__":
    parser = evidence.Parser(prog="calibration.py", description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(compact(report(args.root)))
    except ValueError:
        parser.error("")
