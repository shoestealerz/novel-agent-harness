"""Check anonymous English readings against published preferences and a length baseline."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

import bootstrap
import blind
import evaluate
import evidence
import joint
import verify
from accounting import require
from protocol import compact, digest, match


PANELS = {
    70: ({"xianxia": 22, "wuxia": 22, "xuanhuan": 26}, 21, 64),
    37: ({"other": 37}, 32, 19),
}
MODELS = ("gpt-6.3-astra", "gpt-6.2-astra")


def report(panel, reviews):
    """Reconstruct one complete reviewer run. Expose only fixed categories and aggregates."""
    try:
        panel, reviews = Path(panel), Path(reviews)
        for folder in (panel, reviews):
            evidence._outside(folder)
            evidence._secure(folder, directory=True)
        cases, contrast, reference, labels = _inputs(panel)
        for name in ("seed.json", "private-keys.jsonl", "ballots.jsonl", "decisions.json",
                     "summary.json", "invalid-batches.json"):
            evidence._secure(reviews / name)
        plan = evidence._record(reviews / "plan.json")
        require(plan["model"] in MODELS and plan["effort"] == "high")
        require(len(plan["requests"]) == 2 * len(cases))

        # One document per string. A shared Chinese focus and matching line breaks
        # are assumptions of the translation pipeline that do not apply here.
        verify._verify_rubric(reviews, "prose", cases, contrast, reference)
        pairs = evaluate.compare(cases, contrast, reference, "prose")
        seed = evidence._record(reviews / "seed.json")["seed"]
        sessions = [blind.packet(pairs, seed, reverse) for reverse in (False, True)]
        discarded = evidence._ballots(reviews, "prose", sessions)
        scores = joint.assessment(reviews, "prose")[3]
        summary = evidence._record(reviews / "summary.json")
        require(set(summary) == set(scores) - {"outcomes"} | {
            "left", "right", "rubric", "positions", "left_status", "right_status"})
        for key in ("ci95", "agreement_rate", "net"):
            require(compact(summary[key]) == compact(scores[key]))
        require(not scores["counts"]["identical"])

        strata = {"genre": PANELS[len(cases)][0], "length": ("chosen_longer", "rejected_longer", "equal"),
                  "gap": ("one", "larger")}
        result = {"all": _counts(labels, scores["outcomes"]), "discarded": discarded}
        for field, options in strata.items():
            result[field] = {k: _counts([r for r in labels if r[field] == k], scores["outcomes"]) for k in options}
        return result
    except evidence.UNSAFE:
        raise ValueError("Invalid writing panel or incomplete review") from None


def _rows(path):
    require(not path.parent.is_symlink())
    evidence._secure(path)
    return verify._rows(path)


def _inputs(panel):
    cases = _rows(panel / "cases.jsonl")
    genres, prompts, longer = PANELS[len(cases)]
    contrast = match(cases, _rows(panel / "contrast/proposals.jsonl"))
    reference = match(cases, _rows(panel / "reference/proposals.jsonl"))
    keys = match(cases, _rows(panel / "key.jsonl"))
    labels, seen = [], {}
    for case, other, chosen, key in zip(cases, contrast, reference, keys, strict=True):
        chapter = case["chapter"]
        require(type(chapter) is int and (chapter in seen or chapter == len(seen) + 1))
        require(seen.setdefault(chapter, key["genre"]) == key["genre"])
        require(re.fullmatch("[0-9a-f]{20}", case["id"]))
        require(set(case) == {"id", "chapter", "start", "before", "after", "english",
                              "chinese", "zh_start", "zh_focus", "terms"})
        require(all(case[k] == [] for k in ("before", "after", "chinese", "terms")))
        require(all(type(case[k]) is int and case[k] == 1 for k in ("start", "zh_start")))
        require(case["zh_focus"] == [1, 0] and all(type(n) is int for n in case["zh_focus"]))
        for row, method, status, changed in ((chosen, "reference", "unchanged", 0), (other, "contrast", "edited", 1)):
            require(set(row) == {"id", "input", "method", "status", "english", "changed"})
            require(row["input"] == digest(case) and row["method"] == method and row["status"] == status)
            require(type(row["changed"]) is int and row["changed"] == changed)
            require(isinstance(row["english"], list) and len(row["english"]) == 1)
            text = row["english"][0]
            require(isinstance(text, str) and text.strip() and "\r\n" not in text)
        require(case["english"] == chosen["english"] != other["english"])

        require(set(key) == {"id", "chapter", "genre", "chosen_words", "rejected_words", "gap"})
        require(type(key["chapter"]) is int and key["chapter"] == chapter and key["genre"] in genres)
        require(type(key["gap"]) is int and key["gap"] in (1, 2, 3))
        a, b = key["chosen_words"], key["rejected_words"]
        require(type(a) is int and a == len(chosen["english"][0].split()))
        require(type(b) is int and b == len(other["english"][0].split()))
        if key["genre"] == "other":
            require(10 * max(a, b) <= 11 * min(a, b))
        length = "chosen_longer" if a > b else "rejected_longer" if b > a else "equal"
        labels.append(dict(id=case["id"], chapter=chapter, genre=key["genre"], length=length,
                           gap="one" if key["gap"] == 1 else "larger"))
    require(Counter(row["genre"] for row in labels) == genres and len(seen) == prompts)
    require(sum(row["length"] == "chosen_longer" for row in labels) == longer)
    return cases, contrast, reference, labels


def _counts(labels, outcomes):
    votes, lengths = Counter(), Counter()
    longer_selected = shorter_selected = 0
    clusters = defaultdict(Counter)
    for item in labels:
        side = outcomes[item["id"]]
        votes[side] += 1
        lengths[item["length"]] += 1
        if side in ("left", "right") and item["length"] != "equal":
            longer = (side == "right") == (item["length"] == "chosen_longer")
            longer_selected += longer
            shorter_selected += not longer
        cluster = clusters[item["chapter"]]
        cluster["n"] += 1
        cluster["net"] += (side == "right") - (side == "left")
        cluster["human"] += side == "right"
        cluster["length"] += item["length"] == "chosen_longer"
        cluster["difference"] += (side == "right") - (item["length"] == "chosen_longer")

    n = len(labels)

    def estimate(field):
        # Keep all responses to a prompt together, including for the paired difference.
        samples = {k: {"n": v["n"], "delta": v[field]} for k, v in clusters.items()}
        return (sum(v[field] for v in clusters.values()) / n if n else None), blind._interval(samples)

    net, ci = estimate("net")
    human, human_ci = estimate("human")
    length, length_ci = estimate("length")
    difference, difference_ci = estimate("difference")
    agreements = votes["right"] + votes["left"] + votes["tie"]
    eligible = n - votes["abstain"]
    return {
        "n": n, "prompts": len(clusters), "wins": votes["right"], "losses": votes["left"],
        "ties": votes["tie"], "disagreements": votes["disagreement"], "abstentions": votes["abstain"],
        "net": net, "ci95": ci, "human_agreement": human, "human_agreement_ci95": human_ci,
        "order_agreements": agreements, "order_agreement_n": eligible,
        "order_agreement_rate": agreements / eligible if eligible else None,
        "longer_selected": longer_selected, "shorter_selected": shorter_selected,
        "length_only": {"wins": lengths["chosen_longer"], "losses": lengths["rejected_longer"],
                        "ties": lengths["equal"], "human_agreement": length, "human_agreement_ci95": length_ci},
        "agreement_minus_length": difference, "agreement_minus_length_ci95": difference_ci,
    }


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Expected matching private --panel and --reviews directories")


if __name__ == "__main__":
    parser = Parser(prog="writing_review.py", description=__doc__)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(compact(report(args.panel, args.reviews)))
    except ValueError:
        parser.error("")
