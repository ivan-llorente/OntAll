// The words of customers and the fixed texts, in every language: /words (a table), /words/concept/<id>, /words/texts, /words/text/<id> and /words/review/<language>.
// What is written goes to a draft: customers get it when somebody signs. The server says what is wrong, what else has the same word and what the assistant would read.
import { button, link, many, table } from "./parts.js";

const STATE = { original: ["The original", "tag"], ai: ["Written by an AI, nobody has reviewed it", "tag wait"], changed: ["The original has changed", "tag bad"], reviewed: ["Reviewed", "tag good"], signed: ["Not reviewed by a native speaker", "tag wait"] };
const SHORT = { ai: "Written by an AI", changed: "Original changed", reviewed: "Reviewed", signed: "Not by a native speaker" };
const FIRST = 60;     // rows until somebody asks for all
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const day = at => { const d = new Date(at); return d.toLocaleDateString("en-GB", { day: "numeric", month: "long", ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) }); };
const path = (...rest) => `/words/${rest.map(encodeURIComponent).join("/")}`;
const plain = x => x.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");

export async function show(box, desk, what, id) {
  if (what === "concept" && id) return concept(box, desk, id);
  if (what === "texts") return texts(box, desk);
  if (what === "text" && id) return text(box, desk, id);
  if (what === "review" && id) return review(box, desk, id);
  return concepts(box, desk);
}

// ---- What the pages share
function heading({ make, address }, now, title, note, languages, reviews, ...more) {
  const tabs = make("nav", "tabs", ...[["", "Words of customers", "/words"], ["texts", "Fixed texts", "/words/texts"], ...reviews.map(x => [x, `Review ${languages[x]}`, path("review", x)])].map(([k, name, to]) => {
    const a = link(name, address(to)); if (k === now) a.setAttribute("aria-current", "page"); return a;
  }));
  tabs.setAttribute("aria-label", "Words and texts");
  return make("div", "stack", make("div", "head", make("div", "", make("h1", "", title), make("p", "note", note)), ...more), tabs);
}
function crumbs({ make, address }, name, to) {
  const trail = make("nav", "crumbs", link("Words and texts", address("/words")), ...(to ? [link(name, address(to))] : [])); trail.setAttribute("aria-label", "Where you are"); return trail;
}
/** A text with its blanks as pieces */
function filled({ make }, value, cls = "said-text") { return make("p", cls, ...pieces(make, value)); }
const pieces = (make, value) => value.split(/(\{\w+\})/).filter(Boolean).map(x => /^\{\w+\}$/.test(x) ? blank(make, x.slice(1, -1)) : x);
function blank(make, name) { const s = make("span", "blank", name.replaceAll("_", " ")); s.dataset.blank = name; s.contentEditable = "false"; return s; }

function known({ make }, x) {     // what is known of a text in a language
  const [says, cls] = STATE[x.state];
  if (x.state === "reviewed") return make("span", cls, `Reviewed by ${x.by} on ${day(x.at)}`);
  if (x.state === "signed" || x.signed) return make("span", "row", make("span", "note", `Signed by ${x.by} on ${day(x.at)}`), make("span", cls, says));
  return make("span", cls, says);
}
/** The drafts that already have another text */
const others = ({ make, address }, drafts) => drafts.map(d => make("p", "notice", `${d.mine ? "Your draft" : `A draft by ${d.by || "somebody"}`} ${d.state === "in_review" ? "waits for a signature and says" : "says"}: ${[d.value].flat().join(", ")} `, link("See the draft", address(`/drafts/${d.id}`))));
const open = drafts => drafts.find(d => d.mine && d.state !== "in_review")?.value;      // what this person has already written
const saved = ({ make, address }, draft) => make("div", "notice good", make("p", "", draft ? "Saved in your draft. Customers get it when somebody signs it." : "It is as customers get it now, so there is nothing to sign."), ...(draft ? [link("See the draft", address(`/drafts/${draft}`), "button")] : []));

