import assert from "node:assert/strict"
import { mkdir, mkdtemp, readFile, rm, symlink, writeFile } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import test from "node:test"
import { passage } from "./baseline.ts"
import { chapterTasks, chapterView, outputDirectory } from "./revise.ts"

await test("a separate proposal preserves an English chapter's spacing and exact line endings", () => {
  const raw = "\ufeff  The door.\r\n  \r\n\tA knock. \n\nOnce.\rTwice.\n"
  const input = chapterView(raw)
  assert.deepEqual(input.draft, ["The door.", "A knock.", "Once.", "Twice."])
  assert.equal(input.render(input.draft), raw)
  assert.equal(input.render(["A door.", ...input.draft.slice(1)]), raw.replace("The door.", "A door."))
  assert.throws(() => input.render(["Short."]), /paragraph/)
  assert.throws(() => input.render(["First.\nInserted.", ...input.draft.slice(1)]), /paragraph/)
  assert.throws(() => chapterView("  \r\n\t"), /No chapter/)
  assert.throws(() => chapterView("Bad\0file"), /NUL/)
})

await test("new book tasks retain stable focus and separate Chinese evidence in every window", () => {
  const lines = Array.from({ length: 95 }, (_, i) => "Jade gates opened at dawn, one after another. " + i)
  const tasks = chapterTasks(lines, "山门依次大开。")
  assert.ok(tasks.length > 1)
  assert.deepEqual(tasks.flatMap((task) => passage(task).draft), lines)
  assert.deepEqual(tasks.flatMap((task) => passage(task).refs), lines.map((_, i) => "p" + (i + 1)))
  for (const task of tasks) {
    assert.equal(task.authority, "propose")
    assert.equal(passage(task).source, "山门依次大开。")
    assert.equal(task.metadata?.chunks, tasks.length)
  }
})

await test("private outputs never overwrite an existing folder or land inside a linked Git checkout", async (t) => {
  const temp = await mkdtemp(join(tmpdir(), "chapter-review-"))
  t.after(() => rm(temp, { force: true, recursive: true }))
  const dest = join(temp, "results")
  assert.equal(await outputDirectory(dest), dest)
  await writeFile(join(dest, "keep.txt"), "original")
  await assert.rejects(outputDirectory(dest), /EEXIST/)
  assert.equal(await readFile(join(dest, "keep.txt"), "utf8"), "original")
  const checkout = join(temp, "checkout")
  await mkdir(checkout)
  await writeFile(join(checkout, ".git"), "gitdir: elsewhere")
  await assert.rejects(outputDirectory(join(checkout, "out")), /outside Git/)
  if (process.platform !== "win32") {
    const link = join(temp, "link")
    await symlink(checkout, link, "dir")
    await assert.rejects(outputDirectory(join(link, "out")), /outside Git/)
  }
})
