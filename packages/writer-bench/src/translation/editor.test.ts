import assert from "node:assert/strict"
import test from "node:test"
import { directMessages } from "./baseline.ts"
import { messages, renderRevision, reviewReasons, strategyName } from "./editor.ts"
import { readChapter, revisionTasks } from "./tasks.ts"

const lines = ["Min Xiu had three seals.", "The gates was shut.", "The gates was shut."]
const task = revisionTasks(readChapter({ corpus: "ri", chapter: 1, split: "development", english: lines }, "development"), "full")[0]
const original = lines.join("\n")
const response = {
  model: "synthetic", reason: "stop", maxTokens: 100, complete: true,
  usage: { inputTokens: 60, outputTokens: 31 },
}

await test("replays direct completions at two rejection granularities with the same prompt", () => {
  const text = ["Min Xin had three seals.", "The gates were shut.", lines[2]].join("\n")
  const local = renderRevision(task, "guarded", { ...response, text })
  const all = renderRevision(task, "guarded-window", { ...response, text })
  assert.equal(local.text, [lines[0], "The gates were shut.", lines[2]].join("\n"))
  assert.equal(local.metadata?.status, "partial")
  assert.deepEqual(local.artifacts?.edits, [{ target: "p2", replacement: "The gates were shut." }])
  assert.equal(all.text, original)
  assert.equal(all.metadata?.status, "withheld")
  assert.equal(all.artifacts?.data?.raw, text)
  assert.deepEqual(all.usage, local.usage)
  assert.deepEqual(messages(task, "guarded"), directMessages(task))
  assert.throws(() => strategyName("bad"))
})

await test("resolves sparse changes by ID, including repeated text and out-of-order proposals", () => {
  const text = "p3 | The gates were shut.\np1 | Min Xiu carried three seals."
  const output = renderRevision(task, "sparse-guarded", { ...response, text })
  assert.equal(output.text, "Min Xiu carried three seals.\nThe gates was shut.\nThe gates were shut.")
  assert.equal(output.metadata?.status, "edited")
  assert.deepEqual(output.artifacts?.edits?.map((edit) => edit.target), ["p1", "p3"])
  const unchanged = renderRevision(task, "sparse", { ...response, text: "UNCHANGED" })
  assert.equal(unchanged.metadata?.status, "unchanged")
  assert.equal(unchanged.text, original)
})

await test("an invalid contract withholds the whole batch even alongside a valid first change", () => {
  for (const invalid of ["p2 | Another change", "p7 | Unknown", "p1 | ", "UNCHANGED", "Consider the following"]) {
    const text = "p2 | The gates were shut.\n" + invalid
    const output = renderRevision(task, "sparse", { ...response, text })
    assert.equal(output.text, original)
    assert.equal(output.metadata?.status, "invalid")
    assert.deepEqual(output.artifacts?.edits, [])
  }
  const truncated = renderRevision(task, "sparse", { ...response, text: "p1 | Min Xiu", complete: false, reason: "length" })
  assert.equal(truncated.metadata?.error, "incomplete")
  const merged = renderRevision(task, "guarded", { ...response, text: lines.join(" ") })
  assert.equal(merged.metadata?.error, "alignment")
  assert.equal(merged.text, original)
})

await test("protects identity, modality, quantity, speaker and polarity independently", () => {
  for (const [from, to, issue] of [
    ["Lord Yin", "Lord Yan", "names"], ["might", "did", "modality"], ["four", "five", "quantities"],
    ["her", "his", "speakers"], ["could not", "could", "polarity"], ['"Go."', "Go.", "dialogue"],
  ]) assert.ok(reviewReasons(from, to).includes(issue))
  assert.deepEqual(reviewReasons("The gates was shut.", "The gates were shut."), [])
})

await test("a focused edit or fragment needs no knowledge of the benchmark failure classes", () => {
  const fragment = renderRevision(task, "fragment", { ...response, text: "p2 | gates was | gates were" })
  const focused = renderRevision(task, "focused", { ...response, text: "p2 | The gates were shut." })
  assert.equal(fragment.text, focused.text)
  assert.deepEqual(fragment.artifacts?.edits, [{ target: "p2", replacement: "The gates were shut." }])
  assert.equal(fragment.metadata?.status, "edited")
  assert.deepEqual(messages(task, "focused"), messages(task, "focused-guarded"))
  assert.deepEqual(messages(task, "fragment"), messages(task, "fragment-guarded"))
  const rejected = renderRevision(task, "fragment-guarded", { ...response, text: "p1 | three | two" })
  assert.equal(rejected.metadata?.status, "withheld")
})

