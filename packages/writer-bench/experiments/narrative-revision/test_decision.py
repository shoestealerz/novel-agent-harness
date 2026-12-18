"""Synthetic gates and contradictions plus the committed public qualification matrix."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import decision

FIELDS = ("left", "right", "tie", "identical", "disagreement", "abstain")


def qualification():
    return json.loads((decision.ROOT / "results/qualification.json").read_text(encoding="utf-8"))


def tally(votes, labels=FIELDS):
    counts = Counter(votes)
    return {name: counts[name] for name in labels}


def matrix(x, y, labels=FIELDS):
    return {k: tally([b for a, b in zip(x, y, strict=True) if a == k], labels) for k in labels}


def axis(votes):
    scores = [{"right": 1, "left": -1}.get(v, 0) for v in votes]
    chapters = [a + b for a, b in zip(scores[::2], scores[1::2])]
    counts = tally(votes)
    return dict(counts=counts, net=sum(scores) / len(scores), discarded=dict(batches=0, ballots=0),
                chapter_net_sign=dict(positive=sum(s > 0 for s in chapters), zero=chapters.count(0),
                                      negative=sum(s < 0 for s in chapters)),
                length=dict(equal=counts.copy(), shorter=tally([]), longer=tally([])),
                alignment=dict(clear=tally(votes[2:]), partial=tally(votes[:2])))


def reader(prose, fidelity):
    labels = ("win", "loss", "other")
    groups = [[{"right": "win", "left": "loss"}.get(v, "other") for v in votes]
              for votes in (prose, fidelity)]
    table = matrix(*groups, labels)
    return dict(n=len(prose), chapters=len(prose) // 2, prose=axis(prose), fidelity=axis(fidelity),
                table=table, both_wins=table["win"]["win"], prose_wins_fidelity_losses=table["win"]["loss"])


def audit(n, *, introduced=0, critical=0, identical=None, unresolved=0, missing=0):
    # A verifier may upgrade an introduction even when no screen called it critical.
    result = dict(passages=n, complete=n - (identical or 0) - unresolved - missing,
                  invalid=0, withheld=missing, unresolved=unresolved,
                  screened_issues=introduced, checks=introduced, verdicts={"confirmed": introduced},
                  introduced=dict(minor=0, material=introduced, critical=0),
                  repaired=dict(minor=0, material=0, critical=0),
                  pre_existing=dict(minor=0, material=0, critical=0),
                  confirmed_material_introduced=introduced, confirmed_critical_introduced=critical,
                  passages_material_introduced=int(introduced > 0),
                  confirmed_material_repaired=0, passages_material_repaired=0)
    if identical is not None:
        result.update(identical=identical, changed=n - identical, changed_paragraphs=n - identical)
    return result


def pair(n, prose=4, fidelity=0, second=1, local=0, chapter=0, same=3):
    def outcomes(margin):
        decided = ["right" if margin > 0 else "left"] * abs(margin)
        other = n - len(decided) - same - 2
        return decided + ["disagreement", "abstain"] + ["tie"] * other + ["identical"] * same

    a, b, c, d, e = map(outcomes, (prose, fidelity, second, local, chapter))
    agreement = {}
    for name, left, right in (("prose", a, c), ("fidelity", b, d)):
        cross = matrix(left, right)
        agreement[name] = dict(table=cross, both_win=cross["right"]["right"], both_lose=cross["left"]["left"],
                               opposed=cross["right"]["left"] + cross["left"]["right"])
    transitions = dict(n=n, matrix=matrix(b, e),
                       flips=sum({x, y} == {"left", "right"} for x, y in zip(b, e)),
                       newly_decided=sum(x not in FIELDS[:2] and y in FIELDS[:2] for x, y in zip(b, e)),
                       newly_inconclusive=sum(x in FIELDS[:2] and y not in FIELDS[:2] for x, y in zip(b, e)))
    changes = dict(paragraphs=n, changed_passages=n - same, changed_paragraphs=n - same,
                   left_words=500, right_words=500, removed_words=100, inserted_words=100,
                   absolute_word_count_difference=0)
    return dict(primary=reader(a, b), secondary=reader(c, d), chapter=dict(axis(e), transitions=transitions),
                changes=changes, agreement=agreement, delta=audit(n, identical=same))


def confirmation(passed=1, **margins):
    data = qualification()
    for unused in ("council", "reprise", "line"):
        del data["editing"][unused]
    scale = pair(64)
    scale = {k: scale[k] for k in ("changes", "primary")}
    data.update(n=64, chapters=32, partial=2, passed=passed,
                comparisons={"direct-fourth": scale, "fourth-proofread": pair(64, **margins)},
                audits=dict(fourth=audit(64), proofread=audit(64)))
    return data


class DecisionTests(unittest.TestCase):
    def test_public_commitment_and_qualification(self):
        report = decision.run(decision.parser().parse_args([]))
        self.assertEqual(set(report), {"qualification"})
        result = report["qualification"]
        self.assertEqual(result["order"], ["proofread", "council", "reprise"])
        self.assertEqual(result["winner"], "proofread")
        self.assertEqual(result["candidates"]["proofread"]["secondary"]["fidelity"], 4)
        self.assertEqual(result["candidates"]["council"]["primary"]["fidelity"], 3)

    def test_selection_uses_minimum_margins_then_cost_then_name(self):
        data = qualification()
        rows = data["comparisons"]
        # A greater primary English win alone cannot compensate for a low second result.
        data["partial"] = 2
        rows["direct-fourth"] = pair(24)
        rows["fourth-reprise"] = pair(24, prose=14, second=2)
        rows["fourth-proofread"] = pair(24, prose=8, second=6, fidelity=2, local=2)
        rows["fourth-council"] = pair(24, prose=6, second=9, fidelity=7, local=1)
        self.assertEqual(decision.qualification(data)["order"], ["proofread", "council", "reprise"])
        rows["fourth-council"] = pair(24, prose=6, second=9, fidelity=7, local=2)
        self.assertEqual(decision.qualification(data)["winner"], "proofread")
        data["editing"]["council"] = deepcopy(data["editing"]["proofread"])
        self.assertEqual(decision.qualification(data)["winner"], "council")
        rows["fourth-council"] = pair(24, prose=1)
        rows["fourth-proofread"] = pair(24, prose=2)
        rows["fourth-reprise"] = pair(24, prose=6, second=0)
        self.assertEqual(decision.qualification(data)["order"], ["proofread"])
        rows["fourth-proofread"]["delta"] = audit(24, introduced=1, identical=3)
        self.assertIsNone(decision.qualification(data)["winner"])

    def test_confirmation_thresholds_keep_all_passages_in_denominator(self):
        result = decision.confirmation(confirmation())
        self.assertEqual((result["passed"], result["failed"], result["recommendation"]), (1, [], "proofread"))
        for changes, expected in [
            (dict(prose=3), "primary_prose"), (dict(fidelity=-1), "primary_fidelity"),
            (dict(second=0), "secondary_prose"), (dict(local=-1), "secondary_fidelity"),
            (dict(chapter=-1), "chapter_fidelity"),
        ]:
            with self.subTest(gate=expected):
                report = decision.confirmation(confirmation(passed=0, **changes))
                self.assertEqual(report["failed"], [expected])
                self.assertEqual(report["recommendation"], "fourth")

    def test_audit_counts_issues_not_only_affected_passages(self):
        data = confirmation(prose=32, second=30)
        data["audits"]["fourth"] = audit(64, introduced=1)
        data["audits"]["proofread"] = audit(64, introduced=1, unresolved=7)
        self.assertEqual(decision.confirmation(data)["passed"], 1)
        data["passed"] = 0
        for report, expected in [
            (audit(64, introduced=2), "material_increase"),
            (audit(64, introduced=1, critical=1), "critical_introduction"),
            (audit(64, missing=1), "incomplete_proposals"),
        ]:
            data["audits"]["proofread"] = report
            self.assertEqual(decision.confirmation(data)["failed"], [expected])
        data["audits"]["proofread"] = audit(64)
        pair_data = data["comparisons"]["fourth-proofread"]
        pair_data["delta"] = audit(64, introduced=1, critical=1, identical=3)
        self.assertEqual(decision.confirmation(data)["failed"], ["change_material", "change_critical"])
        pair_data["delta"] = audit(64, unresolved=1, identical=3)
        data["passed"] = 1
        self.assertEqual(decision.confirmation(data)["passed"], 1)

    def test_coherent_unfinished_run_and_unknown_costs(self):
        for key in ("usage", "reviewer_usage"):
            data = confirmation(passed=0)
            totals = data[key]
            totals.update(incomplete_stages=1, pending=1, requests=totals["requests"] + 1)
            self.assertEqual(decision.confirmation(data)["failed"], ["incomplete_work"])
            totals.update(incomplete_stages=0)
            with self.assertRaises(ValueError):
                decision.confirmation(data)
        data = qualification()
        data["editing"]["proofread"].update(failed_attempts=1, unknown_usage=1)
        with self.assertRaises(ValueError):
            decision.qualification(data)
        data = confirmation()
        data["usage"]["unknown_usage"] = 1
        self.assertEqual(decision.confirmation(data)["passed"], 1)

    def test_malformed_or_contradictory_aggregates_are_not_valid_losses(self):
        for change in [
            lambda r, p: r.update(n=63), lambda r, p: r.update(passed=True),
            lambda r, p: r.update(passed=0), lambda r, p: r.pop("reviewer_usage"),
            lambda r, p: r["usage"].update(receipts=1),
            lambda r, p: r["comparisons"].pop("direct-fourth"),
            lambda r, p: r["comparisons"].update(extra=p),
            lambda r, p: r["editing"]["fourth"].update(total_tokens=1),
            lambda r, p: p["primary"].update(chapters=31),
            lambda r, p: p["primary"].update(both_wins=1),
            lambda r, p: p["primary"]["prose"].update(net=0.5),
            lambda r, p: p["primary"]["prose"]["discarded"].update(batches=1, ballots=3),
            lambda r, p: p["primary"]["prose"]["counts"].update(left=-1, right=5),
            lambda r, p: p["secondary"]["prose"]["counts"].update(abstain=True),
            lambda r, p: p["secondary"]["fidelity"].update(net=False),
            lambda r, p: p["secondary"]["fidelity"]["counts"].pop("tie"),
            lambda r, p: p["agreement"]["prose"].update(both_win=0),
            lambda r, p: p["chapter"].update(net=1),
            lambda r, p: p["chapter"]["counts"].update(identical=2, left=1),
            lambda r, p: p["chapter"]["transitions"]["matrix"]["tie"].update(right=1),
            lambda r, p: p["delta"].update(changed=55),
            lambda r, p: p["delta"].update(complete=62),
            lambda r, p: p["delta"].update(confirmed_critical_introduced=1),
            lambda r, p: r["audits"]["proofread"].update(changed_paragraphs=14),
            lambda r, p: r["audits"]["fourth"].update(confirmed_material_introduced=1),
            lambda r, p: r["audits"]["proofread"].update(passages=63),
            lambda r, p: r["audits"]["proofread"].update(screened_issues=1),
            lambda r, p: r["audits"].pop("proofread"),
        ]:
            data = confirmation()
            change(data, data["comparisons"]["fourth-proofread"])
            with self.subTest(line=change.__code__.co_firstlineno), self.assertRaises(ValueError):
                decision.confirmation(data)
        with self.assertRaises(ValueError):
            decision.confirmation(confirmation(prose=3, passed=1))

    def test_freeze_and_exact_qualification_commitment(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        args = decision.parser().parse_args([])
        lock = json.loads(args.freeze.read_text())
        args.freeze = root / "lock"
        for field, altered in [("primary", "council"), ("passages", 24), ("control", "other")]:
            args.freeze.write_text(json.dumps(dict(lock, **{field: altered})))
            with self.assertRaises(ValueError):
                decision.run(args)
        args.freeze.write_text(json.dumps(lock))
        args.qualification = root / "qualification"
        args.qualification.write_text(json.dumps(qualification()))
        with self.assertRaises(ValueError):
            decision.run(args)
        # Even a matching hash cannot authorize the wrong winner.
        changed = qualification()
        changed["comparisons"]["fourth-council"] = changed["comparisons"]["fourth-proofread"]
        changed["editing"]["council"] = changed["editing"]["proofread"]
        args.qualification.write_text(json.dumps(changed))
        lock["implementation_sha256"][decision.QUALIFICATION] = sha256(args.qualification.read_bytes()).hexdigest()
        args.freeze.write_text(json.dumps(lock))
        with self.assertRaises(ValueError):
            decision.run(args)

    def test_cli_distinguishes_failed_gate_from_invalid_or_untrusted_file(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        path = folder / "untrusted-name.json"
        cmd = [sys.executable, "-B", str(decision.ROOT / "decision.py"), "--confirmation", str(path)]
        data = confirmation(passed=0, chapter=-1)
        path.write_text(json.dumps(data))
        result = subprocess.run(cmd, text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout)["confirmation"]["failed"], ["chapter_fidelity"])
        for raw in ('{"n":64,' + json.dumps(data)[1:], '{"n":NaN}', '{"n":"untrusted-content"}', "[]"):
            path.write_text(raw)
            result = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(result.stdout)
            self.assertNotIn("untrusted", result.stderr)
            self.assertNotIn(str(folder), result.stderr)
