"""Check which confirmed audit findings identify an independently marked accuracy error."""
import argparse
from collections import Counter
from pathlib import Path

import bootstrap
import edit
import evidence
import fidelity
from accounting import require
from baseline import resume
from calibrate import assemble
from inference import _check
from protocol import DATA_RULE, INTEGER, STRING, array_schema, compact, digest, keyed, object_schema
from protocol import options, private_dir, save, trials
from verify import _rows

PROMPT = (
    "Compare one bilingual audit finding per card with independent annotations of a Chinese news translation. "
    "Chinese governs meaning. Reference is an alternative English reading. Contrast is the translation "
    "under audit and the only one annotated in marks. The audit category and literal zh and en excerpts "
    "locate a possible semantic error in contrast. Identify that particular difference in meaning. "
    "In marks, three arrays in order contain the major accuracy annotations of three separate raters. "
    "For each rater independently choose match if at least one mark addresses the same specific meaning "
    "error, different if the marks clearly address other errors, uncertain if you cannot tell. Consider "
    "the source fact, who or what it concerns, and how contrast expresses or omits it. A shared word, "
    "broad span, similar category or preference for reference is insufficient. A differently named "
    "category can still identify the same problem. An omission may have empty spans and the audit may "
    "cite adjacent surviving words. Use uncertain if several readings or omissions could explain a mark. "
    "Return reviews in input order. For every ID give three decisions in rater order 1, 2, 3. Each needs "
    "a short contiguous quotation from chinese in cue and a concise explanation relating the finding "
    "to that rater's evidence. Never infer agreement from the other raters. "
    + DATA_RULE + "\n"
)
DECISIONS = ("match", "different", "uncertain")
DECISION = object_schema(
    rater=INTEGER, decision=dict(STRING, enum=list(DECISIONS)), cue=STRING, explanation=STRING,
)
SCHEMA = object_schema(reviews=array_schema(object_schema(
    id=STRING, raters={**array_schema(DECISION), "minItems": 3, "maxItems": 3},
)))


def panel(path):
    """Validate canonical MQM rows and recover the screen evidence behind each confirmed issue."""
    path = Path(path)
    evidence._outside(path)
    evidence._secure(path, directory=True)
    files = ["cases.jsonl", "key.jsonl", "reference/proposals.jsonl", "contrast/proposals.jsonl",
             "audit-contrast/audit.jsonl", "audit-contrast/summary.json"]
    for name in files:
        evidence._secure((path / name).parent, directory=True)
        evidence._secure(path / name)
    cases, labels, reference, contrast, audits = [_rows(path / name) for name in files[:-1]]
    require(len(cases) == 29)
    expected = assemble((n, ref["english"], bad["english"], case["chinese"])
                        for n, (case, ref, bad) in enumerate(zip(cases, reference, contrast, strict=True), 1))
    require(digest(expected) == digest([cases, reference, contrast]))
    require(evidence._record(path / files[-1]) == fidelity.summarize(audits))

    items = []
    for case, key, proposal, audit in zip(cases, labels, contrast, audits, strict=True):
        require(case["id"] == key["id"] == audit["id"])
        require(len(case["chinese"]) == len(case["english"]) == 1)
        require(audit["input"] == digest(case) and audit["proposal"] == digest(proposal))
        require(type(key["fluency_or_style"]) is bool)
        marks = key["major"]
        require(isinstance(marks, list) and len(marks) == 3)
        for rater in marks:
            require(isinstance(rater, list) and rater)
            for mark in rater:
                require(set(mark) == {"category", "spans"} and mark["category"].startswith("Accuracy/"))
                require(isinstance(mark["spans"], list) and all(
                    isinstance(s, str) and s.strip() in proposal["english"][0] for s in mark["spans"]
                ))
        for index, issue in confirmed(case, proposal, audit):
            card = {
                "id": digest(["concordance-1", case["id"], index])[:20],
                "chinese": case["chinese"][0], "reference": case["english"][0],
                "contrast": proposal["english"][0], "category": issue["category"],
                "zh": issue["zh"], "en": issue["en"], "marks": marks,
            }
            items.append((case["id"], index, card))
    require(sum(not row["fluency_or_style"] for row in labels) == 16)
    keyed([card for _, _, card in items])
    return labels, items, digest([cases, labels, reference, contrast, audits])


