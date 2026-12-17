"""Screen revisions against Chinese and independently verify disputed facts."""
import argparse
from collections import Counter
from pathlib import Path

from edit import evidence, render
from protocol import DATA_RULE, STRING, array_schema, compact, digest, groups, load, match, object_schema, options, private_dir, save, trials

SCREEN = (
    "Audit English translations of Chinese xianxia fiction for accuracy. " + DATA_RULE +
    "Compare original and revision to zh_focus in context, reading across paragraph boundaries. "
    "Some source edges can overlap neighboring passages. Judge only the English focus. "
    "Allow faithful compression, recasting, idioms, metaphor, rhythm, voice and plausible ambiguity. "
    "Do not hunt for stylistic nits. Check who spoke, acted or was affected, negation, omitted details, "
    "added claims, certainty, intent, chronology, relationships, realm, title, rank and cultivation mechanics. "
    "Distinguish facts from characters' guesses. Respect established terms where supported. "
    "Return one review per ID. Use uncertain if evidence or alignment prevents assessment, explaining why in note. "
    "List each distinct factual issue once, or [] when none. An introduced error affects the revision only, "
    "a repaired error the original only, a pre_existing error both. Report each separately even within one sentence. "
    "Critical reverses a pivotal fact or breaks continuity, material changes a reader's understanding, "
    "minor is a real but low-impact meaning shift. For each issue quote a short exact contiguous substring "
    "from one zh_focus paragraph in zh and one from the faulty English in en (use revision for pre_existing). "
    "For omissions quote the nearest surviving words. No ellipses or extra quotation marks. "
    "Explain the specific source fact and how each version treats it in the issue note.\n"
)
VERIFY = (
    "You are a bilingual fact checker. " + DATA_RULE +
    "Read the marked Chinese cue in zh_focus with the surrounding text. Establish its meaning first. "
    "Then independently judge whether A or B misstates this particular fact. Ignore unrelated differences. "
    "Check implied agents, speakers, omissions, inventions, hierarchy, technical meaning, time and degree of belief. "
    "Do not align paragraph by paragraph or penalize neighboring content outside the English scope. "
    "A literary rendering can depart from Chinese syntax and imagery while conveying the same intent. "
    "An equally defensible reading is not an error. Return one review per ID. Set faulty to the version in "
    "error (A or B), both if both err, neither if both are sound, uncertain if evidence is insufficient. "
    "Use critical for a plot-changing distortion, material for a consequential change of meaning, minor for "
    "a small inaccuracy, none for neither or uncertain. Quote a verbatim zh_focus span containing the marked cue "
    "in zh and a verbatim span from the faulty version in en (for omission use the adjacent text, for both "
    "use A, otherwise leave en empty). Use a single paragraph per quote, no extra punctuation. Explain separately "
    "what Chinese implies and what each English version implies in note.\n"
)
SEVERITIES = ["minor", "material", "critical"]
ISSUE = object_schema(
    kind=dict(STRING, enum=["introduced", "pre_existing", "repaired"]),
    severity=dict(STRING, enum=SEVERITIES),
    category=dict(STRING, enum=["agency", "speaker", "omission", "addition", "modality", "rank",
                               "relationship", "mechanics", "chronology", "terminology", "other"]),
    zh=STRING, en=STRING, note=STRING,
)
SCREEN_SCHEMA = object_schema(reviews=array_schema(object_schema(
    id=STRING, status=dict(STRING, enum=["complete", "uncertain"]), note=STRING, issues=array_schema(ISSUE),
)))
VERIFY_SCHEMA = object_schema(reviews=array_schema(object_schema(
    id=STRING, faulty=dict(STRING, enum=["A", "B", "both", "neither", "uncertain"]),
    severity=dict(STRING, enum=[*SEVERITIES, "none"]), zh=STRING, en=STRING, note=STRING,
)))


def _stage(args, name, questions, instruction, schema, runner):
    if not questions:
        return []
    # A column is a chapter for screens and one passage for verification.
    # Reading across columns keeps multiple checks of a passage in fresh sessions.
    columns = {}
    for group, card in questions:
        columns.setdefault(group, []).append(card)
    chunks = []
    for i in range(max(map(len, columns.values()))):
        chunks.extend(groups([column[i] for column in columns.values() if i < len(column)], args.batch))
    child = argparse.Namespace(**{**vars(args), "out": args.out / name})
    jobs = [(instruction + compact(chunk), schema) for chunk in chunks]
    answers = trials(child, jobs, runner)
    return [review for chunk, answer in zip(chunks, answers, strict=True)
            for review in match(chunk, answer["reviews"])]


def _quoted(cue, paragraphs):
    return bool(cue.strip()) and any(cue in text for text in paragraphs)


def _check_issue(card, issue):
    kind = issue["kind"]
    faulty = "original" if kind == "repaired" else "revision"
    if not (issue["note"].strip() and _quoted(issue["zh"], card["zh_focus"])
            and _quoted(issue["en"], card[faulty])):
        return "unsupported"
    if kind == "pre_existing":
        return "screen_only"
    if card["original"] == card["revision"]:
        return "inconsistent"
    if kind == "introduced" and issue["severity"] == "minor":
        return "screen_only"
    return "pending"


