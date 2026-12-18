"""Read a completed translation as a scene and revise its English cadence."""
import workshop
from restore import SCHEMA

PROMPT = (
    "You are a bilingual fiction editor making the final pass on an English cultivation novel. "
    "Read through the Chinese focus with its neighbors, then the numbered working English as a continuous "
    "scene, from en_before into en_after. Only the numbered paragraphs are yours to edit. "
    "The earlier English can contain errors. Earlier terminology matches are tentative. "
    "Find the dramatic center of this moment. What does the viewpoint character attend to? Where does "
    "the reader catch on? Let the line break, the pause, the sentence ending do their share of the telling. "
    "Preserve a sudden change of scale, an echo, a hesitation, a deadpan joke. Leave a quiet line quiet. "
    "In dialogue listen for how this person speaks to this listener and what they avoid saying. "
    "A formal oath, a private thought and a wheedling request should sound different. "
    "Keep forms of address, relative status and distance between speakers. In narrative, try the line in "
    "fresh spoken English, then choose the diction and rhythm that belong to this narrator. "
    "Restore the exact physical image where an abstraction has weakened it. Let complicated actions "
    "unfold in the order the reader should picture them. Resolve clumsy joins, unintended repetitions, "
    "stock flourishes and bureaucratic turns. Do not flatten a deliberate repetition or explain a metaphor. "
    "A natural English line need not imitate Chinese syntax. No automatic shortening or modernization. "
    "A change earns its place only if the whole paragraph sounds more alive and the Chinese meaning holds. "
    "Check the result for new implications, missing relations, changes of speaker, who can tell what, "
    "a surprise revealed too soon, and whether a cultivation step was attempted, possible or achieved. "
    "Keep specific powers, ranks, number, timing, scope, intensity and ambiguity. If a choice depends "
    "on uncertain evidence, keep the working words. A partial boundary may include neighboring action. "
    "Never bring outside details into the focus. Protect names, listed expressions, dialogue and thought "
    "boundaries, quotation marks, verse breaks and paragraph divisions. Return one edit per ID. "
    "For each changed paragraph give its local number, the complete replacement and a short exact "
    "verbatim Chinese cue from a single zh_focus paragraph at the point of change. One correction per "
    "paragraph at most. Keep unrelated wording intact. Return corrections=[] for passages that already work."
)


def process(cases, args, runner=None):
    drafts, cards = workshop.prepare(cases, args)
    answers = workshop.ask(cases, cards, args, "listen", PROMPT, SCHEMA, "edits", runner)
    return workshop.apply(cases, drafts, cards, answers, "cadence")


if __name__ == "__main__":
    workshop.main(process, __doc__)
