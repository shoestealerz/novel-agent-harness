import assert from "node:assert/strict"
import test from "node:test"
import { polish } from "./polish.ts"
import { proofreadResult, reviewRisk } from "./proofread.ts"
import { readChapter, revisionTasks } from "./tasks.ts"

await test("distinguish chronology and ungrounded word changes from local grammar", () => {
  assert.equal(reviewRisk("A western gate.", "A western of gate."), "insertion")
  assert.equal(reviewRisk("The risk was real.", "The risk is real."), "tense")
  assert.equal(reviewRisk("His arm shaking.", "His arm shook."), undefined)
  assert.equal(reviewRisk("His arm trembling.", "His arm trembled."), "participle")
  assert.equal(reviewRisk("Out of the river.", "Out of river."), "deletion")
  assert.equal(reviewRisk("Out of the the river.", "Out of the river."), undefined)
  assert.equal(reviewRisk("They was hungry.", "They were hungry."), undefined)
  assert.equal(reviewRisk("The palace burned.", "The X burned."), "single-letter")
})

await test("retain the withheld proposal and scope only permitted edits to the reading copy", async () => {
  const task = revisionTasks(readChapter({
    corpus: "ri", chapter: 1, split: "development", english: ["They was hungry.", "The doors were closed."],
  }, "development"), "sample")[0]
  const result = await polish(task, {
    model: "test", maxTokens: 100, complete: true, reason: "stop", usage: { inputTokens: 22, outputTokens: 15 },
    text: "1 | They were hungry.\n2 | The doors are closed.",
  }, undefined, true)
  const revised = proofreadResult(task, result)
  assert.equal(revised.text, "They were hungry.\nThe doors were closed.")
  assert.deepEqual(revised.artifacts?.data?.queue, [{ ref: "p2", reason: "tense", proposed: "The doors are closed." }])
  assert.equal(revised.artifacts?.edits?.length, 1)
  assert.equal(revised.metadata?.status, "partial")
  assert.deepEqual(result.usage, revised.usage)
  assert.throws(() => proofreadResult(task, { ...result, taskId: "wrong" }), /matching/)
  assert.throws(() => proofreadResult(task, { ...result, text: "" }), /Unaligned/)
})
