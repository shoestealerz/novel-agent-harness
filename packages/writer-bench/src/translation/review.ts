import { createHash } from "node:crypto"
import { mkdir, writeFile } from "node:fs/promises"
import { join } from "node:path"
import { pathToFileURL } from "node:url"
import { requireObject, requireString } from "../contracts.ts"
import { readJson, readJsonl } from "../io.ts"
import { passage } from "./baseline.ts"
import { chapterInterval, chapterKey, pairedFiles } from "./evaluate-paired.ts"

export type Pair = { id: string; a: string; b: string; evidence?: string }
type ReviewKey = { chapter: string; task: string; forward: string; reverse: string; identical: boolean }

function hash(value: string) {
  return createHash("sha256").update(value).digest("hex")
}

export function packet(rows: Awaited<ReturnType<typeof pairedFiles>>, seed: string, mode: string, limit?: number) {
  if (!["fluency", "source"].includes(mode)) throw new Error("Choose fluency or source")
  if (limit !== undefined && (!Number.isSafeInteger(limit) || limit < 1)) throw new Error("Invalid review limit")
  if (!rows.length || !seed) throw new Error("Missing pairs or shuffle seed")
  const pairs: Pair[] = []
  const selected = rows.map((row) => ({ ...row, order: hash(seed + "/selection/" + row.a.task.id) }))
    .sort((a, b) => a.order.localeCompare(b.order)).slice(0, limit)
  const key = selected.map(({ a, b, order }) => {
    const evidence = mode === "source" ? requireString(passage(a.task).source, "source") : undefined
    const forward = hash(order + "/forward").slice(0, 24)
    const reverse = hash(order + "/reverse").slice(0, 24)
    if (!a.text.trim() || !b.text.trim()) throw new Error("Incomplete output cannot be rated as prose")
    const identical = a.text === b.text
    if (!identical) {
      pairs.push({ id: forward, a: a.text, b: b.text, evidence })
      pairs.push({ id: reverse, a: b.text, b: a.text, evidence })
    }
    return { chapter: chapterKey(a.task), task: a.task.id, forward, reverse, identical }
  })
  return { key, pairs: pairs.sort((a, b) => a.id.localeCompare(b.id)) }
}

export function verdicts(key: ReviewKey[], votes: unknown[]) {
  const lookup = new Map(votes.map((item) => {
    const row = requireObject(item, "vote")
    const preference = requireString(row.preference, "preference")
    if (!["a", "b", "tie", "abstain"].includes(preference)) throw new Error("Unexpected preference")
    return [requireString(row.id, "id"), preference]
  }))
  const ids = key.filter((k) => !k.identical).flatMap((k) => [k.forward, k.reverse])
  if (!key.length || new Set(key.map((row) => row.task)).size !== key.length
    || lookup.size !== votes.length || new Set(ids).size !== ids.length || ids.length !== lookup.size
    || ids.some((id) => !lookup.has(id))) throw new Error("Duplicate, missing or extra votes or tasks")
  const results = key.map((row) => {
    if (row.identical) return { chapter: row.chapter, result: "identical", delta: 0 }
    const forward = lookup.get(row.forward)
    const reverse = lookup.get(row.reverse)
    if (forward === "abstain" || reverse === "abstain") return { chapter: row.chapter, result: "abstain", delta: 0 }
    if (forward === "tie" && reverse === "tie") return { chapter: row.chapter, result: "tie", delta: 0 }
    if (forward === "a" && reverse === "b") return { chapter: row.chapter, result: "baseline", delta: -1 }
    if (forward === "b" && reverse === "a") return { chapter: row.chapter, result: "candidate", delta: 1 }
    return { chapter: row.chapter, result: "disagree", delta: 0 }
  })
  return {
    n: results.length,
    votes: votes.length,
    firstPosition: [...lookup.values()].filter((x) => x === "a").length,
    secondPosition: [...lookup.values()].filter((x) => x === "b").length,
    outcomes: Object.fromEntries(["baseline", "candidate", "identical", "tie", "disagree", "abstain"]
      .map((name) => [name, results.filter((r) => r.result === name).length])),
    netPreference: chapterInterval(results),
  }
}

function keyRow(value: unknown): ReviewKey {
  const row = requireObject(value, "key")
  if (typeof row.identical !== "boolean") throw new Error("Invalid identity status")
  return {
    chapter: requireString(row.chapter, "chapter"), task: requireString(row.task, "task"),
    forward: requireString(row.forward, "forward"), reverse: requireString(row.reverse, "reverse"), identical: row.identical,
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [, , command, left, right, out, mode, seed, limit] = process.argv
  if (command === "prepare") {
    const data = packet(await pairedFiles(left, right), seed, mode, limit === undefined ? undefined : Number(limit))
    await mkdir(out, { mode: 0o700 })
    await Promise.all([
      writeFile(join(out, "pairs.jsonl"), data.pairs.map((p) => JSON.stringify(p)).join("\n") + "\n", { mode: 0o600, flag: "wx" }),
      writeFile(join(out, "key.json"), JSON.stringify(data.key), { mode: 0o600, flag: "wx" }),
    ])
    console.log(JSON.stringify({ sample: data.key.length, presentations: data.pairs.length }))
  } else if (command === "score") {
    const [keys, votes] = await Promise.all([readJson(left), readJsonl(right)])
    if (!Array.isArray(keys)) throw new Error("Expected review key array")
    console.log(JSON.stringify(verdicts(keys.map(keyRow), votes), null, 2))
  } else throw new Error("Expected prepare or score")
}