await test("fragment edits cannot cascade, expand scope or match ambiguous text", () => {
  const repeat = { ...task, context: task.context?.map((item) => ({ ...item, text: "Bells. Bells. Forever." })) }
  for (const text of [
    "p1 | Bells | Gongs", "p1 | ever | never", "p1 | again | more", "p1 | Forever | ",
    "p1 | Forever | Yesterday | Tomorrow", "p1 | Forever | Then\np1 | Then | Now",
  ]) {
    const output = renderRevision(repeat, "fragment", { ...response, text })
    assert.equal(output.metadata?.status, "invalid")
    assert.deepEqual(output.artifacts?.edits, [])
  }
  const literal = renderRevision(repeat, "fragment", { ...response, text: "p1 | Forever | $&" })
  assert.equal(literal.text.split("\n")[0], "Bells. Bells. $&.")
})

await test("local policy separates a correction from a name change without copying typography", () => {
  const input = revisionTasks(readChapter({ corpus: "ri", chapter: 8, split: "development",
    english: ["Sun Jian took the seals. The gates was still shut -- both of them."],
  }, "development"), "sample")[0]
  const text = "Sun Jin took the seals. The gates were still shut—both of them."
  const output = renderRevision(input, "local", { ...response, text })
  assert.equal(output.text, "Sun Jian took the seals. The gates were still shut -- both of them.")
  assert.equal(output.metadata?.status, "partial")
  assert.equal(output.artifacts?.data?.raw, text)
  assert.deepEqual(messages(input, "local"), directMessages(input))
})

await test("local policy withholds connected edits, protected words and punctuation merges", () => {
  const apply = (before: string, after: string) => {
    const sample = revisionTasks(readChapter({ corpus: "ri", chapter: 9, split: "development",
      english: [before],
    }, "development"), "sample")[0]
    return renderRevision(sample, "local", { ...response, text: after }).text
  }
  const source = "He knew the man had not drawn his blade."
  assert.equal(apply(source, "He knew the man had drawn his blade."), source)
  assert.equal(apply(source, "He saw a stranger had not drawn his blade."), source)
  assert.equal(apply(source, "He knew the man had not drawn her blade."), source)
  assert.equal(apply("The walls of the the temple fell.", "The walls of the temple fell."), "The walls of the temple fell.")
  assert.equal(apply("He knew a man.", "He knew a quiet man."), "He knew a man.")
  assert.equal(apply("He knew a man.", "He knew, a quiet man."), "He knew a man.")
})

await test("source checks only propose literal, locatable evidence with a unique English span", () => {
  const item = revisionTasks(readChapter({
    corpus: "ml", chapter: 1600, split: "development", english: ["She took three steps."], chinese: ["她走了两步。"],
  }, "development"), "full")[0]
  const result = renderRevision(item, "source-check", { ...response, text: "p1 | three | two | 走了两步" })
  assert.equal(result.text, "She took two steps.")
  assert.deepEqual(result.artifacts?.data?.citations, [{ ref: "p1", quote: "走了两步", before: "three", after: "two" }])
  assert.throws(() => messages(task, "source-check"), /Chinese/)
  for (const text of [
    "p1 | three | two | 走了四步", "p1 | three | two | 。", "p1 | four | two | 走了两步",
    "p1 | three | two", "p1 | three | 两 | 两步", "p1 | three | three | 走了两步",
  ]) {
    const invalid = renderRevision(item, "source-check", { ...response, text })
    assert.equal(invalid.metadata?.status, "invalid")
    assert.equal(invalid.artifacts?.data?.citations, undefined)
    assert.equal(invalid.text, "She took three steps.")
  }
})

await test("numbered alternatives require complete coverage and keep source claims reviewable", () => {
  const item = revisionTasks(readChapter({
    corpus: "ml", chapter: 1602, split: "development", english: ["He went east."], chinese: ["他往西去。"],
  }, "development"), "sample")[0]
  assert.match(messages(item, "source-lines")[1].content, /c1 \| 他往西去/)
  const correction = renderRevision(item, "source-lines", { ...response, text: "p1 | c1 | He went west." })
  assert.equal(correction.text, "He went west.")
  assert.deepEqual(correction.artifacts?.data?.citations, [{ ref: "p1", quote: "他往西去。", before: "He went east.", after: "He went west." }])
  assert.throws(() => messages(task, "source-lines"), /Chinese/)
  assert.equal(renderRevision(item, "copyedit", { ...response, text: "UNCHANGED" }).metadata?.status, "invalid")
  assert.deepEqual(messages(item, "copyedit"), messages(item, "copyedit-local"))
})
