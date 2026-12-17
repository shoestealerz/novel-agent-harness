import { pathToFileURL } from "node:url"
import { parseTask, protocolVersion, type ExecutionResponse, type ExecutionTask } from "../contracts.ts"
import { readRequest } from "../targets/shared.ts"
import { directMessages, passage } from "./baseline.ts"
import { completeMessages, completeProposal, type Proposal } from "./editor-complete.ts"
import { localChanges } from "./editor-local.ts"
import { localCompletion, type Message } from "./model.ts"

type Draft = ReturnType<typeof passage>
type Attempt = Pick<Awaited<ReturnType<typeof localCompletion>>, "text" | "complete" | "reason" | "usage" | "model" | "maxTokens">

export const strategies = [
  "copyedit", "copyedit-guarded", "copyedit-local", "source-lines",
  "source-check", "guarded", "guarded-window", "sparse", "sparse-guarded",
  "local", "sparse-local", "focused-local", "fragment-local",
  "focused", "focused-guarded", "fragment", "fragment-guarded",
] as const
export type Strategy = typeof strategies[number]

export function strategyName(value: string) {
  const strategy = strategies.find((name) => name === value)
  if (!strategy) throw new Error("Unknown editor strategy")
  return strategy
}

export function generationFor(strategy: Strategy) {
  if (strategy.startsWith("guarded") || strategy === "local") return "direct"
  return strategy.replace(/-(guarded|local)$/, "")
}

export function messages(task: ExecutionTask, strategy: Strategy): Message[] {
  const direct = directMessages(task)
  const mode = generationFor(strategy)
  if (mode === "direct") return direct
  if (mode === "copyedit" || mode === "source-lines") return completeMessages(task, mode, direct[0])
  const input = passage(task)
  const source = input.source
    ? "The Chinese chapter is evidence only. Check meaning in the matching portion. Never extend the English excerpt.\n\n" + input.source + "\n\n"
    : ""
  const draft = input.draft.map((text, i) => input.refs[i] + " | " + text).join("\n")
  if (mode === "source-check") {
    if (!input.source) throw new Error("Source checks require the corresponding Chinese passage")
    const directive = [
      "Check the following translation for a concrete contradiction with the Chinese. The Chinese is authoritative.",
      "Compare who did what to whom, negatives, quantities, direction, timing and certainty. A fluent sentence can be factually wrong.",
      "Ignore stylistic differences. Do not retranslate, standardize names, expand the excerpt or add implicit facts.",
      "For each clear factual error give one line with four fields separated by vertical bars.",
      "Use the exact paragraph ID | short unique English words to replace | corrected English words | exact supporting Chinese substring.",
      "Copy both quoted spans verbatim without extra quotation marks. At most one change per paragraph.",
      "If there is no clear contradiction return only UNCHANGED. No other text.",
    ].join(" ")
    return [direct[0], { role: "user", content: [
      task.prompt, directive, "Chinese source\n" + input.source, "English excerpt\n" + draft, "Factual corrections only",
    ].join("\n\n") }]
  }
  if (mode === "focused" || mode === "fragment") {
    const scope = [
      "This translation has already been edited. Make the smallest correction that fixes a definite error.",
      "Leave all other wording and punctuation exactly as written. Do not rewrite for taste.",
      "Keep deliberate fragments, emphasis, imagery, dialogue cadence, names, honorifics and narrative tense.",
      "Do not resolve an ambiguity without evidence. If uncertain, leave it alone.",
    ].join(" ")
    const format = mode === "focused"
      ? "For each error, output only the affected paragraph, corrected. Use one line per changed paragraph in the form ID | corrected paragraph."
      : "For each error output one line in the form ID | exact original words | corrected words. Quote a short unique span from the paragraph, without adding quotation marks. Include enough words to make the span unique. One replacement per paragraph."
    const contract = "Do not list unchanged text. If no definite error is present reply exactly UNCHANGED. No comments, headings or markdown."
    return [direct[0], { role: "user", content: [task.prompt, source + scope, "English excerpt\n" + draft, format + " " + contract].join("\n\n") }]
  }
  const instructions = [
    "Only return paragraphs you change. Use the original ID, a vertical bar, and the complete replacement on one line.",
    "Omit unchanged paragraphs. Copy IDs exactly. Do not combine or split paragraphs.",
    "If nothing needs changing, return only UNCHANGED. No preamble, headings, notes or markdown.",
  ].join(" ")
  return [direct[0], { role: "user", content: task.prompt + "\n\n" + source + instructions + "\n\nEnglish excerpt\n" + draft }]
}

function fragment(original: string, change: string) {
  const parts = change.split("|").map((part) => part.trim())
  if (parts.length !== 2 || !parts[0] || !parts[1]) return undefined
  const [before, after] = parts
  const start = original.indexOf(before)
  if (start < 0 || start !== original.lastIndexOf(before)) return undefined
  const end = start + before.length
  const letter = /[\p{L}\p{M}\p{N}]/u
  if (start && letter.test(original[start - 1]) && letter.test(before[0])) return undefined
  if (end < original.length && letter.test(original[end]) && letter.test(before.at(-1) ?? "")) return undefined
  return original.slice(0, start) + after + original.slice(end)
}

