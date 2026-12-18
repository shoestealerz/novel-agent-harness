"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const {chapter, identity, changes} = JSON.parse($("data").textContent);
  const {english, control, proposal, separators, chinese, windows, flags, gaps} = chapter;
  const names = {english: "Original", control: "Six-stage", proposal: "Proposal"};
  const active = english.map((text, i) => text !== control[i] || text !== proposal[i]);
  const count = active.filter(Boolean).length;
  const fresh = () => ({choices: english.map(() => null), include: gaps.map(() => false)});
  let state = fresh();
  let history = [];
  let passage = 0;
  let reading = false;
  let showSource = true;
  let noticeTimer;

  function element(tag, text, style) {
    const e = document.createElement(tag);
    if (text !== undefined) e.textContent = text;
    if (style) e.className = style;
    return e;
  }

  function button(label, fn, style) {
    const b = element("button", label, style);
    b.type = "button";
    b.addEventListener("click", fn);
    return b;
  }

  function notify(text) {
    $("notice").textContent = text;
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(() => { $("notice").textContent = ""; }, 4200);
  }

  const title = word => word[0].toUpperCase() + word.slice(1);
  const bounds = (a, b) => a === b ? String(a) : a + "–" + b;
  const range = w => bounds(w.start, w.end);
  const selected = i => chapter[state.choices[i] || "proposal"][i];
  const labels = windows.map(w => {
    const notes = flags.filter(f => f.start <= w.end && f.end >= w.start);
    const extra = gaps.flatMap((g, i) => {
      const n = Math.max(1, g.after);
      return n >= w.start && n <= w.end ? [i] : [];
    });
    return {notes, extra, marked: notes.length > 0 || extra.length > 0};
  });

  function nextState(update) {
    const old = state;
    state = structuredClone(state);
    update(state);
    if (JSON.stringify(old) === JSON.stringify(state)) return;
    history.push(old);
    if (history.length > 150) history.shift();
    refresh();
  }

  function navigate(n, readMode = reading) {
    if (n < 0 || n >= windows.length) return;
    passage = n;
    reading = readMode;
    refresh();
    if (reading && n === 0) window.scrollTo(0, 0);
    else if (reading) $("part-" + n).scrollIntoView({block: "start"});
    else {
      window.scrollTo(0, 0);
      $("heading").focus({preventScroll: true});
    }
  }

  function gapBlock(index) {
    const g = gaps[index];
    const block = element("section", undefined, "gap");
    block.append(element("h3", "Possible omission · Chinese " + bounds(g.first, g.last)));
    block.append(element("p", g.reason));
    for (const p of g.english) block.append(element("p", p, "text"));
    const label = element("label");
    const box = element("input");
    box.type = "checkbox";
    box.checked = state.include[index];
    box.onchange = () => {
      nextState(s => { s.include[index] = box.checked; });
      $("gap-" + index).focus({preventScroll: true});
    };
    box.id = "gap-" + index;
    label.append(box, g.after === 0 ? "Insert before paragraph 1" : "Insert after paragraph " + g.after);
    block.append(label);
    return block;
  }

  function column(i, role, ref, pieces) {
    const mine = selected(i) === chapter[role][i];
    const block = element("div", undefined, "column" + (mine ? " used" : ""));
    block.append(element("h3", names[role] + (mine ? " · In copy" : "")));
    const p = element("p", undefined, "text");
    if (!$("highlights").checked || !pieces.length) p.textContent = chapter[role][i];
    else for (const part of pieces) {
      if (typeof part === "string") p.append(part);
      else {
        const left = ref === role;
        const text = part[left ? 0 : 1];
        if (text) p.append(element(left ? "del" : "ins", text));
      }
    }
    block.append(p);
    return block;
  }

  function card(i) {
    const block = element("section", undefined, "pair");
    block.id = "line-" + i;
    const head = element("div", undefined, "rowtitle");
    const choices = element("div", undefined, "choices");
    choices.role = "group";
    choices.setAttribute("aria-label", "Choose wording for paragraph " + (i + 1));
    head.append(element("h3", "Paragraph " + (i + 1)), choices);
    block.append(head);
    const ref = $("reference").value;
    let roles = [ref, "proposal"];
    if (!active[i]) {
      choices.append(element("span", "Unchanged", "unchanged"));
      block.append(element("div", english[i], "column text"));
      return block;
    }
    const unique = ["proposal", "control", "english"].filter((r, j, all) =>
      !all.slice(0, j).some(k => chapter[k][i] === chapter[r][i])).reverse();
    for (const role of unique) {
      const id = role + "-" + i;
      const b = button(names[role], () => {
        nextState(s => { s.choices[i] = role; });
        $(id).focus({preventScroll: true});
      });
      b.id = id;
      b.setAttribute("aria-pressed", String(chapter[role][i] === selected(i)));
      choices.append(b);
    }
    const side = element("div", undefined, "columns");
    // If the active reference equals the proposal, keep the other choice visible.
    if (chapter[ref][i] === proposal[i]) roles = [ref === "control" ? "english" : "control", "proposal"];
    const pieces = changes[roles[0]][i];
    for (const role of roles) side.append(column(i, role, roles[0], pieces));
    block.append(side);
    if (!roles.some(r => chapter[r][i] === selected(i))) {
      const more = element("div", undefined, "chosen");
      more.append(element("h3", names[state.choices[i]] + " · In copy"), element("p", selected(i), "text"));
      block.append(more);
    }
    return block;
  }

  function compareView() {
    const w = windows[passage];
    const {notes, extra} = labels[passage];
    $("heading").textContent = "Passage " + (passage + 1) + " of " + windows.length;
    const source = element("details", undefined, "source");
    source.open = showSource;
    source.ontoggle = () => { if (source.isConnected) showSource = source.open; };
    source.append(element("summary", "Chinese original · " + bounds(w.first, w.last) +
      (w.confidence === "partial" ? " · Partial alignment" : "")));
    for (let i = w.first; i <= w.last; i++) {
      const line = element("p");
      line.lang = "zh";
      line.append(element("small", String(i)), chinese[i - 1]);
      source.append(line);
    }
    $("content").append(source);
    if (notes.length) {
      const alerts = element("details", undefined, "cautions");
      alerts.open = true;
      alerts.append(element("summary", notes.length + (notes.length === 1 ? " point to review" : " points to review")));
      for (const f of notes) {
        const p = element("p");
        p.append(element("strong", title(f.kind) + " · "), f.message);
        alerts.append(p);
      }
      $("content").append(alerts);
    }
    const extrasAt = after => {
      for (const j of extra) if (gaps[j].after === after) $("content").append(gapBlock(j));
    };
    if (w.start === 1) extrasAt(0);
    for (let n = w.start; n <= w.end; n++) {
      $("content").append(card(n - 1));
      extrasAt(n);
    }
    const foot = element("div", undefined, "between");
    foot.append(button("← Previous", () => navigate(passage - 1)), button(
      passage === windows.length - 1 ? "Read from start" : "Next passage →",
      () => passage === windows.length - 1 ? navigate(0, true) : navigate(passage + 1), "primary"));
    foot.firstChild.disabled = passage === 0;
    $("content").append(foot);
  }

  function insertions(n) {
    return gaps.flatMap((g, i) => g.after === n && state.include[i] ? g.english : []);
  }

  function readView() {
    const all = element("div", undefined, "reading");
    all.append(element("h2", "Reading copy"));
    windows.forEach((w, j) => {
      const section = element("section");
      section.id = "part-" + j;
      const back = button(String(j + 1).padStart(2, "0"), () => navigate(j, false), "link jumpback");
      back.setAttribute("aria-label", "Compare passage " + (j + 1));
      section.append(back);
      const add = s => section.append(element("p", s, "text"));
      if (!j) insertions(0).forEach(add);
      for (let n = w.start; n <= w.end; n++) {
        add(selected(n - 1));
        insertions(n).forEach(add);
      }
      all.append(section);
    });
    $("content").append(all);
  }

  function refresh() {
    const summary = active.filter((changed, i) => changed && state.choices[i] !== null).length;
    $("compare").setAttribute("aria-pressed", String(!reading));
    $("read").setAttribute("aria-pressed", String(reading));
    $("toolbar").hidden = reading;
    $("undo").disabled = history.length === 0;
    $("prev").disabled = passage === 0;
    $("next").disabled = passage === windows.length - 1;
    $("progress").textContent = summary + " of " + count + " chosen";
    $("meter").max = count || 1;
    $("meter").value = count ? summary : 1;
    $("mobileSummary").textContent = $("method").textContent + " · " + $("progress").textContent;
    $("jump").value = String(passage);
    [...$("nav").children].forEach((el, i) => el.setAttribute("aria-current", String(i === passage)));
    $("content").replaceChildren();
    if (reading) readView();
    else compareView();
  }

  function saveFile(name, content, type) {
    const target = URL.createObjectURL(new Blob([content], {type}));
    const a = element("a");
    a.href = target;
    a.download = name;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(target), 30000);
  }

  function exportChapter() {
    const separator = separators.slice(1, -1).find(t => /[\r\n]/.test(t)) || "\n\n";
    let output = separators[0];
    for (const entry of insertions(0)) output += entry + separator;
    english.forEach((_, i) => {
      output += selected(i);
      for (const entry of insertions(i + 1)) output += separator + entry;
      output += separators[i + 1];
    });
    saveFile("reading-copy.txt", output, "text/plain;charset=utf-8");
    notify("Exported the current copy. Untouched choices use the proposal.");
  }

  function saveChoices() {
    saveFile("reading-choices.json", JSON.stringify({version: 1, identity, ...state}), "application/json");
  }

  async function loadChoices() {
    const file = $("upload").files[0];
    if (!file) return;
    try {
      if (file.size > 4000000) throw Error();
      const s = JSON.parse(await file.text());
      if (s.version !== 1 || s.identity !== identity ||
          !Array.isArray(s.choices) || s.choices.length !== english.length ||
          !s.choices.every((v, i) => v === null || (active[i] && typeof v === "string" && Object.hasOwn(names, v))) ||
          !Array.isArray(s.include) || s.include.length !== gaps.length ||
          !s.include.every(v => typeof v === "boolean")) throw Error();
      nextState(t => { t.choices = s.choices; t.include = s.include; });
      notify("Choices restored.");
    } catch {
      notify("This file does not match the current review.");
    } finally {
      $("upload").value = "";
    }
  }

  $("method").textContent = chapter.method === "fourth" ? "Six-stage edit" : title(chapter.method);
  $("summary").textContent = english.length + " paragraphs · " + count + " with alternatives";
  const checked = Object.entries(chapter.checks).filter(([, done]) => done).map(([name]) =>
    ({audit: "Source audit", change: "Change audit", coverage: "Coverage", supplement: "Omissions"})[name]);
  $("checks").textContent = checked.length ? "Checked · " + checked.join(" · ") : "No optional checks run";
  windows.forEach((w, i) => {
    const b = button("", () => navigate(i));
    b.append(element("span", String(i + 1).padStart(2, "0"), "num"), element("span", "¶ " + range(w)));
    if (labels[i].marked) b.append(element("span", "Review", "mark"));
    $("nav").append(b);
    const item = element("option", "Passage " + (i + 1) + (labels[i].marked ? " · Review" : ""));
    item.value = String(i);
    $("jump").append(item);
  });
  $("nextFlag").hidden = !labels.some(v => v.marked);
  $("nextFlag").onclick = () => {
    for (let k = 1; k <= windows.length; k++) {
      const i = (passage + k) % windows.length;
      if (labels[i].marked) { navigate(i, false); break; }
    }
  };
  $("jump").onchange = e => navigate(Number(e.target.value));
  $("prev").onclick = () => navigate(passage - 1);
  $("next").onclick = () => navigate(passage + 1);
  $("read").onclick = () => navigate(passage, true);
  $("compare").onclick = () => navigate(passage, false);
  $("reference").onchange = $("highlights").onchange = refresh;
  $("undo").onclick = () => { if (history.length) { state = history.pop(); refresh(); } };
  $("export").onclick = exportChapter;
  $("reset").onclick = $("resetSmall").onclick = () => {
    nextState(t => Object.assign(t, fresh()));
    notify("Back to the proposed English. All extra passages are off.");
  };
  $("save").onclick = $("saveSmall").onclick = saveChoices;
  $("load").onclick = $("loadSmall").onclick = () => $("upload").click();
  $("upload").onchange = loadChoices;
  $("mobileSave").onclick = () => $("filesDialog").showModal();
  document.addEventListener("keydown", event => {
    if (!event.altKey || $("filesDialog").open || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    navigate(passage + (event.key === "ArrowLeft" ? -1 : 1));
  });
  refresh();
})();
