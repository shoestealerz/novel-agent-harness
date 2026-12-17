import assert from "node:assert/strict"
import test from "node:test"
import { compactEdit, polish } from "./polish.ts"
import { readChapter, revisionTasks } from "./tasks.ts"

const lines = ["The doors was shut.", "Where did she go?"]
const seed = revisionTasks(readChapter({ corpus: "ri", chapter: 7, split: "development", english: lines }, "development"), "sample")[0]
const task = { ...seed, contextSpec: { focusRefs: ["p8", "p9"] },
  context: seed.context?.map((item, i) => ({ ...item, ref: "p" + (i + 8) })) }
const initial = { model: "test", maxTokens: 128, complete: true, reason: "stop",
  text: "8 | The doors were shut.\n9 | Where did she go?", usage: { inputTokens: 80, outputTokens: 24 } }

await test("an exact complete numeric sequence works without paying for a second call", async () => {
  const result = await polish(task, initial, () => assert.fail("unexpected retry"))
  assert.equal(result.metadata?.normalized, true)
  assert.equal(result.metadata?.retried, false)
  assert.equal(result.artifacts?.data?.raw, initial.text)
  assert.deepEqual(result.artifacts?.edits, [{ target: "p8", replacement: "The doors were shut." }])
  assert.deepEqual(result.usage, initial.usage)
})

await test("partial, shifted, mixed, ambiguous and source numbering cannot silently rebind", async () => {
  for (const text of [
    "8 | The doors were shut.", "1 | The doors were shut.\n2 | Where did she go?",
    "p8 | The doors were shut.\n9 | Where did she go?", "8 | One\n8 | Two", "c8 | One\nc9 | Two",
  ]) {
    const result = await polish(task, { ...initial, text })
    assert.equal(result.metadata?.status, "invalid")
    assert.equal(result.text, lines.join("\n"))
  }
})

await test("one focused fallback on incomplete output retains both attempts and their cost", async () => {
  const bad = { ...initial, reason: "length", complete: false }
  const result = await polish(task, bad, async () => ({ ...initial, text: "p8 | The doors were shut." }))
  assert.equal(result.metadata?.retried, true)
  assert.equal(result.metadata?.firstStatus, "invalid")
  assert.equal(result.metadata?.status, "edited")
  assert.deepEqual(result.usage, { inputTokens: 160, outputTokens: 48 })
  const withheld = await polish(task, bad, async () => bad)
  assert.equal(withheld.metadata?.status, "invalid")
  assert.equal(withheld.text, lines.join("\n"))
  await assert.rejects(polish(task, bad, async () => ({ ...initial, model: "other" })), /model/)
})

await test("valid no-ops and review vetoes never trigger retries", async () => {
  for (const text of [
    "8 | The doors was shut.\n9 | Where did she go?",
    "8 | The doors was shut.\n9 | Where did he go?",
  ]) {
    const response = await polish(task, { ...initial, text }, () => assert.fail("unexpected retry"))
    assert.equal(response.metadata?.retried, false)
    assert.equal(response.text, lines.join("\n"))
  }
})

await test("compact mode rejects markup and compound replacements while retaining independent fixes", async () => {
  assert.equal(compactEdit("A lamp", "A _lamp"), false)
  assert.equal(compactEdit("A lamp", "A blue silk lamp"), false)
  const response = await polish(task, { ...initial, text: initial.text.replace("she go", "she _go") }, undefined, true)
  assert.equal(response.metadata?.status, "partial")
  assert.equal(response.text, "The doors were shut.\nWhere did she go?")
  assert.deepEqual(response.artifacts?.data?.withheld, ["p9"])
  assert.equal(response.artifacts?.edits?.length, 1)
})
