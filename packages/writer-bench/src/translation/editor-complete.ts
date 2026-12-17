import type { ExecutionTask } from "../contracts.ts"
import { passage } from "./baseline.ts"
import type { Message } from "./model.ts"

type Draft = ReturnType<typeof passage>
export type Proposal = {
  proposed?: string[]
  error?: string
  citations?: { ref: string; quote: string; before: string; after: string }[]
}

export function completeMessages(task: ExecutionTask, mode: string, system: Message): Message[] {
  const input = passage(task)
  const align = mode === "source-lines"
  if (align && !input.source) throw new Error("Citations require a Chinese source")
  const lines = input.draft.map((text, i) => input.refs[i] + " | " + text).join("\n")
  const evidence = input.source?.split("\n").map((text, i) => "c" + (i + 1) + " | " + text).join("\n")
  const focus = align
    ? [
      "Check only for contradictions between the English and the corresponding Chinese. Follow the Chinese for facts.",
      "Pay attention to actors, relationships, actions, numbers, directions, timing and negation.",
      "Make the smallest English correction that fixes a definite mistranslation. Do not change the style.",
      "Return every English paragraph in order. On each line give the original English ID, the corresponding Chinese ID and the final English paragraph.",
      "Use exactly this format for every line: p1 | c2 | English text. Cite up to three consecutive Chinese IDs separated by commas when needed.",
    ]
    : [
      "This translation has already been edited. Make the smallest correction that fixes a definite error.",
      "Leave all other wording and punctuation exactly as written. Do not rewrite for taste.",
      "Keep deliberate fragments, emphasis, imagery, dialogue cadence, names, honorifics and narrative tense.",
      "Do not resolve an ambiguity without evidence. If uncertain, leave it alone.",
      "Return every English paragraph once, in order, even when unchanged. Use exactly the input format: ID | final paragraph.",
    ]
  const parts = [
    task.prompt,
    evidence ? "Chinese evidence only\n" + evidence : "",
    focus.join(" "),
    "English excerpt\n" + lines,
    "Return all " + input.refs.length + " numbered English paragraphs and nothing else. No notes or headings.",
  ]
  return [system, { role: "user", content: parts.filter(Boolean).join("\n\n") }]
}

function boundedCorrection(before: string, after: string) {
  const a = before.split(/\s+/)
  const b = after.split(/\s+/)
  let start = 0
  while (start < a.length && a[start] === b[start]) start++
  let end = 0
  while (end < Math.min(a.length, b.length) - start && a.at(-end - 1) === b.at(-end - 1)) end++
  return Math.max(a.length, b.length) - start - end <= 12 && !/\p{Script=Han}/u.test(after)
}

export function completeProposal(input: Draft, lines: string[], mode: string): Proposal {
  const align = mode === "source-lines"
  const source = input.source?.split("\n") ?? []
  if (align && !source.length) throw new Error("Citations require a Chinese source")
  if (lines.length !== input.refs.length) return { error: "alignment" }
  const proposed: string[] = []
  const citations: Proposal["citations"] = []
  for (const [i, line] of lines.entries()) {
    const fields = line.split("|").map((x) => x.trim())
    const text = fields.at(-1)
    if (fields.length !== (align ? 3 : 2) || !text || /[\r\n]/.test(text) || text === "UNCHANGED") return { error: "format" }
    if (fields[0] !== input.refs[i]) return { error: "wrong-id" }
    proposed.push(text)
    if (!align) continue
    const refs = fields[1].split(",").map((id) => id.trim())
    const first = Number(refs[0].slice(1))
    if (refs.length > 3 || !Number.isSafeInteger(first) || first < 1 || first + refs.length - 1 > source.length
      || refs.some((ref, index) => ref !== "c" + (first + index))) return { error: "unsupported-citation" }
    const quote = source.slice(first - 1, first - 1 + refs.length).join("\n")
    if (!/\p{Script=Han}/u.test(quote)) return { error: "unsupported-citation" }
    if (text === input.draft[i]) continue
    if (!boundedCorrection(input.draft[i], text)) return { error: "broad-correction" }
    citations.push({ ref: input.refs[i], quote, before: input.draft[i], after: text })
  }
  return { proposed, citations }
}