def _blind(card, issue, index):
    token = digest(["check", card["id"], index, issue["zh"]])
    revised = "A" if int(token[-1], 16) % 2 else "B"
    other = "B" if revised == "A" else "A"
    context = {k: v for k, v in card.items() if k not in ("id", "original", "revision")}
    # Keep field order fixed regardless of the assignment.
    versions = {revised: card["revision"], other: card["original"]}
    return {**context, "id": token[:20], "cue": issue["zh"], "category": issue["category"],
            "A": versions["A"], "B": versions["B"]}, revised


def _verdict(issue, card, revised, check):
    side = check["faulty"]
    if side == "uncertain":
        return "uncertain"
    if not (check["note"].strip() and issue["zh"] in check["zh"] and _quoted(check["zh"], card["zh_focus"])):
        return "unsupported"
    if side == "neither":
        return "dismissed" if check["severity"] == "none" else "inconsistent"
    if check["severity"] == "none" or not _quoted(check["en"], card["A" if side == "both" else side]):
        return "unsupported"
    if side == "both" or (side == revised) != (issue["kind"] == "introduced"):
        return "disputed"
    if issue["severity"] != "minor" and check["severity"] == "minor":
        return "downgraded"
    return "confirmed"


def process(cases, proposals, args, runner=None):
    """Return private passage records and aggregate counts, never modified proposals."""
    if not cases or args.batch < 1:
        raise ValueError("Expected cases and a positive batch size")
    ordered = match(cases, proposals)
    rows = []
    screens = {}
    selected = []
    for case, proposal in zip(cases, ordered, strict=True):
        if proposal.get("input") != digest(case):
            raise ValueError("Proposal case digest mismatch")
        context = evidence(case)
        status = proposal.get("status")
        lines = proposal.get("english")
        if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
            raise ValueError("Expected English paragraph list")
        valid = render(case, proposal, "check")["status"]
        if status in ("invalid", "withheld"):
            if valid != "unchanged":
                raise ValueError("Expected unmodified fallback")
        elif valid == "invalid" or valid != status:
            raise ValueError("Incorrect proposal status or invalid paragraph structure")
        row = {"id": case["id"], "input": proposal["input"], "proposal": digest(proposal),
               "status": status if status in ("invalid", "withheld") else "pending", "issues": []}
        rows.append(row)
        if row["status"] == "pending":
            context["id"] = digest(["screen", case["id"], proposal["input"]])[:20]
            context["original"] = context.pop("english")
            context["revision"] = proposal["english"]
            screens[context["id"]] = (row, context)
            selected.append((case["chapter"], context))

    private_dir(args.out)
    replies = _stage(args, "screen", selected, SCREEN, SCREEN_SCHEMA, runner)
    checks = {}
    pending = []
    for reply in replies:
        row, card = screens[reply["id"]]
        row["screen"] = {"id": reply["id"], "status": reply["status"], "note": reply["note"]}
        for index, finding in enumerate(reply["issues"]):
            issue = {**finding, "verdict": _check_issue(card, finding)}
            row["issues"].append(issue)
            if issue["verdict"] == "pending":
                question, revised = _blind(card, issue, index)
                checks[question["id"]] = (issue, question, revised)
                pending.append((row["id"], question))

    for check in _stage(args, "verify", pending, VERIFY, VERIFY_SCHEMA, runner):
        issue, question, revised = checks[check["id"]]
        issue["verification"] = check
        issue["revision_side"] = revised
        issue["verdict"] = _verdict(issue, question, revised, check)

    for row in rows:
        if row["status"] == "pending":
            unresolved = row["screen"]["status"] != "complete" or any(
                i["verdict"] not in ("confirmed", "screen_only") for i in row["issues"])
            row["status"] = "unresolved" if unresolved else "complete"
    return rows, summarize(rows)


def summarize(rows):
    status = Counter(row["status"] for row in rows)
    issues = [i for row in rows for i in row["issues"]]
    summary = {"passages": len(rows), **{s: status[s] for s in ("complete", "invalid", "withheld", "unresolved")},
               "screened_issues": len(issues), "checks": sum("verification" in i for i in issues),
               "verdicts": dict(Counter(i["verdict"] for i in issues))}
    for kind in ("introduced", "repaired", "pre_existing"):
        findings = [i for i in issues if i["kind"] == kind]
        summary[kind] = {s: sum(i["severity"] == s for i in findings) for s in SEVERITIES}
        if kind == "pre_existing":
            continue
        counts = [sum(i["verdict"] == "confirmed" and i["kind"] == kind and i["severity"] != "minor"
                      for i in r["issues"]) for r in rows]
        summary["confirmed_material_" + kind] = sum(counts)
        summary["passages_material_" + kind] = sum(n > 0 for n in counts)
    return summary


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--proposals", type=Path, required=True)
    parser.add_argument("--batch", type=int, default=5)
    args = parser.parse_args()
    rows, summary = process(load(args.cases), load(args.proposals), args)
    save(args.out / "audit.jsonl", rows)
    save(args.out / "summary.json", [summary])
    print(compact(summary))


if __name__ == "__main__":
    main()
