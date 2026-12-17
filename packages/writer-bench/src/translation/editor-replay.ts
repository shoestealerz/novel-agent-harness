import { createHash } from "node:crypto"
import { mkdir, readFile, writeFile } from "node:fs/promises"
import { dirname, join } from "node:path"
import { pathToFileURL } from "node:url"
import { parseTask, requireObject, requireString } from "../contracts.ts"
import { readJson, readJsonl } from "../io.ts"
import { scoreResponse } from "../score.ts"
import { generationFor, renderRevision, strategyName } from "./editor.ts"
import { loadResults } from "./evaluate.ts"

function hash(input: string) {
  return createHash("sha256").update(input).digest("hex")
}

// Hold the model's reply and its cost fixed while changing only acceptance policy.
export async function replay(input: string, out: string, name: string) {
  const strategy = strategyName(name)
  const [manifest, rows, raw, editor, local, complete, self] = await Promise.all([
    readJson(join(dirname(input), "manifest.json")), loadResults(input), readJsonl(input),
    readFile(new URL("editor.ts", import.meta.url), "utf8"), readFile(new URL("editor-local.ts", import.meta.url), "utf8"), readFile(new URL("editor-complete.ts", import.meta.url), "utf8"), readFile(new URL(import.meta.url), "utf8"),
  ])
  const parent = requireObject(manifest, "parent manifest")
  const target = requireObject(parent.target, "parent target")
  const from = generationFor(strategy)
  if (strategy === from || target.id !== from || rows[0].target !== from) throw new Error("Incompatible source strategy")
  if (parent.suite !== hash(JSON.stringify(rows.map((r) => r.task)))) throw new Error("Suite digest mismatch")
  const records = raw.map((value, index) => {
    const record = requireObject(value, "record")
    const task = parseTask(record.task)
    const result = requireObject(record.response, "response")
    const data = requireObject(requireObject(result.artifacts, "artifacts").data, "data")
    const meta = requireObject(result.metadata, "response metadata")
    if (typeof data.raw !== "string" || typeof meta.maxTokens !== "number" || meta.strategy !== from) {
      throw new Error("Raw output or model metadata missing")
    }
    const row = rows[index]
    const response = renderRevision(task, strategy, {
      text: data.raw, reason: requireString(meta.reason, "reason"),
      complete: meta.reason === "stop" && meta.status !== "incomplete" && !!data.raw.trim(),
      model: requireString(meta.model, "model"), maxTokens: meta.maxTokens,
      usage: { inputTokens: row.input, outputTokens: row.output },
    })
    response.usage = { ...response.usage, latencyMs: row.ms }
    return { task, targetId: strategy, trial: 0, response, ...scoreResponse(task, response) }
  })
  const provenance = {
    version: 1, suite: parent.suite,
    target: { id: strategy, comparisonKey: target.comparisonKey, baseModel: target.baseModel },
    replay: { from, input: hash(JSON.stringify(raw)), editor: hash(editor), local: hash(local), complete: hash(complete), replay: hash(self) },
  }
  await mkdir(out, { mode: 0o700 })
  await writeFile(join(out, "manifest.json"), JSON.stringify(provenance), { flag: "wx", mode: 0o600 })
  await writeFile(join(out, "records.jsonl"), records.map((r) => JSON.stringify(r)).join("\n") + "\n", { flag: "wx", mode: 0o600 })
  return records.length
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [, , input, out, name] = process.argv
  if (!input || !out || !name) throw new Error("Expected RECORDS NEW_DIR STRATEGY")
  console.log(JSON.stringify({ cells: await replay(input, out, name) }))
}
