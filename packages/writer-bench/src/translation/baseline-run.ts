import { createHash } from "node:crypto"
import { existsSync } from "node:fs"
import { mkdir, mkdtemp, readFile, rename, writeFile } from "node:fs/promises"
import { join } from "node:path"
import { fileURLToPath, pathToFileURL } from "node:url"
import { parseArgs } from "node:util"
import { parseTask, requireObject, requireString, type RunRecord, type Target, type Task } from "../contracts.ts"
import { readJsonl } from "../io.ts"
import { runBenchmark } from "../runner.ts"
import { strategyName } from "./editor.ts"
import { localEndpoint } from "./model.ts"

function digest(input: string) {
  return createHash("sha256").update(input).digest("hex")
}

function targetFor(strategy: string, modelId?: string): Target {
  const editor = strategy !== "identity" && strategy !== "direct"
  if (editor && strategy !== "proofread") strategyName(strategy)
  const entry = strategy === "proofread" ? "proofread.ts" : editor ? "editor.ts" : "baseline.ts"
  const local = strategy !== "identity"
  const baseModel = local ? requireString(modelId, "--model-id with exact model revision") : "identity"
  const env = local ? {
    WRITER_BENCH_BASE_URL: localEndpoint(process.env.WRITER_BENCH_BASE_URL).origin + "/v1",
    WRITER_BENCH_MODEL: requireString(process.env.WRITER_BENCH_MODEL, "WRITER_BENCH_MODEL"),
    WRITER_BENCH_MAX_TOKENS: process.env.WRITER_BENCH_MAX_TOKENS ?? "1024",
  } : undefined
  return {
    id: strategy, baseModel, timeoutMs: strategy === "proofread" ? 380_000 : 200_000, env,
    command: ["{node}", "--experimental-strip-types", fileURLToPath(new URL(entry, import.meta.url)), strategy],
    comparisonKey: JSON.stringify([baseModel, 0, env?.WRITER_BENCH_MAX_TOKENS]),
  }
}

export async function runStudy(input: { suite: string; out: string; strategy: string; modelId?: string }) {
  const target = targetFor(input.strategy, input.modelId)
  const tasks = (await readJsonl(input.suite)).map(parseTask)
  if (!tasks.length || tasks.length !== new Set(tasks.map((task) => task.id)).size) {
    throw new Error("Expected nonempty suite with distinct IDs")
  }
  const files = ["baseline-run.ts", "baseline.ts", "model.ts", "../runner.ts", "../process.ts", "../score.ts"]
  if (target.id !== "identity" && target.id !== "direct") files.push("editor.ts", "editor-local.ts", "editor-complete.ts")
  if (target.id === "proofread") files.push("proofread.ts", "polish.ts")
  const code = await Promise.all(files.map(async (file) => [file, digest(await readFile(new URL(file, import.meta.url), "utf8"))]))
  const size = 5
  const manifest = JSON.stringify({ version: 1, size, suite: digest(JSON.stringify(tasks)), target, code })
  const path = join(input.out, "manifest.json")
  if (!existsSync(input.out)) {
    await mkdir(input.out, { mode: 0o700 })
    await writeFile(path, manifest, { flag: "wx", mode: 0o600 })
  }
  if (await readFile(path, "utf8") !== manifest) throw new Error("Run configuration, code or suite changed")
  const results: RunRecord[] = []
  for (let offset = 0; offset < tasks.length; offset += size) {
    const group = tasks.slice(offset, offset + size)
    const dir = join(input.out, `batch-${String(offset / size).padStart(5, "0")}`)
    if (!existsSync(dir)) {
      const temp = await mkdtemp(join(input.out, "pending-"))
      const run = await runBenchmark({ tasks: group, suiteFiles: [input.suite], out: temp, targets: { systems: [target] }, trials: 1 })
      const raw = await readFile(join(temp, "records.jsonl"), "utf8")
      await writeFile(join(temp, "sha256"), digest(raw))
      if (run.records.some((record) => record.error)) {
        throw new Error(`Batch at offset ${offset} failed. Failed records retained in ${temp}`)
      }
      await rename(temp, dir)
      console.log(JSON.stringify({ at: new Date().toISOString(), target: target.id, end: offset + group.length, total: tasks.length }))
    }
    const raw = await readFile(join(dir, "records.jsonl"), "utf8")
    if (digest(raw) !== await readFile(join(dir, "sha256"), "utf8")) throw new Error("Batch digest changed")
    const records = raw.trim().split("\n").map((line): unknown => JSON.parse(line))
    validateBatch(records, group, target.id)
    results.push(...records)
  }
  const summary = results.map((record) => JSON.stringify(record)).join("\n") + "\n"
  const output = join(input.out, "records.jsonl")
  if (!existsSync(output)) await writeFile(output, summary, { flag: "wx", mode: 0o600 })
  if (await readFile(output, "utf8") !== summary) throw new Error("Merged records changed")
  return { cells: results.length, sha256: digest(summary) }
}

function validateBatch(records: unknown[], tasks: Task[], target: string): asserts records is RunRecord[] {
  if (records.length !== tasks.length || records.some((item, index) => {
    const record = requireObject(item, "record")
    const response = requireObject(record.response, "response")
    return record.error || record.trial !== 0 || record.targetId !== target || response.taskId !== tasks[index].id
      || JSON.stringify(record.task) !== JSON.stringify(tasks[index])
  })) throw new Error("Batch membership mismatch")
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { values } = parseArgs({ options: {
    suite: { type: "string" }, out: { type: "string" }, strategy: { type: "string" }, "model-id": { type: "string" },
  } })
  console.log(JSON.stringify(await runStudy({
    suite: requireString(values.suite, "--suite"),
    out: requireString(values.out, "--out"),
    strategy: requireString(values.strategy, "--strategy"),
    modelId: values["model-id"],
  })))
}
