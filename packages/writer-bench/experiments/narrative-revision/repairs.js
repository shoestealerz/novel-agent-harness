(() => {
  "use strict"

  const get = id => document.getElementById(id)
  const { chapter, identity, fixes, changes } = JSON.parse(get("data").textContent)
  const { english, control, proposal, gaps, separators } = chapter
  const roles = { english: "Original English", control: "Six-stage", proposal: "Proposal" }
  const active = english.map((line, i) => line !== control[i] || line !== proposal[i])
  const targets = new Map(fixes.map((fix, i) => [fix.number, i]))
  const fresh = (desk = null) => ({ desk, on: fixes.map(() => false) })
  let state = fresh()
  let index = 0
  let reading = false
  let timer
  const history = []

  const baseRole = i => state.desk?.choices[i] ?? "proposal"
  const baseline = i => chapter[baseRole(i)][i]
  const selected = i => {
    const j = targets.get(i + 1)
    return state.on[j] ? fixes[j].text : baseline(i)
  }
  const additions = after => gaps.flatMap((gap, i) =>
    gap.after === after && state.desk?.include[i] ? gap.english : [])

  function element(name, text, style) {
    const el = document.createElement(name)
    if (text !== undefined) el.textContent = text
    if (style) el.className = style
    return el
  }

  function notice(message) {
    get("notice").textContent = message
    clearTimeout(timer)
    timer = setTimeout(() => { get("notice").textContent = "" }, 5000)
  }

  function update(next) {
    history.push(state)
    if (history.length > 150) history.shift()
    state = next
    refresh()
  }

  function wording(fix) {
    const before = get("proposal")
    const after = get("repair")
    if (!get("highlights").checked) {
      before.textContent = proposal[fix.number - 1]
      after.textContent = fix.text
      return
    }
    before.replaceChildren()
    after.replaceChildren()
    for (const part of changes[index]) {
      if (typeof part === "string") {
        before.append(part)
        after.append(part)
      } else {
        if (part[0]) before.append(element("del", part[0]))
        if (part[1]) after.append(element("ins", part[1]))
      }
    }
  }

  function inCopy(id, yes) {
    get(id + "Used").hidden = !yes
    get(id === "loaded" ? id : id + "Side").classList.toggle("used", yes)
  }

  function compare() {
    const fix = fixes[index]
    const n = fix.number
    const i = n - 1
    const already = baseline(i) === fix.text
    const changed = baseline(i) !== proposal[i]
    get("position").textContent = "Repair " + (index + 1) + " of " + fixes.length
    get("heading").textContent = "Paragraph " + n
    get("prev").disabled = index === 0
    get("next").disabled = index === fixes.length - 1
    get("forward").textContent = index === fixes.length - 1 ? "Read chapter →" : "Next repair →"
    get("connection").textContent = fix.connection
    get("reason").textContent = fix.reason
    get("origin").textContent = fix.origin === "control" ? "Six-stage alternative" : "Targeted repair"
    get("apply").checked = state.on[index]
    get("apply").disabled = already
    get("apply").setAttribute("aria-label", "Use repair for paragraph " + n)
    get("state").textContent = state.on[index] ? "On" : "Off"
    get("startNote").hidden = !changed
    get("startNote").textContent = already
      ? "Your desk choice already matches this repair. The wording stays in your copy with the switch off."
      : state.on[index] ? "Turn the repair off to restore the desk choice shown below."
        : "This paragraph uses your desk choice below. The repair would replace it."
    get("loaded").hidden = !changed || already
    get("loadedName").textContent = "Desk choice · " + roles[baseRole(i)]
    get("loadedText").textContent = changed && !already ? baseline(i) : ""
    inCopy("proposal", selected(i) === proposal[i])
    inCopy("repair", selected(i) === fix.text)
    inCopy("loaded", changed && !already && !state.on[index])
    wording(fix)

    const w = chapter.windows.find(w => w.start <= n && n <= w.end)
    const range = w.first === w.last ? w.first : w.first + "–" + w.last
    get("sourceTitle").textContent = "Chinese context · " + range +
      (w.confidence === "partial" ? " · Partial alignment" : "")
    const fragment = document.createDocumentFragment()
    for (let k = w.first; k <= w.last; k++) {
      const p = element("p")
      p.append(element("span", k), chapter.chinese[k - 1])
      fragment.append(p)
    }
    get("chinese").replaceChildren(fragment)
    const notes = chapter.flags.filter(f => f.start <= n && f.end >= n)
    get("notes").hidden = !notes.length
    get("notesTitle").textContent = "Review notes · " + notes.length
    get("messages").replaceChildren(...notes.map(f => element("p", f.message)))
  }

  function read() {
    const fragment = document.createDocumentFragment()
    const extra = line => fragment.append(element("p", line, "extra"))
    additions(0).forEach(extra)
    english.forEach((_, i) => {
      const p = element("p", selected(i))
      p.id = "line-" + (i + 1)
      p.tabIndex = -1
      fragment.append(p)
      additions(i + 1).forEach(extra)
    })
    get("chapter").replaceChildren(fragment)
    get("readingSummary").textContent = get("baseline").textContent + " · " + get("count").textContent
  }

  function refresh() {
    const count = state.on.filter(Boolean).length
    get("count").textContent = fixes.length ? count + " of " + fixes.length + " on" : "None offered"
    get("compare").setAttribute("aria-pressed", String(!reading))
    get("read").setAttribute("aria-pressed", String(reading))
    get("undo").disabled = !history.length
    get("reset").disabled = !count
    get("reset").hidden = !fixes.length
    get("unload").hidden = !state.desk
    get("base").classList.toggle("imported", !!state.desk)
    get("baseline").textContent = state.desk ? "Desk choices loaded" : "Chapter proposal"
    get("carry").textContent = gaps.length
      ? "Extra passages are off. Load desk choices to carry over selected insertions."
      : "Load choices from the matching review to keep your paragraph selections."
    if (state.desk) {
      const choices = state.desk.choices.filter(Boolean).length
      const extra = gaps.reduce((n, g, i) => n + (state.desk.include[i] ? g.english.length : 0), 0)
      get("carry").textContent = choices + (choices === 1 ? " choice" : " choices") + " · " +
        extra + (extra === 1 ? " added paragraph" : " added paragraphs")
    }
    get("nav").hidden = !fixes.length
    get("jump").hidden = !fixes.length
    get("jump").value = String(index)
    fixes.forEach((fix, i) => {
      const button = get("nav").children[i]
      const label = state.on[i] ? "On" : "Off"
      button.lastChild.textContent = label
      button.classList.toggle("on", state.on[i])
      button.setAttribute("aria-current", String(!reading && index === i))
      get("jump").options[i].textContent = "Paragraph " + fix.number + " · " + label
    })
    get("comparison").hidden = reading || !fixes.length
    get("empty").hidden = reading || !!fixes.length
    get("reading").hidden = !reading
    if (reading) read()
    else if (fixes.length) compare()
  }

  function navigate(i, mode = false, target = null) {
    if (i < 0 || i >= Math.max(1, fixes.length)) return
    index = i
    reading = mode
    refresh()
    if (target) {
      const line = get("line-" + target)
      line.focus({ preventScroll: true })
      line.scrollIntoView({ block: "center" })
      return
    }
    const title = reading ? "readingTitle" : fixes.length ? "heading" : "emptyTitle"
    get(title).focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }

  function parseDesk(text) {
    const record = JSON.parse(text)
    // The desk's four fields contain no whitespace inside any string.
    // A lossless round trip also rejects silently overwritten duplicate keys.
    if (!record || Object.keys(record).length !== 4 || record.version !== 1 ||
        record.identity !== identity || JSON.stringify(record) !== text.replace(/\s/g, "") ||
        !Array.isArray(record.choices) || record.choices.length !== english.length ||
        !record.choices.every((v, i) =>
          v === null || (active[i] && typeof v === "string" && Object.hasOwn(roles, v))) ||
        !Array.isArray(record.include) || record.include.length !== gaps.length ||
        !record.include.every(v => typeof v === "boolean")) throw new Error()
    return record
  }

  async function load() {
    const file = get("upload").files[0]
    if (!file) return
    get("upload").value = ""
    get("load").disabled = true
    try {
      if (file.size > 4000000) throw new Error()
      const record = parseDesk(await file.text())
      update(fresh(record))
      notice("Desk choices loaded. All repair switches are off.")
    } catch {
      notice("This file does not match the review. Your choices are unchanged.")
    } finally {
      get("load").disabled = false
    }
  }

  function exportCopy() {
    // Preserve the desk's exact separator convention, including before the
    // first and after the last paragraph, and any user-selected insertions.
    const join = separators.slice(1, -1).find(s => /[\r\n]/.test(s)) || "\n\n"
    let text = separators[0]
    for (const line of additions(0)) text += line + join
    english.forEach((_, i) => {
      text += selected(i)
      for (const line of additions(i + 1)) text += join + line
      text += separators[i + 1]
    })
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }))
    const link = element("a")
    link.href = url
    link.download = "continuity-copy.txt"
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 30000)
    notice("English copy requested. Keep the download private.")
  }

  fixes.forEach((fix, i) => {
    const button = element("button")
    button.append(element("span", String(i + 1).padStart(2, "0"), "num"),
      element("span", "Paragraph " + fix.number), element("span", "", "state"))
    button.addEventListener("click", () => navigate(i))
    get("nav").append(button)
    get("jump").add(new Option("", String(i)))
  })
  get("apply").addEventListener("change", event => {
    const on = state.on.slice()
    on[index] = event.target.checked
    update({ desk: state.desk, on })
  })
  get("highlights").addEventListener("change", () => wording(fixes[index]))
  get("undo").addEventListener("click", () => {
    if (!history.length) return
    state = history.pop()
    refresh()
    notice("Undid the last change.")
  })
  get("reset").addEventListener("click", () => {
    update(fresh(state.desk))
    notice("Repairs off. Starting copy preserved.")
  })
  get("load").addEventListener("click", () => get("upload").click())
  get("upload").addEventListener("change", load)
  get("unload").addEventListener("click", () => {
    update(fresh())
    notice("Back to the proposal. Repairs and extra passages are off.")
  })
  get("export").addEventListener("click", exportCopy)
  get("jump").addEventListener("change", event => navigate(Number(event.target.value)))
  get("prev").addEventListener("click", () => navigate(index - 1))
  get("next").addEventListener("click", () => navigate(index + 1))
  get("context").addEventListener("click", () => navigate(index, true, fixes[index].number))
  get("forward").addEventListener("click", () =>
    index === fixes.length - 1 ? navigate(index, true) : navigate(index + 1))
  get("compare").addEventListener("click", () => navigate(index))
  get("read").addEventListener("click", () => navigate(index, true))
  get("emptyRead").addEventListener("click", () => navigate(0, true))
  document.addEventListener("keydown", event => {
    if (!event.altKey || event.ctrlKey || event.metaKey || !fixes.length) return
    const step = event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : 0
    if (!step) return
    event.preventDefault()
    navigate(index + step)
  })
  get("main").hidden = false
  refresh()
})()
