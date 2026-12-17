function lex(text: string) {
  return Array.from(text.matchAll(/[\p{L}\p{M}\p{N}]+(?:[-'’][\p{L}\p{M}\p{N}]+)*/gu), (match) => ({
    word: match[0].replaceAll("’", "'"), start: match.index, end: match.index + match[0].length,
  }))
}

type Words = ReturnType<typeof lex>

function anchors(a: Words, b: Words) {
  const lengths = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1))
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      lengths[i][j] = a[i].word === b[j].word
        ? lengths[i + 1][j + 1] + 1 : Math.max(lengths[i + 1][j], lengths[i][j + 1])
    }
  }
  const result = [{ i: -1, j: -1 }]
  let i = 0
  let j = 0
  while (i < a.length && j < b.length) {
    if (a[i].word === b[j].word) {
      result.push({ i, j })
      i++
      j++
    } else if (lengths[i + 1][j] >= lengths[i][j + 1]) i++
    else j++
  }
  result.push({ i: a.length, j: b.length })
  return result
}

// A short invented adjective can alter meaning as much as a full rewrite.
const grammatical = new Set([
  "a", "an", "the", "at", "by", "for", "from", "in", "into", "of", "on", "onto", "to", "with", "as",
  "and", "or", "that", "which", "who", "whom", "whose", "than", "if", "then", "while", "when", "where",
  "am", "is", "are", "was", "were", "be", "being", "been", "do", "does", "did", "has", "have", "had",
])

type Part = { start: number; end: number; text: string }

// Return a conservative subset of a model's proposed word changes. Never derive
// a replacement from a benchmark key, dictionary or neighboring paragraph.
export function localChanges(original: string, proposed: string, conflicts: (candidate: string) => boolean) {
  const a = lex(original)
  const b = lex(proposed)
  if (a.length < 3 || b.length < 3 || Math.max(a.length, b.length) > 512) return original
  const matched = anchors(a, b)
  if (matched.length - 2 < Math.max(a.length, b.length) * 0.65) return original
  const changes: Part[] = []
  for (let k = 1; k < matched.length; k++) {
    const left = matched[k - 1]
    const right = matched[k]
    const removed = right.i - left.i - 1
    const added = right.j - left.j - 1
    if (!removed && !added || removed > 1 || added > 1) continue
    // Keep a stable word on both sides and do not join two adjacent repairs.
    if (left.i < 0 || right.i === a.length) continue
    const prev = matched[k - 2]
    const next = matched[k + 1]
    if (left.i - prev.i !== 1 || left.j - prev.j !== 1 || next.i - right.i !== 1 || next.j - right.j !== 1) continue
    const start = a[left.i].end
    const end = a[right.i].start
    const before = original.slice(start, end)
    const text = proposed.slice(b[left.j].end, b[right.j].start)
    if (!/^ (?:[\p{Ll}]+ )?$/u.test(before) || !/^ (?:[\p{Ll}]+ )?$/u.test(text)) continue
    if (added !== removed && !grammatical.has((added ? text : before).trim())) continue
    if (conflicts(original.slice(0, start) + text + original.slice(end))) continue
    changes.push({ start, end, text })
  }
  const result = changes.reduceRight((line, change) =>
    line.slice(0, change.start) + change.text + line.slice(change.end), original)
  return conflicts(result) ? original : result
}
