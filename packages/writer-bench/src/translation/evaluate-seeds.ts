import { createHash } from "node:crypto"
import { writeFile } from "node:fs/promises"
import { pathToFileURL } from "node:url"
import { parseTask, type Task } from "../contracts.ts"
import { readJsonl } from "../io.ts"
import { passage } from "./baseline.ts"

type Change = { index: number; old: string; replacement: string; category: string }

const past: Record<string, string> = {
  be: "been", say: "said", get: "got", take: "took", do: "did", leave: "left", find: "found",
  see: "saw", give: "gave", hear: "heard", keep: "kept", go: "went", make: "made", know: "knew",
  have: "had", come: "came", kill: "killed", return: "returned", feel: "felt", tell: "told",
}

const auxiliary = new RegExp("\\b(?:could|would|should|might|must|can|will|did not|didn['’]t) (?:not )?(" + Object.keys(past).join("|") + ")\\b", "gi")

// The model only gets the corrupted text. Preserve the unmodified sentence for scoring.
function opportunities(text: string) {
  const options: Change[] = []
  for (const match of text.matchAll(auxiliary)) {
    const verb = match[1]
    if (verb !== verb.toLowerCase()) continue
    options.push({ category: "auxiliary", index: match.index + match[0].length - verb.length, old: verb, replacement: past[verb] })
  }
  for (const match of text.matchAll(/\b(?:(?:he|she|it) (has|does)|(?:they|we) (were|have|are))\b/gi)) {
    const verb = match[1] ?? match[2]
    const replacement = new Map([["has", "have"], ["does", "do"], ["were", "was"], ["have", "has"], ["are", "is"]]).get(verb)
    if (replacement) options.push({ category: "agreement", index: match.index + match[0].length - verb.length, old: verb, replacement })
  }
  for (const match of text.matchAll(/\b(the|of|with|from|into|through|under|between|upon) (?=[a-z])/g)) {
    const old = match[1]
    if (text.slice(match.index + old.length + 1).startsWith(old + " ")) continue
    options.push({ category: "duplication", index: match.index, old, replacement: old + " " + old })
  }
  for (const match of text.matchAll(/\b(an [aeiou]|a [bcdfgjklmnpqrstvwxyz])(?=[a-z]{2})/g)) {
    const old = match[1].split(" ")[0]
    // Keep ambiguous sounds such as "an hour" and "a university" out of this probe.
    const word = text.slice(match.index + old.length + 1).split(/\W/)[0]
    if (/^(uni|use|usu|euro|one|once|ewe|u[bcdfghjklmnpqrstvwxyz])/i.test(word)) continue
    options.push({ category: "article", index: match.index, old, replacement: old === "a" ? "an" : "a" })
  }
  return options
}

export function seedTask(task: Task): Task | undefined {
  const { draft, refs } = passage(task)
  if (task.metadata?.probe) throw new Error("Probe already present")
  const options = draft.flatMap((text, line) => opportunities(text).map((edit) => ({ ...edit, line })))
  if (!options.length) return undefined
  const hash = createHash("sha256").update("probe-v1/" + task.id).digest()
  const categories = [...new Set(options.map((edit) => edit.category))].sort()
  const category = categories[hash.readUInt32BE(0) % categories.length]
  const pool = options.filter((edit) => edit.category === category)
  const change = pool[hash.readUInt32BE(4) % pool.length]
  const gold = draft[change.line]
  const text = gold.slice(0, change.index) + change.replacement + gold.slice(change.index + change.old.length)
  const ref = refs[change.line]
  return {
    ...task,
    context: task.context?.map((item) => item.ref === ref ? { ...item, text } : item),
    metadata: { ...task.metadata, probe: { category, ref, gold } },
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [, , input, out] = process.argv
  if (!input || !out) throw new Error("Expected natural input suite and new output path")
  const tasks = (await readJsonl(input)).map(parseTask)
  const probes = tasks.map(seedTask).filter((item) => item !== undefined)
  if (!probes.length) throw new Error("No eligible probes")
  await writeFile(out, probes.map((task) => JSON.stringify(task)).join("\n") + "\n", { mode: 0o600, flag: "wx" })
  console.log(JSON.stringify({ inputs: tasks.length, probes: probes.length, skipped: tasks.length - probes.length }))
}
