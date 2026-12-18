"""Challenge a translation's factual implications and check each concern in a fresh reading."""
import workshop
from anchored import contains
from protocol import INTEGER, STRING, array_schema, digest, object_schema, save

CHALLENGE = (
    "Read each short Chinese fiction passage and the numbered working English as two accounts of the same "
    "moment. What does a reader of each know, suspect or still have no way of knowing? Track the agent, "
    "recipient, viewpoint, speaker and listener. Distinguish speech, thought and reported belief. Test the "
    "order and duration of events, a possibility or attempt versus a completed change of state, cause, "
    "rank, kinship and the local meaning of each term. Check the scope of a negative, condition, quantity, "
    "comparison and degree. Look for a lost action or an unsupported narrowing of an ambiguous relationship. "
    "Read zh_focus with its neighbors. Paragraph breaks can differ, especially at a partial boundary. "
    "Neighbors are context only. Earlier English and prior term matches may be wrong. "
    "Return one challenge per ID. Report only independent, consequential differences in what the reader "
    "would infer, at most four risks per passage. Use risks=[] when the readings agree. Never recommend "
    "wording. For each risk give the local working paragraph number, category, one short contrast stating "
    "the difference, and two brief exact quotes without enclosing marks. Copy zh from one zh_focus paragraph "
    "and en from the numbered working paragraph, including whole words and the exact punctuation. For an "
    "omission, anchor en to the surrounding clause. No guesses about material outside the passage."
)
CATEGORIES = [
    "agency", "viewpoint", "speaker", "time", "state", "term", "polarity", "quantity", "degree",
    "relationship", "cause", "certainty", "other",
]
RISK = object_schema(number=INTEGER, category={**STRING, "enum": CATEGORIES}, zh=STRING, en=STRING, contrast=STRING)
CHALLENGES = object_schema(challenges=array_schema(object_schema(
    id=STRING, risks={**array_schema(RISK), "maxItems": 4},
)))

RESOLVE = (
    "As a bilingual fiction editor, establish your own reading of zh_focus in context, then read the "
    "numbered working English. What must a reader conclude, and what remains open? The earlier translation "
    "and term matches can be wrong. Neighbors can clarify a reference but their events must stay outside "
    "the focus. A partial boundary may cut across a clause. Do not assume matching paragraph breaks. "
    "Now test each risk. Its two excerpts locate a question, never a verdict. Try to defend the working "
    "reading, including figurative meaning or an implication conveyed elsewhere. Return one decision per "
    "risk using its risk index. Choose dismissed for a faithful reading, uncertain when the evidence is "
    "inconclusive, confirmed only for a demonstrable loss, invention or distortion in the working text. "
    "Preserve real ambiguity. Repair only confirmed discrepancies in the indicated paragraph, with the "
    "smallest natural change that restores the Chinese meaning in this narrator's or speaker's voice. "
    "Keep unrelated wording verbatim, including other sentences in the same paragraph. Preserve every "
    "listed expression in its paragraph, quotation marks, speaker boundaries, internal verse breaks and "
    "paragraph divisions. Check for new implications. If a safe repair is unavailable, leave the text alone. "
    "Return one edit per ID. Combine repairs to a paragraph into a single correction. Give its local number, "
    "the complete replacement paragraph and as cue the exact zh string of a confirmed risk for that number. "
    "Return corrections=[] if no repairs survive."
)
DECISION = object_schema(risk=INTEGER, verdict={**STRING, "enum": ["confirmed", "dismissed", "uncertain"]})
RESOLUTIONS = object_schema(edits=array_schema(object_schema(
    id=STRING, decisions=array_schema(DECISION),
    corrections=array_schema(object_schema(number=INTEGER, cue=STRING, replacement=STRING)),
)))


def _source(card, cue):
    return any(c.isalnum() for c in cue) and any(cue in p for p in card["zh_focus"])


def _screen(card, risks):
    working = dict(card["english"])
    accepted, discarded = [], []
    seen = set()
    for risk in risks:
        n, zh, en = risk["number"], risk["zh"], risk["en"]
        key = (n, zh.strip(), en.strip())
        if type(n) is not int or n not in working:
            reason = "paragraph"
        elif not _source(card, zh):
            reason = "source"
        elif not any(c.isalnum() for c in en) or not contains(working[n], en):
            reason = "working"
        elif not risk["contrast"].strip():
            reason = "empty_contrast"
        elif key in seen:
            reason = "duplicate"
        else:
            seen.add(key)
            accepted.append(dict(risk, risk=len(accepted) + 1))
            continue
        discarded.append(dict(risk, reason=reason))
    return accepted, discarded


def _gate(card, answer):
    decisions = {d["risk"]: d["verdict"] for d in answer["decisions"]}
    if (len(decisions) != len(answer["decisions"])
            or decisions.keys() != {r["risk"] for r in card["risks"]}):
        raise ValueError("Incomplete, duplicate or foreign risk decision")
    confirmed = {(r["number"], r["zh"]) for r in card["risks"] if decisions[r["risk"]] == "confirmed"}
    changes, blocked = [], {}
    for item in answer["corrections"]:
        n, cue = item["number"], item["cue"]
        if (n, cue) in confirmed:
            changes.append(item)
            continue
        # A blank cue withholds the change while preserving all shared address and layout checks.
        changes.append(dict(item, cue=""))
        blocked[n] = cue
    return {"id": card["id"], "corrections": changes}, blocked


def process(cases, args, runner=None):
    drafts, cards = workshop.prepare(cases, args)
    challenges = workshop.ask(cases, cards, args, "challenge", CHALLENGE, CHALLENGES, "challenges", runner)
    records, active, questions = [], [], []
    for case, draft, card, challenge in zip(cases, drafts, cards, challenges, strict=True):
        keep, discard = _screen(card, challenge["risks"])
        records.append({"id": case["id"], "input": draft["input"], "draft": digest(draft),
                        "card": card["id"], "accepted": keep, "discarded": discard})
        if keep:
            # Only send locations and categories. The first reader's interpretation stays private.
            risks = [{k: r[k] for k in ("risk", "number", "category", "zh", "en")} for r in keep]
            active.append(case)
            questions.append(dict(card, risks=risks))
    save(args.out / "challenge" / "risks.jsonl", records)

    answers = {card["id"]: {"id": card["id"], "corrections": []} for card in cards}
    blocked = {}
    if active:
        replies = workshop.ask(active, questions, args, "resolve", RESOLVE, RESOLUTIONS, "edits", runner)
        for card, reply in zip(questions, replies, strict=True):
            key = card["id"]
            answers[key], blocked[key] = _gate(card, reply)
    rows = workshop.apply(cases, drafts, cards, list(answers.values()), "scrutiny")
    for case, card, row in zip(cases, cards, rows, strict=True):
        denied = blocked.get(card["id"], {})
        for item in row["withheld"]:
            number = item["paragraph"] - case["start"] + 1
            if number in denied:
                cue = denied[number]
                item.update(cue=cue, unsupported=not _source(card, cue), reason="no_confirmed_cue")
    return rows


if __name__ == "__main__":
    workshop.main(process, __doc__)
