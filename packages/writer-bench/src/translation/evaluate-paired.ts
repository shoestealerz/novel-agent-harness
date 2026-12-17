import { createHash } from "node:crypto"
import { readFile } from "node:fs/promises"
import { dirname, join } from "node:path"
import { pathToFileURL } from "node:url"
import { requireObject, requireString } from "../contracts.ts"
import { diagnostics, loadResults, matchResults, summarizeResults } from "./evaluate.ts"

// Give each chapter equal weight even when one contains many more windows.
export function chapterInterval(samples: { chapter: string; delta: number }[]) {
  if (!samples.length) throw new Error("Empty comparison")
  const groups = new Map<string, { sum: number; count: number }>()
  for (const row of samples) {
    if (!Number.isFinite(row.delta)) throw new Error("Invalid paired difference")
    const group = groups.get(row.chapter) ?? { sum: 0, count: 0 }
    groups.set(row.chapter, { sum: group.sum + row.delta, count: group.count + 1 })
  }
  const means = [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([, g]) => g.sum / g.count)
  const mean = means.reduce((sum, value) => sum + value, 0) / means.length
  if (means.length === 1) return { chapters: 1, mean, low: null, high: null }
  let state = 0x761f6a23
  const bootstrap = Array.from({ length: 5000 }, () => {
    let sum = 0
    for (let i = 0; i < means.length; i++) {
      state = (Math.imul(1664525, state) + 1013904223) >>> 0
      sum += means[Math.floor(state / 4294967296 * means.length)]
    }
    return sum / means.length
  }).sort((a, b) => a - b)
  return { chapters: means.length, mean, low: bootstrap[124], high: bootstrap[4874] }
}

async function manifest(file: string) {
  const value = requireObject(JSON.parse(await readFile(join(dirname(file), "manifest.json"), "utf8")), "manifest")
  const target = requireObject(value.target, "target")
  return {
    suite: requireString(value.suite, "suite"),
    target: requireString(target.id, "target.id"),
    key: requireString(target.comparisonKey, "comparisonKey"),
  }
}

export async function pairedFiles(left: string, right: string) {
  const [a, b, ma, mb] = await Promise.all([loadResults(left), loadResults(right), manifest(left), manifest(right)])
  const sha = createHash("sha256").update(JSON.stringify(a.map((row) => row.task))).digest("hex")
  if (sha !== ma.suite || ma.suite !== mb.suite || ma.target !== a[0].target || mb.target !== b[0].target) throw new Error("Run manifest mismatch")
  if (ma.key !== mb.key && ma.target !== "identity" && mb.target !== "identity") throw new Error("Different model or decoding")
  return matchResults(a, b)
}

export function chapterKey(task: { metadata?: Record<string, unknown> }) {
  const corpus = requireString(task.metadata?.corpus, "corpus")
  const chapter = task.metadata?.chapter
  if (typeof chapter !== "number" || !Number.isSafeInteger(chapter)) throw new Error("Missing chapter")
  return corpus + "-" + chapter
}

export function pairedAnalysis(pairs: ReturnType<typeof matchResults>) {
  const cells = pairs.map(({ a, b }) => ({
    chapter: chapterKey(a.task),
    a: diagnostics(a.task, a.text),
    b: diagnostics(b.task, b.text),
  }))
  function measure(key: "recovered" | "restored" | "exact" | "same" | "flagged" | "collateral") {
    const available = cells.filter((row) => row.a[key] !== null && row.b[key] !== null)
    if (!available.length) return null
    const rows = available.map((row) => ({ chapter: row.chapter, delta: Number(row.b[key]) - Number(row.a[key]) }))
    return {
      n: available.length,
      plus: rows.filter((row) => row.delta > 0).length,
      minus: rows.filter((row) => row.delta < 0).length,
      ...chapterInterval(rows),
    }
  }
  return {
    baseline: summarizeResults(pairs.map((pair) => pair.a)),
    candidate: summarizeResults(pairs.map((pair) => pair.b)),
    candidateMinusBaseline: {
      recovered: measure("recovered"), exact: measure("exact"), restored: measure("restored"), collateral: measure("collateral"),
      unchanged: measure("same"), flagged: measure("flagged"),
    },
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const pairs = await pairedFiles(process.argv[2], process.argv[3])
  console.log(JSON.stringify(pairedAnalysis(pairs), null, 2))
}
