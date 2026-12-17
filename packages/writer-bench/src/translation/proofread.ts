import { pathToFileURL } from "node:url"
import { parseTask, protocolVersion, type ExecutionResponse, type ExecutionTask } from "../contracts.ts"
import { readRequest } from "../targets/shared.ts"
import { passage } from "./baseline.ts"
import { runPolish } from "./polish.ts"

function tokens(text: string) {
  return text.toLowerCase().match(/[\p{L}\p{M}\p{N}]+(?:[-'’][\p{L}\p{M}\p{N}]+)*/gu) ?? []
}

function tense(word: string) {
  if (["was", "were", "had", "did"].includes(word)) return "past"
  if (["am", "is", "are", "has", "have", "do", "does"].includes(word)) return "present"
  return undefined
}

// Leave the source intact when an apparent correction could change chronology
// or erase a word. These suggestions remain available outside the reading copy.
export function reviewRisk(before: string, after: string) {
  const a = tokens(before)
  const b = tokens(after)
  if (b.length > a.length) return "insertion"
  let i = 0
  while (i < b.length && a[i] === b[i]) i++
  if (b.length < a.length) {
    const repeated = i > 0 && a.length === b.length + 1 && a[i] === a[i - 1]
    if (repeated && a.slice(i + 1).every((word, j) => b[i + j] === word)) return undefined
    return "deletion"
  }
  for (; i < b.length; i++) {
    if (a[i] === b[i]) continue
    if (b[i].length === 1 && !["a", "i"].includes(b[i])) return "single-letter"
    const from = tense(a[i])
    const to = tense(b[i])
    if (from && to && from !== to) return "tense"
    if (a[i].endsWith("ing") && b[i].endsWith("ed") || b[i].endsWith("ing") && a[i].endsWith("ed")) return "participle"
  }
  return undefined
}

export function proofreadResult(task: ExecutionTask, result: ExecutionResponse): ExecutionResponse {
  if (result.taskId !== task.id || result.metadata?.strategy !== "compact") throw new Error("Expected a matching compact proposal")
  const { draft, refs } = passage(task)
  const lines = result.text.split("\n")
  if (lines.length !== refs.length || lines.some((line) => !line.trim())) throw new Error("Unaligned compact output")
  const queue: { ref: string; reason: string; proposed: string }[] = []
  const kept = lines.map((line, i) => {
    if (line === draft[i]) return line
    const reason = reviewRisk(draft[i], line)
    if (!reason) return line
    queue.push({ ref: refs[i], reason, proposed: line })
    return draft[i]
  })
  const edits = kept.flatMap((replacement, i) => replacement === draft[i] ? [] : [{ target: refs[i], replacement }])
  const status = queue.length ? edits.length ? "partial" : "withheld" : result.metadata.status
  return {
    ...result, text: kept.join("\n"),
    metadata: { ...result.metadata, strategy: "proofread", status },
    artifacts: { ...result.artifacts, edits, data: { ...result.artifacts?.data, queue } },
  }
}

export async function proofread(task: ExecutionTask) {
  return proofreadResult(task, await runPolish(task, "compact"))
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const request = await readRequest()
  if (request.protocolVersion !== protocolVersion || request.kind !== "execute") throw new Error("Expected execution protocol v1")
  console.log(JSON.stringify(await proofread(parseTask(request.task))))
}