def confirmed(case, proposal, audit):
    card = edit.evidence(case)
    card["id"] = digest(["screen", case["id"], audit["input"]])[:20]
    card["original"] = card.pop("english")
    card["revision"] = proposal["english"]
    require(card["id"] == audit["screen"]["id"])
    issues = [{k: raw[k] for k in fidelity.ISSUE["properties"]} for raw in audit["issues"]]
    _check(fidelity.SCREEN_SCHEMA, {"reviews": [dict(audit["screen"], issues=issues)]})
    unresolved = audit["screen"]["status"] != "complete"
    for index, issue in enumerate(issues):
        raw = audit["issues"][index]
        verdict = fidelity._check_issue(card, issue)
        if verdict == "pending":
            question, side = fidelity._blind(card, issue, index)
            check = raw["verification"]
            _check(fidelity.VERIFY_SCHEMA, {"reviews": [check]})
            require(check["id"] == question["id"] and side == raw["revision_side"])
            verdict = fidelity._verdict(issue, question, side, check)
        require(verdict == raw["verdict"])
        unresolved |= verdict not in ("confirmed", "screen_only")
        if verdict == "confirmed" and issue["kind"] == "introduced" and issue["severity"] != "minor":
            yield index, issue
    require(audit["status"] == ("unresolved" if unresolved else "complete"))


def summary(labels, rows):
    selected = {row["id"] for row in labels}
    issues = [row for row in rows if row["case_id"] in selected]
    counts = Counter(v["effective"] for row in issues for v in row["raters"])
    result = {
        "documents": len(selected), "flagged_documents": len({row["case_id"] for row in issues}),
        "issues": len(issues), "raters": {d: counts[d] for d in DECISIONS},
        "downgraded": sum(v["effective"] != v["decision"] for row in issues for v in row["raters"]),
    }
    for threshold in (1, 2, 3):
        qualifying = [row for row in issues if row["matches"] >= threshold]
        result[f"at_least_{threshold}"] = {
            "issues": len(qualifying), "documents": len({row["case_id"] for row in qualifying}),
        }
    return result


def run(args, runner=None):
    try:
        require(1 <= args.batch <= 4 and args.workers > 0 and 0 <= args.retry_failed <= 4)
        labels, items, binding = panel(args.panel)
        root = private_dir(args.out)
        require(not (root / "calls").is_symlink())
        save(root / "inputs.json", [dict(panel_sha256=binding, batch=args.batch,
                                         model=args.model, effort=args.effort)])
        # Preserve panel order without putting two issues from one passage in a single call.
        batches = []
        for item in items:
            if not batches or len(batches[-1]) >= args.batch or batches[-1][-1][0] == item[0]:
                batches.append([])
            batches[-1].append(item)
        jobs = [(PROMPT + compact([card for _, _, card in batch]), SCHEMA) for batch in batches]
        answers = trials(args, jobs, runner or resume) if jobs else []
        rows = []
        for batch, answer in zip(batches, answers, strict=True):
            _check(SCHEMA, answer)
            for (case_id, index, card), reply in zip(batch, answer["reviews"], strict=True):
                require(card["id"] == reply["id"])
                votes = []
                for n, vote in enumerate(reply["raters"], 1):
                    require(vote["rater"] == n)
                    cue = vote["cue"]
                    supported = (any(c.isalnum() for c in cue) and cue in card["chinese"]
                                 and any(c.isalnum() for c in vote["explanation"]))
                    votes.append(dict(vote, effective=vote["decision"] if supported else "uncertain"))
                rows.append(dict(id=card["id"], case_id=case_id, issue_index=index, raters=votes,
                                 matches=sum(v["effective"] == "match" for v in votes)))
        result = {
            "positive": summary(labels, rows),
            "without_fluency_or_style": summary([k for k in labels if not k["fluency_or_style"]], rows),
        }
        save(root / "checks.jsonl", rows)
        save(root / "summary.json", [result])
        return result
    except evidence.UNSAFE:
        raise ValueError("Check the private positive panel, audit and concordance receipts") from None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Expected a valid private positive panel and concordance output")


def main():
    cli = options(Parser(prog="concordance.py", description=__doc__))
    cli.add_argument("--panel", type=Path, required=True)
    cli.add_argument("--batch", type=int, default=4)
    cli.set_defaults(model="gpt-6.2-astra", effort="high")
    try:
        print(compact(run(cli.parse_args())))
    except ValueError:
        cli.error("")


if __name__ == "__main__":
    main()
