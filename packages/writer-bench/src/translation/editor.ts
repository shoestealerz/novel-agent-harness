import { pathToFileURL } from "node:url"
import { parseTask, protocolVersion, type ExecutionResponse, type ExecutionTask } from "../contracts.ts"
import { readRequest } from "../targets/shared.ts"
import { directMessages, passage } from "./baseline.ts"
import { localCompletion, type Message } from "./model.ts"

type Draft = ReturnType<typeof passage>
type Attempt = Pick<Awaited<ReturnType<typeof localCompletion>>, "text" | "complete" | "reason" | "usage" | "model" | "maxTokens">

export const strategies = ["guarded", "guarded-window", "sparse", "sparse-guarded"] as const
export type Strategy = typeof strategies[number]

export function strategyName(value: string) {
  const strategy = strategies.find((name) => name === value)
  if (!strategy) throw new Error("Unknown editor strategy")
  return strategy
}

export function messages(task: ExecutionTask, strategy: Strategy): Message[] {
  const direct = directMessages(task)
  if (!strategy.startsWith("sparse")) return direct
  const input = passage(task)
  const source = input.source
    ? "The Chinese chapter is evidence only. Check meaning in the matching portion. Never extend the English excerpt.\n\n" + input.source + "\n\n"
    : ""
  const instructions = [
    "Only return paragraphs you change. Use the original ID, a vertical bar, and the complete replacement on one line.",
    "Omit unchanged paragraphs. Copy IDs exactly. Do not combine or split paragraphs.",
    "If nothing needs changing, return only UNCHANGED. No preamble, headings, notes or markdown.",
  ].join(" ")
  const draft = input.draft.map((text, i) => input.refs[i] + " | " + text).join("\n")
  return [direct[0], { role: "user", content: task.prompt + "\n\n" + source + instructions + "\n\nEnglish excerpt\n" + draft }]
}

function reconstruct(input: Draft, attempt: Attempt, sparse: boolean) {
  if (!attempt.complete) return { error: "incomplete" }
  const lines = attempt.text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean)
  if (!lines.length) return { error: "empty" }
  if (!sparse) return lines.length === input.draft.length ? { proposed: lines } : { error: "alignment" }
  if (lines.length === 1 && lines[0] === "UNCHANGED") return { proposed: input.draft }
  const changes = new Map<string, string>()
  for (const line of lines) {
    const parts = /^([^\s|]+)\s*\|\s*(.+)$/u.exec(line)
    if (!parts || !parts[2].trim()) return { error: "format" }
    if (!input.refs.includes(parts[1])) return { error: "unknown-id" }
    if (changes.has(parts[1])) return { error: "duplicate-id" }
    changes.set(parts[1], parts[2].trim())
  }
  return { proposed: input.refs.map((ref, i) => changes.get(ref) ?? input.draft[i]) }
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
  const plan = reconstruct(input, attempt, strategy.startsWith("sparse"))
  const rejected: { ref: string; reasons: string[] }[] = []
  const proposed = plan.proposed ?? input.draft
  const filtered = proposed.map((text, index) => {
    const original = input.draft[index]
    if (strategy === "sparse") return text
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
    artifacts: { edits, data: { raw: attempt.text, rejected } },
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