/** Writing a text. Its blanks cannot be typed: they are put with a button. done(draft, value) after saving */
function writer({ call, make, say }, { path: at, value, name, blanks, note, was }, done, cancel) {
  const area = make("div", "writing"), wrong = make("p", "wrong"), puts = make("div", "row"), save = button("Save in a draft", keep, "main");
  area.contentEditable = "true"; area.setAttribute("role", "textbox"); area.setAttribute("aria-multiline", "true"); area.setAttribute("aria-label", name); area.lang = at.split(".").pop(); area.spellcheck = true; wrong.setAttribute("role", "alert");
  let caret = null;
  const read = (node = area) => [...node.childNodes].map(x => x.nodeType === 3 ? x.data : x.dataset?.blank ? `{${x.dataset.blank}}` : x.nodeName === "BR" ? " " : read(x)).join("").replaceAll("\u00a0", " ").replace(/\s+/g, " ").trim();
  function paint() {
    const now = read(), missing = blanks.filter(b => !now.includes(`{${b}}`));
    puts.replaceChildren(...missing.map(b => { const x = button(`Put “${b.replaceAll("_", " ")}” where it goes`, () => put(b)); x.onmousedown = e => e.preventDefault(); return x; }));
    puts.hidden = !missing.length; area.removeAttribute("aria-invalid"); wrong.textContent = "";
  }
  function put(name) {
    const range = caret && area.contains(caret.startContainer) ? caret : (() => { const r = document.createRange(); r.selectNodeContents(area); r.collapse(false); return r; })(), node = blank(make, name);
    if (range.startContainer.parentElement?.closest(".blank")) range.selectNodeContents(area), range.collapse(false);
    range.deleteContents(); range.insertNode(node); node.after("\u00a0");
    const after = document.createRange(); after.setStartAfter(node.nextSibling); after.collapse(true); area.focus(); getSelection().removeAllRanges(); getSelection().addRange(after); caret = after; paint(); say(`${name} is in the text`);
  }
  area.append(...pieces(make, value)); paint();
  area.oninput = paint; area.onblur = area.onkeyup = area.onmouseup = () => { const s = getSelection(); if (s.rangeCount && area.contains(s.anchorNode)) caret = s.getRangeAt(0).cloneRange(); };
  area.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); if (e.ctrlKey || e.metaKey) keep(); } if (e.key === "Escape" && cancel) cancel(); };
  area.onpaste = e => { e.preventDefault(); document.execCommand("insertText", false, e.clipboardData.getData("text/plain").replace(/\s+/g, " ")); };
  area.ondrop = e => e.preventDefault();
  async function keep() {
    if (save.disabled) return;
    save.disabled = true; wrong.textContent = "";
    try { const got = await call("words_put", { path: at, value: read(), was }); say("Saved in your draft."); await done(got.draft, got.value); }
    catch (e) { wrong.textContent = e.status === 409 ? `${e.message} It says now: “${e.now.value}”. Your text is still here: copy it and open the page again.` : e.message; area.setAttribute("aria-invalid", "true"); area.focus(); }
    save.disabled = false;
  }
  return { node: make("div", "stack tight", area, ...(blanks.length ? [make("p", "note small", "The marked pieces are filled in by the program. They move with the text, and all of them have to be there.")] : []), puts, ...(note ? [make("p", "note", note)] : []), wrong, make("div", "row", save, ...(cancel ? [button("Cancel", cancel, "plain")] : []))), focus() { area.focus(); } };
}

/** A list that is searched and filtered here, a part at a time */
function listed(desk, { all, row, heads, cls, fits, filters, none, one }) {
  const { make, options, move, say } = desk, asked = new URLSearchParams(location.search), values = {}, inputs = {}, rows = make("div", "stack"), count = make("p", "note"); let shown = FIRST;
  function paint(more) {
    const found = all.filter(x => fits(x, values)); if (!more) shown = FIRST;
    count.textContent = `${many(found.length, one)}${found.length === all.length ? "" : ` of ${all.length}`}`;
    rows.replaceChildren(...(found.length ? [table(heads(values), found.slice(0, shown).map(x => row(x, values)), cls)] : [make("div", "empty", make("p", "", all.length ? "Nothing with these filters." : none), ...(all.length ? [button("Remove the filters", () => { for (const k in inputs) values[k] = inputs[k].value = ""; changed(); })] : []))]),
      ...(found.length > shown ? [button(`Show all ${found.length}`, () => { const from = shown; shown = Infinity; paint(true); rows.querySelectorAll("tbody tr")[from]?.querySelector("a")?.focus(); })] : []));
  }
  let timer = null;
  function changed() { move(location.pathname, values); paint(); clearTimeout(timer); timer = setTimeout(() => say(count.textContent), 600); }
  const bar = make("form", "row filters", ...filters.map(([k, label, choices]) => {
    const input = inputs[k] = make(choices ? "select" : "input"); values[k] = asked.get(k) || "";
    if (choices) { if (!choices.some(([v]) => v === values[k])) values[k] = ""; options(input, choices, values[k]); input.onchange = () => { values[k] = input.value; changed(); }; }
    else { input.type = "search"; input.maxLength = 100; input.value = values[k]; input.oninput = () => { values[k] = input.value; changed(); }; }
    return make("label", "field", label, input);
  }));
  bar.onsubmit = e => e.preventDefault(); paint();
  return [bar, count, rows];
}