function reconstruct(input: Draft, attempt: Attempt, mode: string): Proposal {
  if (mode === "source-check" && !input.source) throw new Error("Source checks require the corresponding Chinese passage")
  if (!attempt.complete) return { error: "incomplete" }
  const lines = attempt.text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean)
  if (!lines.length) return { error: "empty" }
  if (mode === "copyedit" || mode === "source-lines") return completeProposal(input, lines, mode)
  if (mode === "direct") return lines.length === input.draft.length ? { proposed: lines } : { error: "alignment" }
  if (lines.length === 1 && lines[0] === "UNCHANGED") return { proposed: input.draft }
  const changes = new Map<string, string>()
  const citations: Proposal["citations"] = []
  for (const line of lines) {
    const parts = /^([^\s|]+)\s*\|\s*(.+)$/u.exec(line)
    if (!parts || !parts[2].trim()) return { error: "format" }
    if (!input.refs.includes(parts[1])) return { error: "unknown-id" }
    if (changes.has(parts[1])) return { error: "duplicate-id" }
    const original = input.draft[input.refs.indexOf(parts[1])]
    if (mode === "source-check") {
      const fields = parts[2].split("|").map((item) => item.trim())
      const [before, after, quote] = fields
      if (fields.length !== 3 || !input.source?.includes(quote) || (quote.match(/\p{Script=Han}/gu)?.length ?? 0) < 2) {
        return { error: "unsupported-citation" }
      }
      if (before === after || /\p{Script=Han}/u.test(after) || after.split(/\s+/).length > 30) return { error: "invalid-change" }
      const replacement = fragment(original, before + "|" + after)
      if (!replacement || /[\r\n]/.test(replacement)) return { error: "invalid-span" }
      citations.push({ ref: parts[1], quote, before, after })
      changes.set(parts[1], replacement)
      continue
    }
    const replacement = mode === "fragment" ? fragment(original, parts[2]) : parts[2].trim()
    if (!replacement || /[\r\n]/.test(replacement)) return { error: "invalid-span" }
    changes.set(parts[1], replacement)
  }
  return { proposed: input.refs.map((ref, i) => changes.get(ref) ?? input.draft[i]), citations }
}

const locks = {
  names: /\b[A-Z][a-z]+(?:[ -][A-Z][a-z]+)+\b/g,
  quantities: /\b(?:\d+(?:[.,]\d+)*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)\b/gi,
  polarity: /\b(?:not|never|no|none|neither|nor|without|nothing|nobody|cannot|[a-z]+n['’]t)\b/gi,
  modality: /\b(?:may|might|perhaps|maybe|possibly|likely|apparently|seem(?:s|ed)?|could|probably|suspect(?:s|ed)?)\b/gi,
  speakers: /\b(?:he|she|his|her|hers|him|they|them|their|theirs|we|our|ours|us|my|me|mine|i|you|your|yours)\b/gi,
}

function signature(text: string, pattern: RegExp) {
  return (text.match(pattern) ?? []).join("|").toLowerCase().replaceAll("’", "'")
}

export function reviewReasons(original: string, proposed: string) {
  if (proposed === original) return []
  const issues = Object.entries(locks).flatMap(([reason, pattern]) =>
    signature(original, pattern) === signature(proposed, pattern) ? [] : [reason])
  if ((original.match(/["“”]/g)?.length ?? 0) !== (proposed.match(/["“”]/g)?.length ?? 0)) issues.push("dialogue")
  if (/[\r\n]|\p{Script=Han}|^(\s*#|.*\|\s*$)/u.test(proposed) && !/\p{Script=Han}/u.test(original)) issues.push("format")
  const source = original.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []
  const target = proposed.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []
  const inventory = new Map<string, number>()
  for (const word of source) inventory.set(word, (inventory.get(word) ?? 0) + 1)
  let retained = 0
  for (const word of target) {
    const count = inventory.get(word) ?? 0
    if (!count) continue
    inventory.set(word, count - 1)
    retained++
  }
  const length = Math.max(source.length, target.length)
  if (length - retained > Math.max(1, Math.floor(length / 4)) || !retained) issues.push("rewrite")
  return issues
}

export function renderRevision(task: ExecutionTask, strategy: Strategy, attempt: Attempt): ExecutionResponse {
  const input = passage(task)
  const plan = reconstruct(input, attempt, generationFor(strategy))
  const rejected: { ref: string; reasons: string[] }[] = []
  const proposed = plan.proposed ?? input.draft
  const filtered = proposed.map((text, index) => {
    const original = input.draft[index]
    if (text === original) return text
    if (strategy.endsWith("local")) {
      const selected = localChanges(original, text, (value) => reviewReasons(original, value).length > 0)
      if (selected !== text) rejected.push({ ref: input.refs[index], reasons: ["outside-local-scope"] })
      return selected
    }
    if (!strategy.includes("guarded")) return text
    const reasons = reviewReasons(original, text)
    if (!reasons.length) return text
    rejected.push({ ref: input.refs[index], reasons })
    return original
  })
  const lines = strategy === "guarded-window" && rejected.length ? input.draft : filtered
  const edits = lines.flatMap((replacement, i) => replacement === input.draft[i] ? [] : [{ target: input.refs[i], replacement }])
  const status = plan.error ? "invalid" : rejected.length ? edits.length ? "partial" : "withheld" : edits.length ? "edited" : "unchanged"
  return {
    protocolVersion, taskId: task.id, text: lines.join("\n"), usage: attempt.usage,
    metadata: { strategy, model: attempt.model, maxTokens: attempt.maxTokens, reason: attempt.reason, status, error: plan.error },
    artifacts: { edits, data: { raw: attempt.text, rejected, citations: plan.citations?.length ? plan.citations : undefined } },
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const request = await readRequest()
  if (request.protocolVersion !== protocolVersion || request.kind !== "execute") throw new Error("Expected execution protocol v1")
  const task = parseTask(request.task)
  const strategy = strategyName(process.argv[2])
  const result = await localCompletion(messages(task, strategy))
  console.log(JSON.stringify(renderRevision(task, strategy, result)))
}
