import assert from "node:assert/strict"
import test from "node:test"
import { question, vote } from "./review-judge.ts"

await test("diagnostic judge variants never embed a hidden ID or request bilingual claims", () => {
  const pair = { a: "A bird sang.", b: "A bird did sing.", id: "hidden-key" }
  for (const method of ["contrast", "evidence"]) {
    const prompt = JSON.stringify(question(pair, method))
    assert.ok(prompt.includes(pair.a) && prompt.includes(pair.b) && !prompt.includes(pair.id))
    assert.throws(() => question({ ...pair, evidence: "鸟啼。" }, method), /Fluency-only/)
  }
  assert.throws(() => question(pair, "other"), /Unknown/)
  assert.equal(vote("A is more direct.\nA", "evidence"), "a")
  assert.equal(vote("A is more direct.\nA", "contrast"), "abstain")
  assert.equal(vote("B because", "evidence"), "abstain")
})
