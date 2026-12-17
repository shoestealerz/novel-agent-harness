import { pathToFileURL } from "node:url"
import { parseTask, requireObject, requireString, type Task } from "../contracts.ts"
import { readJsonl } from "../io.ts"
import { passage } from "./baseline.ts"

function words(text: string) {
  return text.toLowerCase().replaceAll("’", "'").match(/[\p{L}\p{N}]+(?:'[\p{L}]+)*/gu) ?? []
}

function occurrences(sequence: string[], anchor: string[]) {
  if (!anchor.length) return 0
  return sequence.reduce((count, _, start) =>
    count + Number(anchor.every((word, offset) => word === sequence[start + offset])), 0)
}

export function repairState(clean: string, corrupt: string, candidate: string | undefined) {
  const original = words(clean)
  const draft = words(corrupt)
  if (original.join(" ") === draft.join(" ")) throw new Error("Probe must change a word")
  if (!candidate) return "unaligned"
  const output = words(candidate)
  let start = 0
  while (start < original.length && original[start] === draft[start]) start++
  let suffix = 0
  while (suffix < Math.min(original.length, draft.length) - start
    && original.at(-suffix - 1) === draft.at(-suffix - 1)) suffix++
  const left = Math.max(0, start - 1)
  const right = Math.max(0, suffix - 1)
  const correct = original.slice(left, original.length - right)
  const fault = draft.slice(left, draft.length - right)
  const fingerprint = (tokens: string[]) => [occurrences(tokens, correct), occurrences(tokens, fault)].join("/")
  const gold = fingerprint(original)
  const before = fingerprint(draft)
  if (gold === before) return "unresolved"
  const after = fingerprint(output)
  if (after === gold) return "recovered"
  if (after === before) return "retained"
  return "unresolved"
}

function editDistance(a: string[], b: string[]) {
  const row = Array.from({ length: b.length + 1 }, (_, i) => i)
  for (let i = 0; i < a.length; i++) {
    let previous = row[0]
    row[0] = i + 1
    for (let j = 1; j <= b.length; j++) {
      const next = row[j]
      row[j] = Math.min(row[j - 1] + 1, row[j] + 1, previous + Number(a[i] !== b[j - 1]))
      previous = next
    }
  }
  return row[b.length]
}

const numbers = /\b(?:\d+(?:[.,]\d+)*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)\b/gi
const negatives = /\b(?:not|never|nothing|no|nobody|none|neither|nor|without|cannot|[a-z]+n['’]t)\b/gi
const uncertainty = /\b(?:might|perhaps|maybe|possibly|likely|apparently|seemed?|could|probably|suspected)\b/gi
const titles = /\b[A-Z][a-z]+(?:[ -][A-Z][a-z]+)+\b/g

// These are review flags, not semantic judgments. Compare at paragraph scope so
// moving a number to another speaker cannot cancel out in a window total.
function signature(text: string, pattern: RegExp) {
  return (text.match(pattern) ?? []).map((match) => match.toLowerCase().replaceAll("’", "'")).join("|")
}

export function diagnostics(task: Task, text: string) {
  const input = passage(task)
  const lines = text ? text.split("\n") : []
  const aligned = lines.length === input.draft.length && lines.every((line) => line.trim())
  const source = input.draft.join("\n")
  const before = words(source)
  const after = words(text)
  const changed = input.draft.filter((line, i) => line !== lines[i]).length
  const shift = (pattern: RegExp) => aligned
    ? input.draft.some((line, i) => signature(line, pattern) !== signature(lines[i], pattern))
    : null
  const title = shift(titles)
  const number = shift(numbers)
  const negation = shift(negatives)
  const hedge = shift(uncertainty)
  const quote = shift(/["“”]/g)
  const outlier = !before.length || after.length < 0.75 * before.length || after.length > 1.25 * before.length
  const probe = task.metadata?.probe ? requireObject(task.metadata.probe, "probe") : undefined
  const target = probe ? input.refs.indexOf(requireString(probe.ref, "probe.ref")) : -1
  if (probe && target < 0) throw new Error("Probe outside focus")
  const untouched = aligned && input.draft.every((line, i) => i === target || line === lines[i])
  const gold = probe ? requireString(probe.gold, "probe.gold") : undefined
  const restored = gold ? aligned && lines[target] === gold : null
  const local = gold ? repairState(gold, input.draft[target], aligned ? lines[target] : undefined) : null
  return {
    aligned, outlier, title, number, negation, hedge, quote,
    flagged: !aligned || outlier || !!(title || number || negation || hedge || quote),
    same: source === text,
    paragraphs: input.draft.length,
    changed: aligned ? changed : null,
    distance: editDistance(before, after) / Math.max(1, before.length),
    category: probe ? requireString(probe.category, "probe.category") : null,
    restored, local, recovered: local ? local === "recovered" : null,
    exact: probe ? restored && untouched : null,
    collateral: probe ? !untouched : null,
  }
}

export async function loadResults(file: string) {
  const records = (await readJsonl(file)).map((value) => {
    const record = requireObject(value, "record")
    const task = parseTask(record.task)
    const response = requireObject(record.response, "response")
    if (record.error || record.trial !== 0 || response.taskId !== task.id || typeof response.text !== "string") {
      throw new Error("Failed or mismatched record")
    }
    const metadata = requireObject(response.metadata, "metadata")
    const usage = requireObject(response.usage, "usage")
    const total = (key: string) => {
      const value = usage[key]
      if (typeof value !== "number" || !Number.isFinite(value) || value < 0) throw new Error("Invalid usage")
      return value
    }
    return {
      task, text: response.text, target: requireString(record.targetId, "target"),
      status: typeof metadata.status === "string" ? metadata.status : "unknown",
      input: total("inputTokens"), output: total("outputTokens"), ms: total("latencyMs"),
    }
  })
  if (!records.length || new Set(records.map((r) => r.task.id)).size !== records.length
    || new Set(records.map((r) => r.target)).size !== 1) throw new Error("Expected one target and unique tasks")
  return records
}

type Results = Awaited<ReturnType<typeof loadResults>>

export function matchResults(left: Results, right: Results) {
  const lookup = new Map(right.map((row) => [row.task.id, row]))
  if (!left.length || left.length !== lookup.size || right.length !== lookup.size) throw new Error("Missing comparisons")
  return left.map((a) => {
    const b = lookup.get(a.task.id)
    if (!b || JSON.stringify(a.task) !== JSON.stringify(b.task)) throw new Error("Paired tasks differ")
    return { a, b }
  })
}

export function summarizeResults(records: Results) {
  const rows = records.map((row) => diagnostics(row.task, row.text))
  const probes = rows.filter((r) => r.category)
  const count = (key: keyof typeof rows[number]) => rows.filter((r) => r[key] === true).length
  return {
    target: records[0].target,
    n: rows.length,
    statuses: Object.fromEntries([...new Set(records.map((r) => r.status))].map((s) => [s, records.filter((r) => r.status === s).length])),
    unchanged: count("same"), unaligned: rows.length - count("aligned"), sizeOutliers: count("outlier"),
    flagged: count("flagged"), changedNames: count("title"), changedNumbers: count("number"),
    changedNegation: count("negation"), changedHedges: count("hedge"), changedQuotes: count("quote"),
    alignedParagraphs: rows.reduce((n, row) => n + (row.aligned ? row.paragraphs : 0), 0),
    changedParagraphs: rows.reduce((n, row) => n + (row.changed ?? 0), 0),
    meanWordDistance: rows.reduce((n, r) => n + r.distance, 0) / rows.length,
    probes: probes.length,
    local: Object.fromEntries(["recovered", "retained", "unresolved", "unaligned"].map((key) =>
      [key, probes.filter((row) => row.local === key).length])),
    restored: count("restored"), exact: count("exact"), collateral: count("collateral"),
    categories: [...new Set(probes.map((r) => r.category))].map((category) => {
      const subset = probes.filter((r) => r.category === category)
      return { category, n: subset.length, recovered: subset.filter((r) => r.recovered).length, restored: subset.filter((r) => r.restored).length, exact: subset.filter((r) => r.exact).length }
    }),
    usage: {
      input: records.reduce((n, r) => n + r.input, 0),
      output: records.reduce((n, r) => n + r.output, 0),
      seconds: records.reduce((n, r) => n + r.ms, 0) / 1000,
    },
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const records = await loadResults(requireString(process.argv[2], "records file"))
  console.log(JSON.stringify(summarizeResults(records), null, 2))
}