// ---- The words: concepts by languages
async function concepts(box, desk) {
  const { call, make, address } = desk, { concepts: all, languages, reviews } = await call("words_list"), codes = Object.keys(languages);
  const teams = [...new Set(all.map(c => c.department))].sort();
  box.append(heading(desk, "", "Words of customers", "What customers call each thing. The assistant reads them to know what they are talking about, so write them as customers do, misspelled too.", languages, reviews),
    make("div", "stack", ...listed(desk, { all, one: "concept", none: "This company has no concepts yet.", cls: "terms",
      filters: [["words", "Search"], ["department", "Department", [["", "All"], ...teams.map(t => [t, t])]], ["language", "Language", [["", "All"], ...codes.map(x => [x, languages[x]])]]],
      fits: (c, f) => (!f.department || c.department === f.department) && (!f.words || plain([c.name, ...(f.language ? c.words[f.language] : Object.values(c.words).flat())].join(" ")).includes(plain(f.words.trim()))),
      heads: f => ["Concept", ...(f.language ? [f.language] : codes).map(x => languages[x])],
      row: (c, f) => [[link(c.name, address(path("concept", c.id))), ...(Object.keys(c.drafts).length ? [make("span", "tag wait", "In a draft")] : [])], ...(f.language ? [f.language] : codes).map(x => { const s = make("span", "", c.words[x].join(", ")); s.lang = x; return s; })] })));
}

