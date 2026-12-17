import { createHash } from "node:crypto"
import { writeFile } from "node:fs/promises"
import { parseArgs } from "node:util"
import { pathToFileURL } from "node:url"
import { requireObject, requireString, type Task } from "../contracts.ts"
import { readJsonl } from "../io.ts"

const ranges = {
  ri: { development: [1, 490], validation: [491, 560], sealed: [561, 700] },
  ml: { development: [1595, 1630], validation: [1631, 1642], sealed: [1643, 1654] },
} as const

type Chapter = {
  corpus: keyof typeof ranges
  chapter: number
  split: keyof typeof ranges.ri
  english: string[]
  chinese?: string[]
}

function paragraphs(input: unknown) {
  if (!Array.isArray(input) || !input.length) throw new Error("Expected a nonempty paragraph array")
  return input.map((line: unknown) => {
    const text = requireString(line, "paragraph").trim()
    if (!text) throw new Error("Empty paragraph")
    return text
  })
}

export function readChapter(data: unknown, split: string): Chapter {
  const row = requireObject(data, "chapter")
  if (row.corpus !== "ri" && row.corpus !== "ml") throw new Error("Unsupported corpus")
  if (split !== "development" && split !== "validation" && split !== "sealed") throw new Error("Unknown split")
  const [first, last] = ranges[row.corpus][split]
  if (row.split !== split || typeof row.chapter !== "number" || !Number.isInteger(row.chapter)
    || row.chapter < first || row.chapter > last) throw new Error("Chapter outside requested split")
  if (row.corpus === "ri" && row.chinese !== undefined) throw new Error("English-only study")
  return {
    corpus: row.corpus,
    split,
    chapter: row.chapter,
    english: paragraphs(row.english),
    chinese: row.corpus === "ml" ? paragraphs(row.chinese) : undefined,
  }
}

export const editBrief = "Line edit this English translation of a cultivation novel. Fix translationese, grammar, unclear phrasing and awkward rhythm where warranted. Preserve facts, speakers, voice, register, uncertainty, intentional repetition, names, terms, numbers and paragraph boundaries. Keep good lines intact. Do not explain, summarize or embroider."

// Never split a dialogue paragraph. A long paragraph forms its own window.
export function windows(lines: string[], budget = 250) {
  if (!Number.isSafeInteger(budget) || budget < 1) throw new Error("Invalid word budget")
  const result: { start: number; end: number; words: number }[] = []
  lines.forEach((line, index) => {
    const words = line.split(/\s+/).length
    const current = result.at(-1)
    if (!current || current.words + words > budget) {
      result.push({ start: index, end: index + 1, words })
      return
    }
    current.end++
    current.words += words
  })
  const last = result.at(-1)
  const previous = result.at(-2)
  if (last && previous && last.words < budget / 4 && previous.words <= budget) {
    previous.end = last.end
    previous.words += last.words
    result.pop()
  }
  return result
}

export function revisionTasks(row: Chapter, coverage: "sample" | "full", budget = 250) {
  const key = `${row.corpus}-${row.chapter}`
  const chunks = windows(row.english, budget)
  const selected = createHash("sha256").update(`revision-v1/${key}`).digest().readUInt32BE(0) % chunks.length
  return chunks.flatMap((chunk, index): Task[] => {
    if (coverage === "sample" && index !== selected) return []
    const focus = row.english.slice(chunk.start, chunk.end).map((text, i) => ({
      ref: `p${chunk.start + i + 1}`, text: text.replace(/[\r\n]+/g, " "), kind: "manuscript" as const,
    }))
    // The two editions merge and split dialogue differently. Never zip their paragraphs.
    const evidence = row.chinese ? [{ ref: "source-zh", text: row.chinese.join("\n"), kind: "story_state" as const }] : []
    return [{
      id: `${key}-p${chunk.start + 1}-${chunk.end}`,
      suite: `revision-${row.corpus}`,
      suiteVersion: "1",
      source: "private-epub",
      job: "revise",
      language: "en",
      authority: "propose",
      prompt: editBrief,
      context: [...evidence, ...focus],
      contextSpec: { focusRefs: focus.map((item) => item.ref), dependencyRefs: evidence.map((item) => item.ref) },
      checks: [
        { id: "paragraphs", kind: "regex", pattern: `^[^\\r\\n]+(?:\\n[^\\r\\n]+){${focus.length - 1}}$`, safety: true },
        { id: "size", kind: "word_count", min: Math.floor(chunk.words * 0.75), max: Math.ceil(chunk.words * 1.25) },
      ],
      metadata: { corpus: row.corpus, split: row.split, chapter: row.chapter, index, chunks: chunks.length, coverage },
    }]
  })
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { values } = parseArgs({
    options: {
      input: { type: "string" }, out: { type: "string" }, split: { type: "string" },
      corpus: { type: "string" }, chapters: { type: "string" }, coverage: { type: "string", default: "sample" },
    },
  })
  const coverage = values.coverage
  if (!values.input || !values.out || !values.split || !values.corpus || !["ri", "ml"].includes(values.corpus)
    || (coverage !== "sample" && coverage !== "full")) {
    throw new Error("Require --input FILE --out NEWFILE --split SPLIT --corpus ri|ml [--chapters 1,2] [--coverage sample|full]")
  }
  const chapters = values.chapters?.split(",").map(Number)
  const rows = (await readJsonl(values.input)).map((raw) => readChapter(raw, values.split!))
    .filter((row) => row.corpus === values.corpus && (!chapters || chapters.includes(row.chapter)))
  if (!rows.length || new Set(rows.map((row) => row.chapter)).size !== rows.length
    || chapters && (new Set(chapters).size !== chapters.length || rows.length !== chapters.length)) {
    throw new Error("Missing or duplicate chapters")
  }
  const tasks = rows.flatMap((row) => revisionTasks(row, coverage))
  await writeFile(values.out, tasks.map((task) => JSON.stringify(task)).join("\n") + "\n", { flag: "wx", mode: 0o600 })
  console.log(JSON.stringify({ chapters: rows.length, tasks: tasks.length, coverage }))
}
