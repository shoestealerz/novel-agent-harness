(() => {
  "use strict"

  const get = id => document.getElementById(id)
  const data = JSON.parse(get("data").textContent)
  const cards = data.cards
  const radios = Array.from(document.querySelectorAll('input[name="choice"]'))
  const seen = new Set()
  let votes = cards.map(card => ({ id: card.id, prose: null, meaning: null }))
  let saved = JSON.stringify(votes)
  let index = 0
  let axis = "prose"

  function paragraphs(id, lines) {
    get(id).replaceChildren(...lines.map(line => {
      const p = document.createElement("p")
      p.textContent = line
      return p
    }))
  }

  function progress() {
    let done = 0
    votes.forEach((vote, i) => {
      const complete = vote.meaning !== null
      if (complete) done++
      const state = complete ? "Complete" : vote.prose ? "English only" : "Open"
      const label = "Passage " + (i + 1) + " · " + state
      const option = get("jump").options[i]
      if (option.textContent !== label) option.textContent = label
    })
    get("meter").value = done
    get("count").textContent = done + " of " + votes.length + " complete"
    get("continue").disabled = !votes[index]?.[axis]
    get("continue").textContent = axis === "prose" ? "Show Chinese" :
      done === votes.length ? "Finish" : "Next unfinished"
  }

  function focus(id) {
    get(id).focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }

  function show(i, step = votes[i].prose ? "meaning" : "prose", move = true) {
    index = i
    axis = step
    const meaning = axis === "meaning" && votes[i].prose !== null
    if (meaning) seen.add(i)
    get("finish").hidden = true
    get("work").hidden = false
    get("navigation").hidden = false
    get("jump").value = String(i)
    get("prev").disabled = i === 0
    get("next").disabled = i === cards.length - 1
    get("phase").textContent = meaning ? "02  /  Meaning" : "01  /  English"
    get("question").textContent = meaning ? "Which stays closer to the Chinese?" : "Which reads better as fiction?"
    get("guidance").textContent = meaning
      ? "Check who speaks, what happens and what the source leaves open. Judge meaning separately from style."
      : "Listen for voice, rhythm and the movement of the scene." +
        (seen.has(i) ? "" : " Choose before reading the Chinese.")
    get("legend").textContent = meaning ? "Meaning choice" : "English choice"
    get("back").hidden = !meaning
    get("revisit").hidden = meaning || !seen.has(i)
    get("source").hidden = !meaning
    get("book").classList.toggle("bilingual", meaning)
    paragraphs("chinese", meaning ? cards[i].chinese : [])
    paragraphs("a", cards[i].a)
    paragraphs("b", cards[i].b)
    for (const radio of radios) radio.checked = radio.value === votes[i][axis]
    progress()
    if (move) focus("question")
  }

  function finish(move = true) {
    get("work").hidden = true
    get("navigation").hidden = true
    get("finish").hidden = false
    get("review").hidden = !cards.length
    get("load").hidden = !cards.length
    get("title").textContent = cards.length ? "Your ballot is complete." : "No choices needed."
    const total = cards.length === 1 ? "this passage" : "all " + cards.length + " passages"
    get("result").textContent = cards.length
      ? "You’ve answered both questions for " + total + ". Save the ballot in a private folder."
      : "The English versions are identical throughout. You can save an empty ballot."
    if (move) focus("title")
  }

  function advance() {
    if (!votes[index]?.[axis]) return
    if (axis === "prose") return show(index, "meaning")
    for (let n = 1; n <= votes.length; n++) {
      const i = (index + n) % votes.length
      if (!votes[i].meaning) return show(i)
    }
    finish()
  }

  function download() {
    const ballot = JSON.stringify({ version: 1, binding: data.binding, votes })
    const blob = new Blob([ballot], { type: "application/json" })
    const link = document.createElement("a")
    link.href = URL.createObjectURL(blob)
    link.download = "ballot.json"
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(link.href), 30000)
    saved = JSON.stringify(votes)
    get("status").textContent = "Ballot download requested. Keep the file in a private folder."
  }

  function fields(row, names) {
    return row && typeof row === "object" && !Array.isArray(row) &&
      Object.keys(row).length === names.length && names.every(name => Object.hasOwn(row, name))
  }

  function restore(text) {
    const record = JSON.parse(text)
    const choices = [null, "A", "B", "tie", "skip"]
    // The saved format has no whitespace inside any key or value. Require a
    // lossless round trip so duplicate JSON keys cannot silently replace votes.
    if (!fields(record, ["version", "binding", "votes"]) || record.version !== 1 ||
        record.binding !== data.binding || !Array.isArray(record.votes) ||
        record.votes.length !== cards.length || JSON.stringify(record) !== text.replace(/\s/g, "")) return false
    return record.votes.every((vote, i) =>
      fields(vote, ["id", "prose", "meaning"]) && vote.id === cards[i].id &&
      choices.includes(vote.prose) && choices.includes(vote.meaning) &&
      (vote.prose !== null || vote.meaning === null)) && record.votes
  }

  async function load() {
    const file = get("file").files[0]
    if (!file) return
    get("file").value = ""
    get("load").disabled = true
    try {
      if (file.size > 1024 + cards.length * 192) throw new Error()
      const restored = restore(await file.text())
      if (!restored) throw new Error()
      if (saved !== JSON.stringify(votes) && !window.confirm("Replace your unsaved choices with this ballot?")) return
      votes = restored
      saved = JSON.stringify(votes)
      const next = votes.findIndex(vote => !vote.meaning)
      if (next === -1) finish()
      else show(next)
      get("status").textContent = "Ballot loaded."
    } catch {
      get("status").textContent = "Couldn’t load this ballot. Use a file saved from this panel."
    } finally {
      get("load").disabled = false
    }
  }

  for (const radio of radios) {
    radio.addEventListener("change", () => {
      if (!radio.checked) return
      votes[index][axis] = radio.value
      get("status").textContent = ""
      progress()
    })
  }
  get("skipTo").addEventListener("click", () => (radios.find(r => r.checked) || radios[0]).focus())
  get("jump").addEventListener("change", event => show(Number(event.target.value)))
  get("prev").addEventListener("click", () => show(index - 1))
  get("next").addEventListener("click", () => show(index + 1))
  get("continue").addEventListener("click", advance)
  get("back").addEventListener("click", () => show(index, "prose"))
  get("review").addEventListener("click", () => show(0))
  get("save").addEventListener("click", download)
  get("finalSave").addEventListener("click", download)
  get("load").addEventListener("click", () => get("file").click())
  get("file").addEventListener("change", load)
  get("main").hidden = false
  if (!cards.length) return finish(false)
  get("meter").max = cards.length
  cards.forEach((_, i) => get("jump").add(new Option("", String(i))))
  show(0, "prose", false)
})()