async function concept(box, desk, id) {
  const { call, make, address, say, alive } = desk, got = await call("words_list"), c = got.concepts.find(x => x.id === id);
  if (!c) { box.append(crumbs(desk), make("div", "head", make("h1", "", "This concept is not there")), make("div", "empty", make("p", "", "It may have been removed."), link("See all the words", address("/words"), "button"))); return; }
  box.append(make("div", "", crumbs(desk), make("div", "head", make("div", "", make("h1", "", `Words for «${c.name}»`), make("p", "note", `${c.department}. The first word of each language is also the name that customers read when the assistant asks them to confirm something.`)), link("See the concept", address(`/content/concept/${encodeURIComponent(id)}`), "button"))),
    make("div", "stack wide", ...(got.write ? [] : [make("p", "notice", "You can read them. To change them you need a permission to propose changes.")]), ...Object.keys(got.languages).map(language => one(language))));

  function one(language) {
    const at = `words.${id}.${language}`, name = got.languages[language], published = c.words[language], drafts = c.drafts[language] ?? []; let was = open(drafts) ?? published, now = [...was], turn = 0;
    const chips = make("div", "row"), input = make("input"), wrong = make("p", "wrong"), told = make("div", "stack"), add = make("button", "", "Add"), form = make("form", "row adding", make("label", "field", `Another word in ${name}`, input), add), notes = make("div", "stack", ...others(desk, drafts));
    input.maxLength = 60; input.lang = language; input.autocapitalize = "off"; input.spellcheck = false; wrong.setAttribute("role", "alert"); told.setAttribute("aria-live", "polite");
    const save = button("Save in a draft", async () => {
      save.disabled = true; wrong.textContent = "";
      try { const r = await call("words_put", { path: at, value: now, was }); was = r.value; now = [...was]; notes.replaceChildren(saved(desk, r.draft)); paint(); say("Saved in your draft."); notes.querySelector("a")?.focus(); }
      catch (e) { wrong.textContent = e.status === 409 ? `${e.message} Open the page again to see how it is now.` : e.message; }
      save.disabled = false;
    }, "main"), back = button("Leave them as they were", () => { now = [...was]; paint(); input.focus(); }, "plain"), acts = make("div", "row", save, back);
    function paint() {
      chips.replaceChildren(...now.map(w => {
        const fresh = !published.includes(w); if (!got.write) return Object.assign(make("span", "tag", w), { lang: language });
        const b = button(w, () => { now = now.filter(x => x !== w); paint(); input.focus(); }, `chip${fresh ? " fresh" : ""}`); b.lang = language; b.setAttribute("aria-label", `Remove ${w}${fresh ? ", new" : ""}`); return b;
      }), ...(now.length ? [] : [make("span", "note", "None")]));
      acts.hidden = same(now, was); look();
    }
    async function look() {
      const mine = ++turn; if (same(now, published)) { told.replaceChildren(); wrong.textContent = ""; return; }
      try {
        const r = await call("words_check", { path: at, value: now }); if (mine !== turn || !alive()) return;
        wrong.textContent = r.wrong ?? ""; save.disabled = !!r.wrong;
        told.replaceChildren(...r.also.map(x => make("p", "notice", x)), make("h3", "", "What the assistant will read of it"), make("div", "versus", make("div", "", make("h4", "", "Now"), make("p", "said-text", r.before)), make("div", "", make("h4", "", "With the change"), make("p", "said-text", r.after))));
      } catch (e) { if (mine === turn) wrong.textContent = e.message; }
    }
    form.onsubmit = e => { e.preventDefault(); const w = input.value.trim().replace(/\s+/g, " "); if (!w) return; if (now.some(x => x.toLowerCase() === w.toLowerCase())) { wrong.textContent = `“${w}” is already here.`; return; } now.push(w); input.value = ""; paint(); say(`${w} added. It is not saved yet.`); input.focus(); };
    paint();
    const section = make("section", "panel", make("div", "row", make("h2", "", name), link("Versions", address(`/versions/document/${encodeURIComponent(at)}`), "push")), notes, chips, ...(got.write ? [form, wrong, told, acts] : [])); section.id = language;
    section.querySelector("a.push").setAttribute("aria-label", `Versions of the words in ${name}`);
    return section;
  }
}

// ---- The fixed texts
async function texts(box, desk) {
  const { call, make, address } = desk, { texts: all, languages, original, reviews } = await call("words_texts"), codes = Object.keys(languages).filter(x => x !== original), groups = [...new Set(all.map(t => t.group))];
  const counted = t => { const n = {}; for (const [x, s] of Object.entries(t.states)) if (x !== original) n[s] = (n[s] ?? 0) + 1; return ["changed", "ai", "signed", "reviewed"].filter(s => n[s]).map(s => make("span", STATE[s][1], `${n[s]} ${SHORT[s][0].toLowerCase()}${SHORT[s].slice(1)}`)); };
  box.append(heading(desk, "texts", "Fixed texts", `What the program says word for word. ${languages[original]} is the original. The others are used although nobody has reviewed them.`, languages, reviews),
    make("div", "stack", ...listed(desk, { all: [...all].sort((a, b) => b.emergency - a.emergency), one: "text", none: "This company has no fixed texts.", cls: "fixed",
      filters: [["words", "Search"], ["group", "Where", [["", "Everywhere"], ...groups.map(g => [g, g])]], ["language", "Language", [["", "All"], ...codes.map(x => [x, languages[x]])]], ["state", "State", [["", "Any"], ...Object.entries(SHORT)]]],
      fits: (t, f) => (!f.group || t.group === f.group) && (!f.words || plain(`${t.name} ${t.original} ${t.seen}`).includes(plain(f.words.trim()))) && (!f.language || f.language in t.states)
        && (!f.state || (f.language ? t.states[f.language] === f.state : Object.values(t.states).includes(f.state))),
      heads: f => ["Text", "The original", "Where it is seen", f.language ? languages[f.language] : "The other languages"],
      row: (t, f) => [[link(t.name, address(path("text", t.id))), ...(t.emergency ? [make("span", "tag bad", "Emergency")] : []), ...(t.drafts.length ? [make("span", "tag wait", "In a draft")] : [])], filled(desk, t.original), make("span", "note", t.seen),
        f.language ? make("span", STATE[t.states[f.language]][1], SHORT[t.states[f.language]]) : Object.keys(t.states).length > 1 ? make("div", "row", ...counted(t)) : make("span", "note", "Only for the staff")] })));
}

