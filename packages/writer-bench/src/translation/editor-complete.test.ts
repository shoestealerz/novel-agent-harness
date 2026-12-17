import assert from "node:assert/strict"
import test from "node:test"
import { completeProposal } from "./editor-complete.ts"

const input = { draft: ["The gate was shut.", "They took two steps."], refs: ["p6", "p7"], source: "大门已闭。\n二人举步。\n走了三步。" }

await test("copyedit requires every paragraph in order, including unchanged ones", () => {
  const good = ["p6 | The gate was shut.", "p7 | They took two steps."]
  assert.deepEqual(completeProposal(input, good, "copyedit").proposed, input.draft)
  for (const invalid of [good.toReversed(), [good[0]], [good[0], good[0]], ["p6 | UNCHANGED", good[1]], ["p6 | extra | field", good[1]]]) {
    assert.ok(completeProposal(input, invalid, "copyedit").error)
  }
})

await test("source line citations resolve to actual text and permit merged turns", () => {
  const a = "p6 | c1 | The gate was shut."
  const b = "p7 | c2, c3 | They took three steps."
  const result = completeProposal(input, [a, b], "source-lines")
  assert.deepEqual(result.citations, [{ ref: "p7", quote: "二人举步。\n走了三步。", before: input.draft[1], after: "They took three steps." }])
  for (const ids of ["c0", "c4", "c1,c3", "c2,c2", "c2,c3,c4", "c2,three", "c-1", "2", ""]) {
    assert.equal(completeProposal(input, [a, b.replace("c2, c3", ids)], "source-lines").error, "unsupported-citation")
  }
  const long = "p7 | c2 | " + "forever ".repeat(20)
  assert.equal(completeProposal(input, [a, long], "source-lines").error, "broad-correction")
  assert.throws(() => completeProposal({ ...input, source: undefined }, [a, b], "source-lines"), /require/)
})
