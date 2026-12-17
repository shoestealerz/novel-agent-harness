import { createHash } from "node:crypto"
import { mkdir, readFile, writeFile } from "node:fs/promises"
import { dirname, join } from "node:path"
import { pathToFileURL } from "node:url"
import { requireObject, requireString } from "../contracts.ts"
import { readJson, readJsonl } from "../io.ts"
import { scoreResponse } from "../score.ts"
import { pairedFiles } from "./evaluate-paired.ts"
import { polish } from "./polish.ts"

function attempt(value: unknown) {
  const response = requireObject(requireObject(value, "record").response, "response")
  const metadata = requireObject(response.metadata, "metadata")
  const usage = requireObject(response.usage, "usage")
  const data = requireObject(requireObject(response.artifacts, "artifacts").data, "raw attempt")
  const reason = requireString(metadata.reason, "reason")
  if (typeof data.raw !== "string" || typeof metadata.maxTokens !== "number"
    || typeof usage.inputTokens !== "number" || typeof usage.outputTokens !== "number") throw new Error("Missing attempt details")
  return {
    text: data.raw, reason, complete: reason === "stop" && !!data.raw.trim(), maxTokens: metadata.maxTokens,
    model: requireString(metadata.model, "model"), usage: { inputTokens: usage.inputTokens, outputTokens: usage.outputTokens },
  }
}

function byID(rows: unknown[]) {
  return new Map(rows.map((row) => {
    const task = requireObject(requireObject(row, "record").task, "task")
    return [requireString(task.id, "task ID"), attempt(row)]
  }))
}

function digest(value: unknown) {
  return createHash("sha256").update(JSON.stringify(value)).digest("hex")
}

export async function replayPolish(first: string, second: string, out: string, strategy: string) {
  if (!["numbered", "polish", "compact"].includes(strategy)) throw new Error("Expected numbered, polish or compact")
  const [pairs, originals, retries, parent, code] = await Promise.all([
    pairedFiles(first, second), readJsonl(first), readJsonl(second), readJson(join(dirname(first), "manifest.json")),
    Promise.all(["polish.ts", "polish-replay.ts", "editor.ts", "editor-complete.ts"].map(async (file) =>
      [file, digest(await readFile(new URL(file, import.meta.url), "utf8"))])),
  ])
  if (pairs[0].a.target !== "copyedit" || pairs[0].b.target !== "focused") throw new Error("Wrong primary or retry strategy")
  const primary = byID(originals)
  const secondary = byID(retries)
  const records = await Promise.all(pairs.map(async ({ a, b }) => {
    const task = a.task
    const fallback = strategy !== "numbered" ? () => Promise.resolve(secondary.get(task.id)!) : undefined
    const response = await polish(task, primary.get(task.id)!, fallback, strategy === "compact")
    response.usage = { ...response.usage, latencyMs: a.ms + (response.metadata?.retried ? b.ms : 0) }
    return { task, targetId: strategy, trial: 0, response, ...scoreResponse(task, response) }
  }))
  const original = requireObject(parent, "manifest")
  const target = requireObject(original.target, "target")
  const manifest = {
    version: 1, suite: original.suite, target: { id: strategy, comparisonKey: target.comparisonKey, baseModel: target.baseModel },
    replay: { primary: digest(originals), fallback: strategy !== "numbered" ? digest(retries) : undefined, code },
  }
  await mkdir(out, { mode: 0o700 })
  await writeFile(join(out, "manifest.json"), JSON.stringify(manifest), { flag: "wx", mode: 0o600 })
  await writeFile(join(out, "records.jsonl"), records.map((r) => JSON.stringify(r)).join("\n") + "\n", { flag: "wx", mode: 0o600 })
  return {
    cells: records.length,
    normalized: records.filter((r) => r.response.metadata?.normalized).length,
    retried: records.filter((r) => r.response.metadata?.retried).length,
    invalid: records.filter((r) => r.response.metadata?.status === "invalid").length,
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [, , first, second, out, strategy] = process.argv
  if (!first || !second || !out || !strategy) throw new Error("Expected COPYEDIT FOCUSED NEW_DIR STRATEGY")
  console.log(JSON.stringify(await replayPolish(first, second, out, strategy)))
}