async function text(box, desk, id) {
  const { call, make, address, say } = desk, t = await call("words_text", { text: id });
  box.append(make("div", "", crumbs(desk, "Fixed texts", "/words/texts"), make("div", "head", make("div", "", make("h1", "", t.name), make("p", "note", `${t.seen}. ${t.department} looks after it.`), ...(t.emergency ? [make("p", "row", make("span", "tag bad", "Emergency"), make("span", "note", "Any change is high risk. It is used although nobody has reviewed it."))] : [])))),
    make("div", "stack wide", ...(t.asked.length ? [asked()] : []), ...t.languages.map(one)));
  function asked() {
    return make("section", "panel", make("h2", "", "Somebody does not understand the original"), make("ul", "rows", ...t.asked.map(q => make("li", "stack tight", make("p", "", `“${q.note}”`), make("p", "note", `${q.by}, who reviews ${q.language}, on ${day(q.at)}`), make("p", q.answer ? "" : "note", q.answer ? `${q.answered_by} answered: “${q.answer}”` : "No answer yet.")))));
  }
  function one(x) {
    const area = make("div", "stack tight"), first = x.id === t.original, said = filled(desk, x.text), wrong = make("p", "wrong"), notes = make("div", "stack", ...others(desk, x.drafts)); said.lang = x.id; wrong.setAttribute("role", "alert");
    let was = open(x.drafts) ?? x.text;
    const change = button(first ? "Change the original" : "Change it", () => {
      const w = writer(desk, { path: x.path, value: was, was, name: `${t.name}, in ${x.name}`, blanks: t.blanks, note: first && t.languages.length > 1 ? `When it is published, the other ${t.languages.length - 1} are left as “The original has changed” until somebody reviews them.` : "" },
        (draft, value) => { was = value; notes.replaceChildren(saved(desk, draft)); close(); notes.querySelector("a")?.focus(); }, close);
      area.replaceChildren(w.node); w.focus();
    });
    const well = button("Well said", async () => {
      well.disabled = true; wrong.textContent = "";
      try { await call("words_say", { path: x.path, said: x.text, original: t.languages[0].text }); say("Noted. Thank you."); const now = (await call("words_text", { text: id })).languages.find(l => l.id === x.id); Object.assign(x, now); state.replaceChildren(known(desk, x)); close(); change.isConnected && change.focus(); }
      catch (e) { wrong.textContent = e.message; well.disabled = false; }
    }), state = make("div", "", known(desk, x));
    for (const [b, does] of [[change, "Change the text"], [well, "Well said"]]) if (!first) b.setAttribute("aria-label", `${does} in ${x.name}`);
    function close() { const all = [...(x.review && x.state !== "reviewed" ? [well] : []), ...(x.write ? [change] : [])]; area.replaceChildren(...(all.length ? [make("div", "row", ...all)] : [])); if (x.write) change.focus({ preventScroll: true }); }
    close(); change.blur();
    const history = link("Versions", address(`/versions/document/${encodeURIComponent(x.path)}`), "push"); history.setAttribute("aria-label", `Versions in ${x.name}`);
    const section = make("section", "panel", make("div", "row", make("h2", "", x.name), history), state, said, notes, area, wrong); section.id = x.id; return section;
  }
}

