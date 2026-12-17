"""Compare proposals with independent, anonymous, order-reversed ballots."""
import argparse
import secrets
from collections import Counter
from pathlib import Path

from blind import packet, score
from inference import _check
from protocol import DATA_RULE, STRING, array_schema, compact, digest, groups, load, match, object_schema, options, private_dir, save, trials


RUBRICS = {
    "prose": (
        "You are a sharp English-language fiction editor and an experienced reader of cultivation novels. "
        "Which sample would you rather continue reading as a novel on the evidence of these passages? "
        "Read each as continuous prose. Judge cadence, precision, dialogue with a distinct speaker, thought, "
        "clarity, subtext, rhythm at a turn and whether imagery feels alive. Notice translated syntax, cliché, "
        "generic intensifiers or over-explaining. Respect purposeful repetition, silence, unfamiliar cultural "
        "terms and a terse or formal authorial register. Do not reflexively choose the smoother, shorter, more "
        "ornate, longer or more standardized version. Ignore typographic differences alone. You lack the source, "
        "so never guess fidelity or assume either sample is the original."
    ),
    "fidelity": (
        "You are a Chinese-English literary translator evaluating fidelity to Chinese xianxia fiction. "
        "Which sample better preserves the Chinese: participants, who speaks or acts upon whom, causality, "
        "time, rank, register, omitted subjects, imagery, degree of certainty and implications? "
        "Prefer a rendering that retains these without unsupported interpretation. An idiom can be translated "
        "freely. Ignore polished style when accuracy is equal. A Chinese boundary can contain additional text "
        "belonging to a neighboring English paragraph. Do not punish both versions for the same boundary."
    ),
}
QUESTION = (
    " For each pair give one specific brief reason in English rooted in the actual text and your choice. "
    "Use A for sample a, B for sample b. Use tie for no meaningful preference and abstain for insufficient "
    "evidence. A and B order is random per pair. Give exactly one verdict per ID.\n"
)
SCHEMA = object_schema(votes=array_schema(object_schema(
    id=STRING, reason=STRING, choice={"type": "string", "enum": ["A", "B", "tie", "abstain"]},
)))


def check_version(cases, rows):
    aligned = match(cases, rows)
    if len({r["method"] for r in rows}) != 1:
        raise ValueError("Mixed methods")
    for case, row in zip(cases, aligned, strict=True):
        texts = row["english"]
        if (row["input"] != digest(case) or not isinstance(texts, list)
                or len(texts) != len(case["english"]) or any(not isinstance(x, str) or not x.strip() for x in texts)):
            raise ValueError("Proposal does not match the input")
    return aligned


def compare(cases, left, right, rubric):
    left, right = check_version(cases, left), check_version(cases, right)
    if left[0]["method"] == right[0]["method"]:
        raise ValueError("Methods must have distinct names")
    result = []
    for case, a, b in zip(cases, left, right, strict=True):
        first, last = case["zh_focus"]
        base = case["zh_start"]
        source = case["chinese"][first - base:last - base + 1]
        result.append({"id": case["id"], "chapter": case["chapter"], "left": a["english"], "right": b["english"],
                       "chinese": source if rubric == "fidelity" else []})
    return result


def read_seed(out):
    path = private_dir(out) / "seed.json"
    if not path.exists():
        save(path, [{"seed": secrets.token_hex(32)}])
    return load(path)[0]["seed"]


def review(args, cases, left, right, runner=None):
    pairs = compare(cases, left, right, args.rubric)
    seed = read_seed(args.out)
    sessions = [packet(pairs, seed, direction) for direction in (False, True)]
    save(args.out / "private-keys.jsonl", [k for _, k in sessions])
    jobs = [(i, batch) for i, (cards, _) in enumerate(sessions) for batch in groups(cards, args.batch)]
    prompts = [(DATA_RULE + RUBRICS[args.rubric] + QUESTION + compact(batch), SCHEMA) for _, batch in jobs]
    replies = trials(args, prompts, runner) if jobs else []
    votes = [[], []]
    abstain = getattr(args, "abstain_invalid_batch", False)
    invalid = []
    for job, ((i, cards), response) in enumerate(zip(jobs, replies, strict=True)):
        if abstain:
            # Only a complete, schema-valid response is eligible for this policy.
            _check(SCHEMA, response)
        flag = "card_coverage"
        try:
            ordered = match(cards, response["votes"])
            if any(not v["reason"].strip() for v in ordered):
                flag = "blank_rationale"
                raise ValueError("Missing review rationale")
        except ValueError:
            if not abstain:
                raise
            invalid.append({"job": job, "reverse": bool(i), "flag": flag, "ballots": len(cards)})
            ordered = [{"id": card["id"], "choice": "abstain", "invalid_batch": flag,
                        "reason": "Entire review batch discarded by the evaluator."} for card in cards]
        votes[i].extend(ordered)
    result = score(sessions[0][1], votes[0], sessions[1][1], votes[1])
    if abstain:
        save(args.out / "invalid-batches.json", [{
            "batches": len(invalid), "ballots": sum(item["ballots"] for item in invalid), "details": invalid,
        }])
    save(args.out / "ballots.jsonl", votes)
    save(args.out / "decisions.json", [result.pop("outcomes")])
    result.update({
        "left": left[0]["method"], "right": right[0]["method"], "rubric": args.rubric,
        "positions": dict(Counter(v["choice"] for group in votes for v in group)),
        "left_status": dict(Counter(r["status"] for r in left)),
        "right_status": dict(Counter(r["status"] for r in right)),
    })
    save(args.out / "summary.json", [result])
    return result


def main():
    parser = options(argparse.ArgumentParser(description=__doc__))
    for switch in ("--cases", "--left", "--right"):
        parser.add_argument(switch, type=Path, required=True)
    parser.add_argument("--batch", type=int, default=5)
    parser.add_argument("--rubric", choices=RUBRICS, default="prose")
    parser.add_argument("--abstain-invalid-batch", action="store_true",
                        help="Discard an entire review batch on bad card coverage or a blank rationale")
    args = parser.parse_args()
    result = review(args, load(args.cases), load(args.left), load(args.right))
    print(compact({k: result[k] for k in ("n", "counts", "net", "ci95")}))


if __name__ == "__main__":
    main()
