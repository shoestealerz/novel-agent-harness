import assert from "node:assert/strict"
import { appendFile, mkdtemp, rm, writeFile } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import test from "node:test"
import { readJsonl, writeJsonl } from "../io.ts"
import { runStudy } from "./baseline-run.ts"
import { readChapter, revisionTasks } from "./tasks.ts"

await test("reuses verified shards and rejects stale tasks or corrupted output", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "translation-run-"))
  t.after(() => rm(dir, { recursive: true, force: true }))
  const input = { out: join(dir, "out"), suite: join(dir, "tasks.jsonl"), strategy: "identity" }
  const tasks = [1, 2, 3, 4, 5, 6].flatMap((chapter) => revisionTasks(readChapter({
    corpus: "ri", chapter, split: "development", english: ["Once.", "Twice."],
  }, "development"), "sample"))
  await writeJsonl(input.suite, tasks)
  const initial = await runStudy(input)
  assert.equal(initial.cells, 6)
  assert.equal((await readJsonl(join(input.out, "records.jsonl"))).length, 6)
  assert.deepEqual(await runStudy(input), initial)
  await writeJsonl(input.suite, tasks.map((item) => ({ ...item, prompt: "Changed" })))
  await assert.rejects(runStudy(input), /configuration/)
  await writeJsonl(input.suite, tasks)
  await appendFile(join(input.out, "batch-00001", "records.jsonl"), " ")
  await assert.rejects(runStudy(input), /digest/)
  await writeJsonl(input.suite, [tasks[0], tasks[0]])
  await assert.rejects(runStudy(input), /distinct/)
  await writeFile(input.suite, "")
  await assert.rejects(runStudy(input), /nonempty/)
})
