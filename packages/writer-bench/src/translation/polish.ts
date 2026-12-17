import type { ExecutionResponse, ExecutionTask } from "../contracts.ts"
import { passage } from "./baseline.ts"
import { messages, renderRevision } from "./editor.ts"
import { localCompletion } from "./model.ts"

type Attempt = Parameters<typeof renderRevision>[2]

// Accept a single consistent alternative spelling of every expected ID. Never
// infer missing IDs from row position or confuse source IDs with draft IDs.
function normalize(task: ExecutionTask, text: string) {
  const refs = passage(task).refs
  const lines = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean)
  if (lines.length !== refs.length || !lines.every((line, index) => {
    const id = /^([1-9]\d*)\s*\|/.exec(line)?.[1]
    return id !== undefined && "p" + id === refs[index]
  })) return text
  return lines.map((line) => "p" + line).join("\n")
}

function receipt(attempt: Attempt, response: ExecutionResponse) {
  return {
    raw: attempt.text, reason: attempt.reason, status: response.metadata?.status,
    error: response.metadata?.error, usage: attempt.usage,
  }
}

// Only the narrow proofread mode applies this additional policy. Broader
// literary substitutions remain visible in the comparison artifacts.
export function compactEdit(before: string, after: string) {
  const markup = /[_*`|<>{}\uFFFD]/g
  if ((before.match(markup) ?? []).join("") !== (after.match(markup) ?? []).join("")) return false
  const a = before.split(/\s+/)
  const b = after.split(/\s+/)
  let start = 0
  while (start < a.length && a[start] === b[start]) start++
  let end = 0
  while (end < Math.min(a.length, b.length) - start && a.at(-end - 1) === b.at(-end - 1)) end++
  return Math.max(a.length, b.length) - start - end <= 1
}

export async function polish(
  task: ExecutionTask,
  first: Attempt,
  fallback?: () => Promise<Attempt>,
  compact = false,
): Promise<ExecutionResponse> {
  const text = first.complete ? normalize(task, first.text) : first.text
  const initial = renderRevision(task, "copyedit-guarded", { ...first, text })
  const attempts = [receipt(first, initial)]
  let final = initial
  if (initial.metadata?.status === "invalid" && fallback) {
    const retry = await fallback()
    if (first.model !== retry.model || first.maxTokens !== retry.maxTokens) throw new Error("Fallback model or budget changed")
    final = renderRevision(task, "focused-guarded", retry)
    attempts.push(receipt(retry, final))
  }
  const input = passage(task)
  const withheld: string[] = []
  const proposed = final.text.split("\n")
  const kept = proposed.map((line, index) => {
    if (!compact || line === input.draft[index] || compactEdit(input.draft[index], line)) return line
    withheld.push(input.refs[index])
    return input.draft[index]
  })
  const edits = (final.artifacts?.edits ?? []).filter((edit) => !withheld.includes(edit.target))
  const status = withheld.length ? edits.length ? "partial" : "withheld" : final.metadata?.status
  return {
    ...final, text: kept.join("\n"),
    metadata: {
      ...final.metadata, status, strategy: compact ? "compact" : fallback ? "polish" : "numbered", normalized: text !== first.text,
      retried: attempts.length > 1, firstStatus: initial.metadata?.status,
    },
    usage: {
      inputTokens: attempts.reduce((n, a) => n + a.usage.inputTokens, 0),
      outputTokens: attempts.reduce((n, a) => n + a.usage.outputTokens, 0),
    },
    artifacts: { ...final.artifacts, edits, data: { ...final.artifacts?.data, raw: attempts[attempts.length - 1].raw, attempts, withheld } },
  }
}

export async function runPolish(task: ExecutionTask, strategy: "numbered" | "polish" | "compact") {
  const first = await localCompletion(messages(task, "copyedit"))
  return polish(task, first, strategy === "numbered" ? undefined : () => localCompletion(messages(task, "focused")), strategy === "compact")
}
