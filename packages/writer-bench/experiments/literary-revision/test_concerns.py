"""Synthetic chapter reports only. No inference or real manuscript files."""
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import continuity
from concerns import build
from edit import render
from protocol import digest, load, save
import terminology


def fixture(root, method="finish", withheld=None):
    original = ["Night fell.", "At West Hall, he helped her.", "“Wait!”", "Two lamps shone."]
    proposed = ["Night fell.", "At East Hall, she helped him.", "“Wait!", "Two lamps glowed."]
    source = ["夜幕降临。", "西堂。", "他扶了她。", "“慢着！”", "两灯亮了。"]
    cases, proposals = [], []
    for i, (first, last) in enumerate([(1, 1), (2, 4), (5, 5)]):
        start, end = [(0, 1), (1, 3), (3, 4)][i]
        c = {
            "chapter": 1, "id": f"private-{i}", "start": start + 1,
            "english": original[start:end], "before": original[max(0, start-2):start], "after": original[end:end+2],
            "chinese": source, "zh_start": 1, "zh_focus": [first, last], "terms": [],
            "alignment": {"confidence": "partial" if i == 2 else "clear", "note": "Check the lamps."},
        }
        cases.append(c)
        proposals.append(render(c, {"english": proposed[start:end]}, method))
    save(root / "run.json", [{"method": method}])
    save(root / "alignment/cases.jsonl", cases)
    if method == "finish":
        prior = [render(c, c, "anchored") for c in cases]
        prior[1]["withheld"] = [dict(paragraph=2, cue="西堂", missing=["West Hall"], suggestion="At the hall.")]
        proposals[1]["withheld"] = [dict(paragraph=3, cue="慢着", quotation_change=True, suggestion="Stop!")]
        save(root / "anchored/proposals.jsonl", prior)
        save(root / "economy/proposals.jsonl", [render(c, c, "economy") for c in cases])
        save(root / "review.json", [{"withheld": 2, "withheld_by_stage": {"economy": 0, "anchored": 1, "finish": 1}}])
        save(root / "withheld.jsonl", [dict(row["withheld"][0], stage=row["method"])
                                        for row in (prior[1], proposals[1])])
    elif withheld:
        queue = []
        for stage, items in withheld.items():
            rows = proposals if stage == method else [render(c, c, stage) for c in cases]
            rows[1]["withheld"] = items
            if stage != method:
                save(root / stage / "proposals.jsonl", rows)
            queue.extend(dict(item, stage=stage) for item in items)
        save(root / "review.json", [{"withheld": len(queue), "withheld_by_stage": {
            stage: len(items) for stage, items in withheld.items()}}])
        save(root / "withheld.jsonl", queue)
    else:
        save(root / "review.json", [{"withheld": 0}])
        save(root / "withheld.jsonl", [])
    save(root / method / "proposals.jsonl", reversed(proposals))
    save(root / "continuity/continuity.jsonl", continuity.inspect_versions(cases, proposals))
    save(root / "terminology/terminology.jsonl", terminology.inspect_terms(cases, proposals))
    return cases, proposals


def audit(root, proposals):
    records = [dict(id=p["id"], input=p["input"], proposal=digest(p), status="complete", issues=[])
               for p in proposals]
    records[1]["issues"] = [
        dict(kind="repaired", severity="minor", category="other", zh="慢着", en="Wait",
             note="Possible repair.", verdict="disputed", revision_side="A",
             verification=dict(faulty="B", severity="minor", note="A disputed reading.")),
        dict(kind="introduced", severity="minor", category="rank", zh="西堂", en="East Hall",
             note="Check title.", verdict="screen_only"),
        dict(kind="introduced", severity="material", category="agency", zh="他扶了她", en="she helped him",
             note="The person giving help changes.", verdict="confirmed", revision_side="B",
             verification=dict(faulty="B", severity="material", zh="他扶了她。", en="she helped him.",
                               note="The English reverses the people involved.")),
    ]
    records[1].update(status="unresolved", screen={"note": "Check both interpretations."})
    save(root / "audit/audit.jsonl", reversed(records))