// ---- Reviewing a language, one by one
async function review(box, desk, language) {
  const { call, make, address, say, alive } = desk, [data, all] = await Promise.all([call("words_review", { language }), call("words_texts")]), page = make("div", "stack");
  const left = data.left, total = left.length + data.done; let n = 0, done = data.done, last = null;
  box.append(heading(desk, language, `Review ${data.name}`, `Each text beside its original. What is said in an emergency comes first, and then what is out of date.`, all.languages, all.reviews), ...(data.may ? [] : [make("p", "notice", `Only a reviewer of ${data.name} can say whether a text is right.`)]), page);

  function paint(focus) {
    const x = left[n];
    if (!x) {
      page.replaceChildren(...(last ? [last] : []), make("div", "empty", make("p", "", left.length ? `You have seen them all. ${many(left.filter(y => !y.finished).length, "text")} of ${data.name} ${left.filter(y => !y.finished).length === 1 ? "is" : "are"} still without a review.` : `Nothing is left to review in ${data.name}.`), ...(left.some(y => !y.finished) ? [button("See those that are left", () => { next(-1); })] : [link("See the fixed texts", address("/words/texts"), "button")])));
      if (focus) page.querySelector("button, a")?.focus(); return;
    }
    const wrong = make("p", "wrong"), area = make("div", "stack tight"), title = make("h2", "", x.name), draft = open(x.drafts); wrong.setAttribute("role", "alert"); title.tabIndex = -1;
    const original = filled(desk, x.original, "said-text large"), said = filled(desk, x.text, "said-text large"); original.lang = all.original; said.lang = language;
    const well = button("Well said", async () => {
      ways(true); wrong.textContent = "";
      try { await call("words_say", { path: x.path, said: x.text, original: x.original }); x.finished = true; done++; last = null; say("Noted."); next(1); } catch (e) { wrong.textContent = e.message; ways(false); }
    }), other = button("I would say it like this", () => { const w = writer(desk, { path: x.path, value: draft ?? x.text, was: draft ?? x.text, name: `${x.name}, in ${data.name}`, blanks: x.blanks }, id => { x.finished = !!id; if (id) x.drafts = [{ id, mine: true, state: "open", by: desk.me.name, value: "" }]; last = saved(desk, id); next(1); }, shut); area.replaceChildren(w.node); w.focus(); }),
      lost = button("I do not understand the original", () => {
        const why = make("textarea"), send = make("button", "main", "Send the question"), form = make("form", "stack tight", make("label", "field", "What is not clear", why, make("small", "", "The department that looks after the original gets it.")), make("div", "row", send, button("Cancel", shut, "plain")));
        why.rows = 2; why.maxLength = 1000; why.required = true; area.replaceChildren(form); why.focus();
        form.onsubmit = async e => { e.preventDefault(); send.disabled = true; wrong.textContent = ""; try { const r = await call("words_ask", { path: x.path, note: why.value }); x.asked = { note: why.value }; last = make("div", "notice good", make("p", "", `Sent to ${r.department}.`)); say("Sent."); next(1); } catch (y) { wrong.textContent = y.message; send.disabled = false; } };
      });
    const ways = off => { for (const b of [well, other, lost]) b.disabled = off; }, shut = () => { area.replaceChildren(); ways(false); other.focus(); };
    const go = (name, step, off) => { const b = button(name, () => { last = null; next(step); }, "plain"); b.disabled = off; return b; };
    page.replaceChildren(...(last ? [last] : []), make("section", "panel reviewing", make("div", "row", make("p", "note", `${done} of ${total} reviewed. This is number ${n + 1} of the ${left.length} that were left.`), make("div", "row push", go("Previous", -1, n === 0), go("Leave it for later", 1, false))),
      make("div", "row", title, ...(x.emergency ? [make("span", "tag bad", "Emergency")] : [])), make("p", "note", `${x.seen}.`), make("div", "versus", make("div", "", make("h3", "", all.languages[all.original]), original), make("div", "", make("h3", "", data.name), said, known(desk, x))),
      ...others(desk, x.drafts.filter(d => d.value)), ...(x.asked ? [make("p", "notice", x.asked.answer ? `Somebody asked: “${x.asked.note}” ${x.asked.answered_by} answered: “${x.asked.answer}”` : `Somebody has asked about the original: “${x.asked.note}” There is no answer yet.`)] : []),
      ...(data.may ? [make("div", "row ways", well, other, lost), area, wrong] : [])));
    if (focus) { title.focus({ preventScroll: true }); say(`${x.name}. ${n + 1} of ${left.length}`); }
  }
  function next(step) {     // those that are finished are not shown again
    if (!alive()) return;
    let to = n + step; if (n >= left.length && step < 0) to = left.findIndex(y => !y.finished);
    while (step > 0 && left[to]?.finished) to++;
    n = Math.max(0, to); paint(true);
  }
  paint();
}
