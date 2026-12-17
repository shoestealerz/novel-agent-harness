import { execFile } from "node:child_process"
import { createHash } from "node:crypto"
import { existsSync } from "node:fs"
import { mkdir, readFile, realpath, writeFile } from "node:fs/promises"
import { dirname, join, resolve } from "node:path"
import { fileURLToPath, pathToFileURL } from "node:url"
import { parseArgs, promisify } from "node:util"
import { requireString, type Task } from "../contracts.ts"
import { runStudy } from "./baseline-run.ts"
import { loadResults } from "./evaluate.ts"
import { localEndpoint } from "./model.ts"
import { editBrief, windows } from "./tasks.ts"

const help = [
  "Prepare a separate English proofreading proposal. Run from packages/writer-bench.",
  "bun run revise --input CHAPTER.txt --out NEW_DIRECTORY --model-id REVISION [--source CHINESE.txt] [--style] [--no-reader]",
  "Provide WRITER_BENCH_BASE_URL (loopback) and WRITER_BENCH_MODEL in the environment.",
  "Each nonblank line is one paragraph. Keep outputs outside Git. No source file will be overwritten.",
].join("\n")

export function chapterView(raw: string) {
  if (raw.includes("\0")) throw new Error("Expected UTF-8 text without NUL bytes")
  const parts = raw.split(/(\r\n|\n|\r)/)
  const draft = parts.map((line) => line.trim()).filter(Boolean)
  if (!draft.length) throw new Error("No chapter text found")
  return {
    draft,
    render(lines: string[]) {
      if (lines.length !== draft.length || lines.some((line) => !line.trim() || /[\r\n\0]/.test(line))) {
        throw new Error("Reading copy failed paragraph checks")
      }
      let index = 0
      return parts.map((line) => {
        const text = line.trim()
        if (!text) return line
        const start = line.indexOf(text)
        return line.slice(0, start) + lines[index++] + line.slice(start + text.length)
      }).join("")
    },
  }
}

export function chapterTasks(english: string[], source?: string): Task[] {
  const chunks = windows(english)
  const evidence = source ? [{ ref: "source-zh", kind: "story_state" as const, text: source }] : []
  return chunks.map((chunk, index) => {
    const focus = english.slice(chunk.start, chunk.end).map((text, offset) => ({
      ref: "p" + (chunk.start + offset + 1), text, kind: "manuscript" as const,
    }))
    return {
      id: "chapter-p" + (chunk.start + 1) + "-" + chunk.end,
      suite: "private-revision", suiteVersion: "1", source: "private-text", job: "revise", language: "en",
      authority: "propose", prompt: editBrief, context: [...evidence, ...focus],
      contextSpec: { focusRefs: focus.map((p) => p.ref), dependencyRefs: evidence.map((p) => p.ref) },
      metadata: { corpus: "Manuscript", split: "private", chapter: 1, index, chunks: chunks.length, coverage: "full" },
    }
  })
}

async function utf8(file: string) {
  return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await readFile(file))
}

export async function outputDirectory(value: string) {
  const dir = resolve(value)
  let parent = await realpath(dirname(dir))
  while (true) {
    if (existsSync(join(parent, ".git"))) throw new Error("Use a private output directory outside Git")
    if (dirname(parent) === parent) break
    parent = dirname(parent)
  }
  await mkdir(dir, { mode: 0o700 })
  return dir
}

export async function revise(input: { input: string; out: string; model: string; source?: string; style?: boolean; reader: boolean }) {
  localEndpoint(process.env.WRITER_BENCH_BASE_URL)
  requireString(process.env.WRITER_BENCH_MODEL, "WRITER_BENCH_MODEL")
  const [raw, chinese] = await Promise.all([utf8(input.input), input.source ? utf8(input.source) : undefined])
  const view = chapterView(raw)
  const source = chinese === undefined ? undefined : chapterView(chinese).draft.join("\n")
  if (source && !/\p{Script=Han}/u.test(source)) throw new Error("Expected an aligned Chinese source")
  const tasks = chapterTasks(view.draft, source)
  const out = await outputDirectory(input.out)
  const suite = join(out, "tasks.jsonl")
  await writeFile(suite, tasks.map((task) => JSON.stringify(task)).join("\n") + "\n", { flag: "wx", mode: 0o600 })
  const run = (strategy: string) => runStudy({ suite, out: join(out, strategy), modelId: input.model, strategy })
  const records = (strategy: string) => join(out, strategy, "records.jsonl")
  const receipt = await run("proofread")
  const results = await loadResults(records("proofread"))
  if (tasks.length !== results.length || results.some((r, i) => JSON.stringify(r.task) !== JSON.stringify(tasks[i]))) {
    throw new Error("Chapter coverage mismatch")
  }
  const proposed = view.render(results.flatMap((result) => result.text.split("\n")))
  const lines = chapterView(proposed).draft
  const changes = lines.flatMap((line, i) => line === view.draft[i] ? [] : ["p" + (i + 1)])
  const summary = {
    inputSha256: createHash("sha256").update(raw).digest("hex"),
    proposalSha256: createHash("sha256").update(proposed).digest("hex"),
    paragraphs: lines.length, changedParagraphs: changes, windows: results.length,
    invalid: results.filter((r) => r.status === "invalid").length,
    review: results.filter((r) => ["partial", "withheld"].includes(r.status)).length,
    proofread: receipt,
  }
  await Promise.all([
    writeFile(join(out, "proposal.txt"), proposed, { flag: "wx", mode: 0o600 }),
    writeFile(join(out, "summary.json"), JSON.stringify(summary, null, 2) + "\n", { flag: "wx", mode: 0o600 }),
  ])
  if (input.style) await run("sparse-guarded")
  if (input.reader) {
    await run("identity")
    const targets = input.style ? ["identity", "sparse-guarded", "proofread"] : ["identity", "proofread"]
    await promisify(execFile)(process.env.PYTHON ?? "python3", [
      "-B", fileURLToPath(new URL("../../experiments/translation-improvement/reader/reader.py", import.meta.url)),
      ...targets.map(records), "--out", join(out, "review.html"),
    ])
  }
  return { out, ...summary }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { values } = parseArgs({ options: {
    input: { type: "string" }, out: { type: "string" }, "model-id": { type: "string" },
    source: { type: "string" }, style: { type: "boolean" }, "no-reader": { type: "boolean" }, help: { type: "boolean" },
  } })
  if (values.help) console.log(help)
  else console.log(JSON.stringify(await revise({
    input: requireString(values.input, "--input"), out: requireString(values.out, "--out"),
    model: requireString(values["model-id"], "--model-id"), source: values.source, style: values.style, reader: !values["no-reader"],
  })))
}