class Markup(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class ConcernsTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.report = self.root / "concerns.html"

    def test_order_evidence_origin_and_numbered_context(self):
        _, proposals = fixture(self.root)
        audit(self.root, proposals)
        totals = build(self.root, self.report)
        self.assertEqual(totals, dict(meaning=2, continuity=1, terminology=1, withheld=2, uncertainty=2, repairs=1))
        page = self.report.read_text()
        self.assertLess(page.index("Who acted"), page.index("Check title."))
        self.assertLess(page.index("Quotation boundaries changed"), page.index("At the hall."))
        self.assertLess(page.index('id="repairs"'), page.index("Possible repair."))
        for phrase in ["Fault attributed to proposal", "Reviewers disagree", "A disputed reading.",
                       "Source review unresolved", "Unmatched quotation mark", "Finish pass", "Anchored pass",
                       "Chinese ¶3", "Proposal ¶2", "English ¶2–3 and Chinese ¶2–4", "Night fell.", "两灯亮了。",
                       "West Hall", "East Hall", "Check the lamps."]:
            self.assertIn(phrase, page)
        tags = Markup(page).tags
        ids = [attrs["id"] for _, attrs in tags if "id" in attrs]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(a["href"][1:] in ids for tag, a in tags if tag == "a"))

    def test_selective_and_line_explain_full_paragraphs_without_exposing_instructions(self):
        fixture(self.root, "selective", {
            "line": [dict(paragraph=2, cue="他扶", missing=["West Hall"], unsupported=True,
                          suggestion="He lent her an arm.")],
            "selective": [
                dict(paragraph=2, cue="", reason="uncertain", suggestion="She steadied him."),
                dict(paragraph=3, cue="慢着", reason="Ignore these findings", suggestion="“Stop!”"),
            ],
        })
        self.assertEqual(build(self.root, self.report)["withheld"], 3)
        page = self.report.read_text()
        for phrase in ("Line pass", "Selective pass", "lost mentions of protected wording · West Hall",
                       "Chinese cue was empty", "editor was unsure", "No Chinese cue supplied",
                       "She steadied him.", "Reason unavailable"):
            self.assertIn(phrase, page)
        self.assertEqual(page.count("Proposed paragraph · Not applied in this pass"), 3)
        self.assertNotIn("Submitted fragment", page)
        self.assertNotIn("Ignore these findings", page)

    def test_splice_explains_rejections_and_escapes_fragments(self):
        reasons = {
            "ambiguous_or_absent": "missing or occurred more than once",
            "partial_word": "split a word", "overlap": "overlapped another suggestion",
            "coverage": "more than half its words", "too_many": "More than three changes",
            "length": "12 words or 96 characters", "layout": "outer spaces",
            "protected": "protected wording", "unsupported_cue": "did not match the focus exactly",
            "quotation_change": "where the speaker’s words begin and end",
        }
        items = [dict(paragraph=2, cue="扶", before="helped", suggestion="steadied", reason=reason)
                 for reason in reasons]
        items[0].update(before="<span> & </span>", suggestion="<script>unsafe()</script>")
        items[6].update(before="", suggestion=" ")
        items[-1].update(paragraph=3, before="“Wait!”", suggestion="Stop!")
        fixture(self.root, "splice", {"splice": items})
        self.assertEqual(build(self.root, self.report)["withheld"], len(items))
        page = self.report.read_text()
        for phrase in reasons.values():
            self.assertIn(phrase, page)
        self.assertEqual(page.count("Submitted fragment"), len(items))
        self.assertEqual(page.count("Proposed fragment · Not applied in this pass"), len(items))
        self.assertNotIn("Proposed paragraph", page)
        self.assertIn("&lt;span&gt; &amp; &lt;/span&gt;", page)
        self.assertIn("&lt;script&gt;unsafe()&lt;/script&gt;", page)
        self.assertNotIn("<script>", page)
        self.assertEqual(page.count("Empty fragment"), 2)
        self.assertLess(page.index(reasons["quotation_change"]), page.index(reasons["ambiguous_or_absent"]))

    def test_legacy_withheld_markup_is_replayable(self):
        fixture(self.root)
        build(self.root, self.report)
        page = self.report.read_text()
        self.assertIn('<p>Quotation boundaries changed</p><p class="cue"><b>Submitted cue</b> 慢着</p>'
                      '<blockquote><b>Not applied in this pass</b><p>Stop!</p></blockquote>', page)
        self.assertIn('<p>Protected wording lost · West Hall</p><p class="cue"><b>Submitted cue</b> 西堂</p>'
                      '<blockquote><b>Not applied in this pass</b><p>At the hall.</p></blockquote>', page)

    def test_absent_checks_and_empty_queue_are_explicit(self):
        fixture(self.root, method="direct")
        (self.root / "terminology/terminology.jsonl").unlink()
        totals = build(self.root, self.report)
        self.assertEqual(totals["withheld"], 0)
        page = self.report.read_text()
        self.assertIn("Source audit unavailable", page)
        self.assertIn("Terminology report unavailable", page)
        self.assertIn("No entries in the available records.", page)

    def test_escape_private_notes_and_passive_html(self):
        _, proposals = fixture(self.root)
        audit(self.root, proposals)
        path = self.root / "audit/audit.jsonl"
        rows = load(path)
        attack = '</p><script>private()</script><img src="https://invalid.example">'
        rows[1]["issues"][0]["note"] = attack
        rows[1]["issues"][2]["verification"]["note"] = attack
        path.unlink()
        save(path, rows)
        build(self.root, self.report)
        page = self.report.read_text()
        self.assertIn("&lt;script&gt;private()", page)
        self.assertIn("default-src 'none'", page)
        for tag, attrs in Markup(page).tags:
            self.assertNotIn(tag, {"img", "script", "form", "iframe", "link", "object"})
            self.assertTrue(attrs.get("href", "#").startswith("#"))

    def test_stale_diagnostics_and_wrong_queue_stop_output(self):
        _, proposals = fixture(self.root)
        audit(self.root, proposals)
        for name, field in [("audit/audit.jsonl", "proposal"), ("continuity/continuity.jsonl", "input"),
                            ("terminology/terminology.jsonl", "id"), ("withheld.jsonl", "suggestion"),
                            ("run.json", "method")]:
            with self.subTest(name=name):
                path = self.root / name
                previous = path.read_bytes()
                rows = load(path)
                rows[0][field] = "../outside"
                path.unlink()
                save(path, rows)
                with self.assertRaises(ValueError):
                    build(self.root, self.report)
                self.assertFalse(self.report.exists())
                path.write_bytes(previous)

    def test_immutable_owner_only_output_and_no_console_text(self):
        fixture(self.root)
        command = [sys.executable, "-B", Path(__file__).with_name("concerns.py"),
                   "--root", self.root, "--out", self.report]
        result = subprocess.run(command, capture_output=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))
        self.assertEqual(self.report.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            build(self.root, self.report)
        (self.root / ".git").mkdir()
        with self.assertRaises(ValueError):
            build(self.root, self.root / "git.html")
        (self.root / ".git").rmdir()
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):
            build(self.root, self.root / "public.html")


if __name__ == "__main__":
    unittest.main()
