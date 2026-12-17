import assert from "node:assert/strict"
import { mkdtemp, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import test from "node:test"
import { runBenchmark } from "../runner.ts"
import { scoreResponse } from "../score.ts"
import { baseline, directMessages, passage } from "./baseline.ts"
import { completionResult, localEndpoint } from "./model.ts"
import { readChapter, revisionTasks, windows } from "./tasks.ts"

const row = { corpus: "ri", chapter: 1, split: "development", english: ["A bell rang.", "Once.", "Then once more."] }
const task = revisionTasks(readChapter(row, "development"), "sample")[0]

await test("validates the split and source track before creating tasks", () => {
  for (const [split, start, end] of [["development", 1, 490], ["validation", 491, 560], ["sealed", 561, 700]] as const) {
    for (const chapter of [start, end]) assert.equal(readChapter({ ...row, split, chapter }, split).chapter, chapter)
    for (const chapter of [start - 1, end + 1, start + 0.5]) {
      assert.throws(() => readChapter({ ...row, split, chapter }, split), /outside/)
    }
  }
  assert.throws(() => readChapter(row, "validation"), /outside/)
  assert.throws(() => readChapter({ ...row, chinese: ["甲"] }, "development"), /English-only/)
  const breaks = readChapter({ ...row, english: ["a\nb"] }, "development")
  assert.deepEqual(passage(revisionTasks(breaks, "full")[0]).draft, ["a b"])
  assert.deepEqual(breaks.english, ["a\nb"])
  assert.throws(() => readChapter({ ...row, corpus: "ml", chapter: 1595 }, "development"), /nonempty/)
})

await test("whole-chapter tasks reconstruct every paragraph exactly once, including long paragraphs", () => {
  const chapter = readChapter({ ...row, english: [...row.english, "The mountain shifted in its sleep.", "Stillness."] }, "development")
  const tasks = revisionTasks(chapter, "full", 4)
  assert.deepEqual(tasks.flatMap((item) => passage(item).draft), chapter.english)
  assert.deepEqual(tasks.flatMap((item) => passage(item).refs), ["p1", "p2", "p3", "p4", "p5"])
  const sample = revisionTasks(chapter, "sample", 4)
  assert.equal(sample.length, 1)
  assert.ok(tasks.some((item) => item.id === sample[0].id))
  assert.deepEqual(sample, revisionTasks(chapter, "sample", 4))
  assert.deepEqual(windows(["one two three four", "five six seven eight", "nine"], 8), [{ start: 0, end: 3, words: 9 }])
  assert.throws(() => windows(row.english, 0), /budget/)
})

await test("the Chinese evidence stays separate when paragraphs are merged and metadata stays private", () => {
  const source = { ...row, corpus: "ml", chapter: 1595, chinese: ["钟响了一声。", "又一声。"] }
  const item = revisionTasks(readChapter(source, "development"), "full")[0]
  item.metadata = { secret: "DO_NOT_FORWARD" }
  assert.equal(passage(item).source, source.chinese.join("\n"))
  assert.deepEqual(passage(item).draft, row.english)
  const prompt = directMessages(item)[1].content
  assert.ok(prompt.includes(source.chinese.join("\n")))
  assert.ok(prompt.endsWith(row.english.join("\n")))
  assert.ok(!prompt.includes("DO_NOT_FORWARD"))
  assert.throws(() => passage({ ...item, contextSpec: { focusRefs: ["source-zh"] } }), /manuscript/)
  assert.throws(() => passage({ ...item, contextSpec: { focusRefs: ["p1", "p1"] } }), /duplicate/)
  assert.throws(() => passage({ ...item, authority: "read" }), /proposal-only/)
})

await test("identity runs offline through the real bench without changing a line", async (t) => {
  const out = await mkdtemp(join(tmpdir(), "translation-bench-"))
  t.after(() => rm(out, { recursive: true, force: true }))
  const command = ["{node}", "--experimental-strip-types", "src/translation/baseline.ts", "identity"]
  const run = await runBenchmark({
    tasks: [task], suiteFiles: ["test"], targets: { systems: [{ id: "identity", command }] }, trials: 1, out,
  })
  const record = run.records[0]
  assert.equal(record.error, undefined)
  assert.equal(record.response?.text, row.english.join("\n"))
  assert.equal(record.score, 1)
  const missing = scoreResponse(task, { ...record.response, text: row.english.slice(1).join("\n") })
  assert.deepEqual(missing.safetyFailures, ["paragraphs"])
  await assert.rejects(baseline(task, "typo"), /Choose/)
})

await test("private editor rejects hosted, credentialed and malformed endpoints", () => {
  for (const url of [undefined, "https://example.org/v1", "http://example.org/v1", "http://a@127.0.0.1/v1", "http://127.0.0.1/v1?x=1"]) {
    assert.throws(() => localEndpoint(url))
  }
  assert.equal(localEndpoint("http://127.0.0.1:8000/v1/").href, "http://127.0.0.1:8000/v1/chat/completions")
})

await test("a token limit, empty completion or missing usage cannot silently pass", () => {
  const usage = { prompt_tokens: 21, completion_tokens: 8 }
  const choice = { message: { content: "A bell rang." }, finish_reason: "stop" }
  assert.ok(completionResult({ choices: [choice], usage }).complete)
  assert.ok(!completionResult({ choices: [{ ...choice, finish_reason: "length" }], usage }).complete)
  assert.ok(!completionResult({ choices: [{ ...choice, message: { content: " " } }], usage }).complete)
  assert.throws(() => completionResult({ choices: [choice] }), /usage/)
  assert.throws(() => completionResult({ choices: [choice], usage: { ...usage, completion_tokens: -1 } }), /token count/)
})
