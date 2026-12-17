import assert from "node:assert/strict"
import test from "node:test"
import { directMessages, passage } from "./baseline.ts"
import { diagnostics, matchResults, repairState } from "./evaluate.ts"
import { chapterInterval } from "./evaluate-paired.ts"
import { seedTask } from "./evaluate-seeds.ts"
import { packet, verdicts } from "./review.ts"
import { question, vote } from "./review-judge.ts"
import { readChapter, revisionTasks } from "./tasks.ts"

const english = ["Su Yan took three steps.", "He might not see the door."]
const task = revisionTasks(readChapter({ corpus: "ri", chapter: 1, split: "development", english }, "development"), "sample")[0]
const row = { task, target: "control", status: "ok", input: 0, output: 0, ms: 0, text: english.join("\n") }

await test("distinguishes changed anchors from missing paragraphs and formatting", () => {
  const lost = diagnostics(task, "Su Yang took four steps.\nHe could see the door.")
  assert.ok(lost.aligned && lost.title && lost.number && lost.negation && lost.hedge)
  const same = diagnostics(task, row.text)
  assert.ok(same.same && !same.flagged)
  assert.equal(same.distance, 0)
  const bad = diagnostics(task, "one line")
  assert.equal(bad.title, null)
  assert.equal(bad.changed, null)
  assert.ok(!bad.aligned && bad.flagged)
  const punctuation = diagnostics(task, row.text.replace(".", "!"))
  assert.equal(punctuation.distance, 0)
  assert.equal(punctuation.changed, 1)
  assert.equal(punctuation.restored, null)
})

await test("a control and its planted variant differ only in the selected paragraph for the editor", () => {
  const probe = seedTask(task)
  assert.ok(probe)
  assert.deepEqual(seedTask(task), probe)
  assert.equal(probe.id, task.id)
  assert.notEqual(passage(probe).draft[1], english[1])
  assert.equal(passage(probe).draft[0], english[0])
  assert.equal(passage(task).draft[1], english[1])
  assert.ok(!directMessages(probe)[1].content.includes(english[1]))
  assert.equal(diagnostics(probe, row.text).exact, true)
  const noisy = diagnostics(probe, row.text.replace("took", "walked"))
  assert.ok(noisy.restored && noisy.collateral && !noisy.exact)
  assert.equal(diagnostics(probe, passage(probe).draft.join("\n")).restored, false)
  assert.throws(() => seedTask(probe), /already/)
  assert.equal(seedTask({ ...task, context: task.context?.map((item) => ({ ...item, text: "Still." })) }), undefined)
})

await test("paired comparisons reject missing rows, task drift and empty intersections", () => {
  assert.throws(() => matchResults([], []), /Missing/)
  assert.throws(() => matchResults([row], []), /Missing/)
  assert.throws(() => matchResults([row], [{ ...row, task: { ...task, prompt: "changed" } }]), /differ/)
})

await test("bootstrap weights chapters equally and reports no interval from one chapter", () => {
  const cases = [{ chapter: "a", delta: 1 }, { chapter: "b", delta: -1 }, { chapter: "a", delta: 1 }]
  const stats = chapterInterval(cases)
  assert.equal(stats.chapters, 2)
  assert.equal(stats.mean, 0)
  assert.deepEqual(stats, chapterInterval(cases.toReversed()))
  assert.equal(chapterInterval(cases.slice(0, 1)).high, null)
  assert.throws(() => chapterInterval([]), /Empty/)
})

await test("review packets contain both orders with no target, task or private key in the model prompt", () => {
  const rows = matchResults([row], [{ ...row, target: "variant", text: "Different." }])
  const data = packet(rows, "secret", "fluency")
  assert.equal(data.pairs.length, 2)
  assert.equal(data.pairs[0].a, data.pairs[1].b)
  assert.notEqual(data.pairs[0].id, data.pairs[1].id)
  assert.deepEqual(Object.keys(JSON.parse(JSON.stringify(data.pairs[0]))).sort(), ["a", "b", "id"])
  const prompt = JSON.stringify(question(data.pairs[0]))
  assert.ok(!prompt.includes(data.pairs[0].id) && !prompt.includes("secret") && !prompt.includes(task.id))
  assert.throws(() => packet(rows, "seed", "source"), /source/)
  assert.throws(() => packet(matchResults([row], [{ ...row, text: "" }]), "seed", "fluency"), /Incomplete/)
  assert.equal(vote(" A\n"), "a")
  assert.equal(vote("A or B"), "abstain")
})

await test("identical texts are ties and position bias cannot award wins", () => {
  const data = packet(matchResults([row], [row]), "secret", "fluency")
  assert.equal(data.pairs.length, 0)
  assert.equal(verdicts(data.key, []).outcomes.identical, 1)
  const key = [{ ...data.key[0], identical: false }]
  const a = { id: key[0].forward, preference: "a" }
  const b = { id: key[0].reverse, preference: "b" }
  assert.equal(verdicts(key, [a, b]).outcomes.baseline, 1)
  assert.equal(verdicts(key, [a, { ...b, preference: "a" }]).outcomes.disagree, 1)
  assert.equal(verdicts(key, [a, { ...b, preference: "abstain" }]).netPreference.mean, 0)
  assert.throws(() => verdicts(key, [a, a]), /Duplicate/)
  assert.throws(() => verdicts(key, [a]), /missing/)
  assert.throws(() => verdicts(key, [a, { ...b, preference: "c" }]), /Unexpected/)
})

await test("local repairs survive unrelated edits and do not credit a retained duplicate", () => {
  const clean = "I met the porter by the gate."
  const doubled = "I met the the porter by the gate."
  assert.equal(repairState(clean, doubled, doubled), "retained")
  assert.equal(repairState(clean, doubled, "I met the porter at sunrise."), "recovered")
  assert.equal(repairState(clean, doubled, "I waited by the gate."), "unresolved")
  assert.equal(repairState(clean, doubled, undefined), "unaligned")
  assert.equal(repairState("A fox fled.", "An fox fled.", "A fox ran!"), "recovered")
  assert.equal(repairState("They were silent.", "They was silent.", "They was silent!"), "retained")
  assert.equal(repairState("The rain. The rain.", "The the rain. The rain.", "The rain. The rain."), "recovered")
  assert.throws(() => repairState("Silence.", "silence", "Silence."), /word/)
})
