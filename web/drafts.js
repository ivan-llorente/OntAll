// Changing the content in a draft, that customers do not see: /drafts (the list), /drafts/new, /drafts/<id>/check (in drafts-check.js) and /drafts/<id>, with ?kind= and &card= for one of its pieces.
// What is typed is kept here and saved by itself a second later. Nothing on the page is painted again while somebody types: only what is said about it.
import { improve } from "./drafts-test.js";
import { signature } from "./drafts-ask.js";
import { show as check } from "./drafts-check.js";
import { dates } from "./review-dates.js";
import { wish } from "./drafts-propose.js";
import { organise, steps } from "./drafts-organise.js";
import { button, facts, fold, link, marked, sort, words } from "./parts.js";

const WAIT = 1000, OWN = "by_market.";
const STATE = { published: ["Published", "tag good"], changed: ["Draft: customers do not see it", "tag wait"], new: ["New: customers do not see it", "tag wait"], removed: ["Removed in this draft", "tag bad"] };
const LONG = ["answer", "say", "internal", "definition", "description", "covers"];
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const clock = at => new Date(at).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
const day = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const and = names => new Intl.ListFormat("en-GB").format(names);
const many = (n, word) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;
const stash = { get: k => { try { return JSON.parse(sessionStorage.getItem(k)); } catch { return null; } }, set: (k, v) => { try { v ? sessionStorage.setItem(k, JSON.stringify(v)) : sessionStorage.removeItem(k); } catch { /* not kept */ } } };

export async function show(box, desk, id, inside) {
  return id && inside === "check" ? check(box, desk, id) : id && inside === "reorganise" ? organise(box, desk, Number(id)) : !id ? list(box, desk) : id === "new" ? write(box, desk) : edit(box, desk, Number(id));
}

function crumbs({ make, address }, ...more) {
  const trail = make("nav", "crumbs", link("Content", address("/content")), link("Drafts", address("/drafts")), ...more); trail.setAttribute("aria-label", "Where you are");
  return trail;
}

// ---- The list
async function list(box, { call, make, address, move, say }) {
  const mine = new URLSearchParams(location.search).get("whose") !== "all", rows = make("div", "stack wide");
  const tabs = make("div", "tabs", ...[["Yours", true], ["Everybody's", false]].map(([text, value]) => { const b = button(text, () => paint(value)); b.dataset.mine = value; return b; }));
  async function paint(only) {
    const { drafts } = await call("draft_list", { mine: only });
    for (const b of tabs.children) b.setAttribute("aria-pressed", b.dataset.mine === String(only));
    move("/drafts", { whose: only ? "" : "all" });
    const cell = (name, x) => { const td = make("td", "", x); td.dataset.of = name; return td; };
    const head = make("tr", "", ...["Draft", "By", "Pieces changed", "Last change"].map(x => { const th = make("th", "", x); th.scope = "col"; return th; }));
    rows.replaceChildren(drafts.length ? make("div", "table", make("table", "", make("thead", "", head), make("tbody", "", ...drafts.map(d => {
      const th = make("th", "title", link(d.title, address(`/drafts/${d.id}`)), ...(d.state === "open" ? [] : [make("span", "tag wait", { in_review: "Waiting for a signature", returned: "Sent back", scheduled: d.on ? `Signed, for ${day(`${d.on}T12:00`)}` : "Signed, not published yet" }[d.state])])); th.scope = "row";
      return make("tr", "", th, cell("By", d.mine ? "You" : d.author || "The AI"), cell("Pieces changed", String(d.pieces)), cell("Last change", day(d.updated)));
    })))) : make("div", "empty", make("p", "", only ? "You have no drafts. Open any piece of the content and press Change." : "Nobody has a draft now."), link("See the content", address("/content"), "button")));
    say(many(drafts.length, "draft"));
  }
  box.append(make("div", "", crumbs({ make, address }), make("div", "head", make("div", "", make("h1", "", "Drafts"), make("p", "note", "Changes that customers do not see yet.")), make("div", "row", link("Inbox", address("/inbox"), "button"), link("Write a new one", address("/drafts/new"), "button main")))), tabs, rows);
  await paint(mine);
}

// ---- A new article or topic
async function write(box, { call, make, address, visit, options, say }) {
  const asked = Object.fromEntries(new URLSearchParams(location.search));
  const start = await call("content_tree", asked.topic ? { at: { kind: "topic", id: asked.topic } } : {});
  const kind = make("select"), team = make("select"), topic = make("select"), name = make("input"), said = make("p", "wrong"), go = make("button", "main", "Start writing");
  const inTopic = make("label", "field", "Topic", topic), called = make("label", "field", "", name), help = make("small");
  options(kind, start.made ? [["article", "An article"]] : [["article", "An article: a question and its answer"], ["topic", "A topic: a group of articles"]], !start.made && asked.kind === "topic" ? "topic" : "article");
  options(team, start.departments.map(d => [d.id, d.name]), (start.departments.find(d => asked.topic && d.open) || start.departments[0]).id);
  name.maxLength = 300; name.required = true;
  async function topics(chosen) {
    const all = [];
    for (let page = 0, total = 1; all.length < total && page < 40; page++) { const got = await call("content_tree", { department: team.value, page }); total = got.total; all.push(...got.items); if (!got.items.length) break; }
    options(topic, all.map(t => [t.id, t.name]), all.some(t => t.id === chosen) ? chosen : all[0]?.id ?? "");
  }
  function paint() {
    const article = kind.value === "article"; inTopic.hidden = !article;
    help.textContent = article ? "As a customer would ask it. Its address comes from these words and does not change afterwards." : "Its address comes from these words and does not change afterwards.";
    called.replaceChildren(article ? "Question that it answers" : "Name of the topic", name, help);
  }
  kind.onchange = paint; team.onchange = () => topics().catch(e => { said.textContent = e.message; say(e.message); });
  const form = make("form", "stack boxed narrow", make("label", "field", "What to write", kind), make("label", "field", "Department", team), inTopic, called, said, make("div", "row", go));
  form.onsubmit = async e => {
    e.preventDefault(); go.disabled = true; said.textContent = "";
    try {
      const into = asked.draft ? { id: Number(asked.draft), revision: (await call("draft_get", { id: Number(asked.draft) })).draft.revision } : {};
      const made = await call("draft_new", { kind: kind.value, name: name.value, ...(kind.value === "article" ? { topic: topic.value } : { department: team.value }), ...into });
      visit(`/drafts/${made.id}`, { kind: made.kind, card: made.card });
    } catch (x) { go.disabled = false; said.textContent = x.message; say(x.message); }
  };
  paint(); await topics(asked.topic);
  box.append(make("div", "", crumbs({ make, address }, ...(asked.draft ? [link("This draft", address(`/drafts/${asked.draft}`))] : [])), make("div", "head", make("div", "", make("h1", "", "Write a new one"), make("p", "note", "It goes to a draft. Customers do not see it.")))), form);
}

// ---- One draft
async function edit(box, desk, id) {
  const { call, make, address, visit, options, say, alive } = desk;
  const asked = Object.fromEntries(new URLSearchParams(location.search));
  const page = asked.kind && asked.card ? { kind: asked.kind, card: asked.card } : undefined;
  const change = asked.edit === "1";     // it waits for a signature, and somebody has said that they want to change it
  let data = await call("draft_get", { id, edit: change, ...(page ? { page } : {}) });
  const at = data.piece ? { kind: data.piece.kind, card: data.piece.id } : page;
  const bodies = new Map();     // what is on the screen, by piece: body, and base, the last one that the server had
  const key = p => `${p.kind}/${p.id}`, kept = p => `draft-${desk.company}-${desk.me.id}-${id}-${key(p)}`;
  const top = make("div", "stack"), heads = make("div"), main = make("div", "stack wide"), side = make("aside", "stack wide"), saved = make("span", "note");
  let watch = [], timer = null, chain = Promise.resolve(), clash = null, failed = false, apart = null;

  const link_ = (p, text) => link(text ?? p.name, address(`/drafts/${id}`, { kind: p.kind, card: p.id ?? p.card, edit: change && data.draft.waits ? 1 : "" }));
  const shown = () => [data.topic, data.piece].filter(Boolean);
  const status = text => { saved.textContent = text; };
  const waiting = () => [...bodies.values()].some(b => b.dirty);

  // ---- Saving, one thing at a time and in order
  function sync() { for (const p of shown()) bodies.set(key(p), { piece: p, body: structuredClone(p.body), base: p.body, dirty: false }); }
  function touched(p) {
    const b = bodies.get(key(p)); b.dirty = true; failed = false; clearTimeout(timer);
    if (!clash) { status("Not saved yet"); timer = setTimeout(flush, WAIT); }
  }
  function flush() { clearTimeout(timer); return chain = chain.then(saveAll); }
  async function saveAll() {
    for (const b of bodies.values()) {
      if (clash || !b.dirty) continue;
      status("Saving…"); b.dirty = false;
      try { await saveOne(b, true); } catch (e) {
        b.dirty = true; stash.set(kept(b.piece), b.body);
        if (e.status === 409) { clash = { of: b, now: e.now }; conflict(); } else { failed = true; paintTop(e.message, e.field, b); }
        return;
      }
    }
    if (!waiting()) status(data.pieces.length ? `Saved ${clock(data.draft.updated)}` : "Nothing changed");
  }
  async function saveOne(b, again, first) {
    const { kind, id: card } = b.piece, before = first ?? data.draft.revision;
    try {
      data = await call("draft_put", { id, revision: b.stale ?? data.draft.revision, kind, card, body: b.body, page: at });
    } catch (e) {
      if (e.status !== 409 || !again || b.stale !== undefined || !same(e.now.body, b.base)) throw e;
      data.draft.revision = e.now.revision;     // they changed another piece of the draft: there is nothing to choose
      return saveOne(b, false, before);
    }
    failed = false; stash.set(kept(b.piece), null);
    let theirs = false;     // the other piece of the page, if somebody else changed it: it is shown, or asked about if something was being typed there
    for (const p of shown()) {
      const x = bodies.get(key(p)); if (!x) continue;
      x.piece = p;
      if (x !== b && !same(x.base, p.body)) { if (x.dirty) { x.stale ??= before; continue; } x.body = structuredClone(p.body); theirs = true; }
      x.base = p.body;
    }
    theirs ? repaint() : refresh();
  }
  /** Something that is not typing: it changes the draft, and the page is painted again */
  async function act(name, args, focus, done) {
    await flush();
    if (clash || failed) return say("First settle what is above.");
    try {
      const reply = await call(name.includes("_") ? name : `draft_${name}`, { id, revision: data.draft.revision, page: at, ...args });
      if (done && done(reply)) return;
      data = reply; sync(); render(focus); status(`Saved ${clock(data.draft.updated)}`);
    } catch (e) {
      if (e.status === 409) { data = await call("draft_get", { id, edit: change, page: at }); sync(); render(); }
      paintTop(e.status === 409 && !name.includes("_") ? `${e.message} This is how it is now. Do it again if you still want to.` : e.message);
    }
  }

  // Two people wrote the same piece: both texts, and one to choose for each part
  const part = (body, f) => f.startsWith(OWN) ? [body.markets?.includes(f.slice(OWN.length)) ?? true, body.by_market?.[f.slice(OWN.length)] ?? {}] : body[f];
  function take(body, from, f) {
    if (!f.startsWith(OWN)) { f in from ? body[f] = structuredClone(from[f]) : delete body[f]; return; }
    const m = f.slice(OWN.length), [exists, own] = part(from, f), there = Object.keys(data.markets).filter(x => x === m ? exists : body.markets?.includes(x) ?? true);
    body.markets = there; body.by_market = { ...body.by_market }; delete body.by_market[m];
    if (Object.keys(own).length) body.by_market[m] = structuredClone(own);
  }
  function conflict() {
    const { of: b, now } = clash, who = now.by === desk.me.id ? "You" : now.name || "Somebody", theirs = now.by === desk.me.id ? "The other window's" : `${who}'s`, chosen = {};
    if (!alive()) return;
    const rows = now.differences.map((d, n) => {
      const mine = !same(part(b.body, d.field), part(b.base, d.field)); chosen[d.field] = mine;
      const option = (text, value, body) => {
        const input = make("input"); input.type = "radio"; input.name = `clash-${n}`; input.checked = value === mine; input.onchange = () => { chosen[d.field] = value; };
        return make("div", "", make("label", "check", input, text), body);
      };
      const set = make("fieldset", "", make("legend", "", d.name), make("div", "versus", option(theirs, false, marked(d.theirs, "mark")), option("Yours", true, marked(d.yours, "mark"))));
      return set;
    });
    const go = button("Save what I have chosen", () => {
      const merged = structuredClone(now.body ?? b.body);
      for (const [f, mine] of Object.entries(chosen)) if (mine) take(merged, b.body, f);
      b.body = merged; b.base = now.body; b.dirty = true; delete b.stale; data.draft.revision = now.revision; clash = null; render(); flush();
    }, "main");
    const panel = make("section", "boxed stack clash", make("h2", "", `${who} changed this draft ${now.by === desk.me.id ? "in another window " : ""}at ${clock(now.at)}`), make("p", "", "Your text is not lost. Choose which one stays in each part."), ...rows, go);
    panel.tabIndex = -1; status("Not saved: choose above"); top.replaceChildren(panel); panel.focus(); panel.scrollIntoView({ block: "center" }); say(panel.querySelector("h2").textContent);
  }

  // ---- What is said about each part, which changes without touching what is being typed
  function about(p, f, extra) {     // f: a field, or by_market.IE
    const box = make("div", "about");
    let open = false, was = null;
    watch.push(() => {
      const now = bodies.get(key(p))?.piece; if (!now) return;
      const change = now.changes.find(c => c.field === f), wrong = data.problems.filter(x => x.kind === p.kind && x.card === p.id && x.field === f);
      const gaps = now.gaps.filter(g => g.field === f), notes = now.notices.filter(n => n.field === f), next = JSON.stringify([change, wrong, gaps, notes]);
      if (extra) extra(wrong.length > 0);
      if (next === was) return; was = next;
      const inside = wrong.map(x => make("p", "wrong", x.text));
      for (const g of gaps) inside.push(make("div", "notice", make("p", "", g.text), button("Add the source", () => { const to = document.getElementById(`${p.kind}-${f.startsWith(OWN) ? `${f}-source` : "source"}`); to?.querySelector("input,button")?.focus(); })));
      for (const n of notes) inside.push(make("p", "note", n.text));
      if (change) {
        const both = fold("Compare", make("div", "versus", make("div", "", make("h4", "", "Before"), marked(change.before, "del")), make("div", "", make("h4", "", "After"), marked(change.after, "ins"))));
        both.open = open; both.ontoggle = () => { open = both.open; };
        const may = f.startsWith(OWN) ? now.can.markets.includes(f.slice(OWN.length)) : now.can.common, back = button("Undo", () => act("undo", { kind: p.kind, card: p.id, field: f }, `${p.kind}-${f}`), "plain");
        back.setAttribute("aria-label", `Undo ${change.name}`);
        inside.push(make("div", "row", make("span", "tag wait", "Changed"), ...(may ? [back] : [])), both);
      }
      box.replaceChildren(...inside);
    });
    return box;
  }

  // ---- The fields, one for each type of model.yaml. `target` is the card, or what a country changes in it
  function control(p, field, target, may, path) {
    const f = field.name, name = `${p.kind}-${path || f}${path ? `-${f}` : ""}`, wanted = field.wanted, change = value => { target[f] = value; touched(p); };
    const choices = kind => data.choices[kind] || [];
    const box = (first, ...more) => { const w = make("div", "stack tight", first, ...more); w.id = name; return w; };
    const label = field.label + (field.internal ? " (internal: customers never see it)" : "");
    const group = (...inside) => { const set = make("fieldset", "", make("legend", "", label), ...inside); set.disabled = !may; set.id = name; return set; };
    if (wanted === "text" || wanted === "list") {
      const long = wanted === "list" || LONG.includes(f), input = make(long ? "textarea" : "input"), help = make("small", "", wanted === "list" ? "One on each line. " : "");
      input.value = wanted === "list" ? (target[f] || []).join("\n") : target[f] ?? ""; input.readOnly = !may; input.maxLength = 10000;
      if (long) input.rows = Math.min(12, Math.max(2, Math.ceil(input.value.length / 75), input.value.split("\n").length));
      input.oninput = () => change(wanted === "list" ? input.value.split("\n") : input.value);
      const said = p.kind === "topic" && f === "covers" ? `It is what the assistant reads to decide which topic to open. ${data.piece?.topic ? `${many(data.piece.topic.articles, "article")} share${data.piece.topic.articles === 1 ? "s" : ""} it.` : ""}`
        : p.kind === "article" && f === "questions" ? data.sees?.own && data.sees.listed ? "They help to understand the article once it is open. They do not change which topic is chosen." : "They help to understand the article once it is open. They also help to find the topic." : "";
      help.append(said);
      const whole = box(make("label", "field", label, input, ...(help.textContent ? [help] : [])));
      if (p.kind !== "topic" && ["answer", "say", "description"].includes(f) && may) whole.append(gap(input));
      whole.invalid = on => on ? input.setAttribute("aria-invalid", "true") : input.removeAttribute("aria-invalid");
      return whole;
    }
    if (wanted.startsWith("ref ")) {
      const select = make("select"); options(select, choices(wanted.slice(4)).map(c => [c.id, c.name]), target[f]); select.disabled = !may; select.onchange = () => change(select.value);
      return box(make("label", "field", label, select));
    }
    if (wanted.startsWith("refs ")) {
      const all = choices(wanted.slice(5)), chips = make("div", "row"), select = make("select"), set = group(chips, ...(may ? [select] : []));
      select.setAttribute("aria-label", `Add to ${field.label}`);
      const paint = () => {
        const has = target[f] || [];
        chips.replaceChildren(...has.map(x => {
          const text = all.find(c => c.id === x)?.name ?? "One that is no longer there"; if (!may) return make("span", "tag", text);
          const b = button(text, () => { change(has.filter(y => y !== x)); paint(); select.focus(); }, "chip"); b.setAttribute("aria-label", `Remove ${text}`); return b;
        }), ...(has.length ? [] : [make("span", "note", "None")]));
        options(select, [["", "Add one…"], ...all.filter(c => !has.includes(c.id)).map(c => [c.id, c.name])], "");
      };
      select.onchange = () => { if (select.value) { change([...(target[f] || []), select.value]); paint(); } }; paint();
      return set;
    }
    // Rows of several texts: a map, relations or sources
    const kinds = {
      map: { cells: ["Name", "Value"], add: "Add a line", read: () => Object.entries(target[f] || {}).map(([k, v]) => [words(k), String(v)]), save: rows => Object.fromEntries(rows.filter(r => r[0].trim()).map(r => [r[0], r[1]])) },
      relations: { cells: ["How", "With"], add: "Add a relation", read: () => (target[f] || []).map(r => [r.verb, r.to]), save: rows => rows.filter(r => r[0].trim() && r[1]).map(r => ({ verb: r[0], to: r[1] })) },
      opening: { cells: ["Days, such as: mon, tue, wed", "From", "To", "Open on public holidays? yes or no"], add: "Add hours", read: () => (target[f] || []).map(x => [x.days.join(", "), x.from, x.to, x.holidays ? "yes" : "no"]),
        save: rows => rows.filter(r => r.some(x => x.trim())).map(r => ({ days: r[0].split(/[\s,]+/).filter(Boolean), from: r[1], to: r[2], ...(/^y/i.test(r[3].trim()) ? { holidays: true } : {}) })) },
      source: { cells: ["Document or address", "Which sentence it proves", "What the source says"], add: "Add a source", read: () => (typeof target[f] === "string" ? [[target[f], "", ""]] : (target[f] || []).map(x => [x.where, x.proves || "", x.sentence || ""])),
        save: rows => rows.filter(r => r[0].trim()).map(r => Object.fromEntries([["where", r[0]], ["proves", r[1]], ["sentence", r[2]]].filter(x => x[1].trim()))) } }[wanted];
    const lines = make("div", "stack"), rows = kinds.read();
    const keep = () => change(kinds.save(rows));
    function line(row) {
      const inputs = kinds.cells.map((text, n) => {
        const pick = wanted === "relations" && n === 1, input = make(pick ? "select" : "input");
        if (pick) options(input, [["", "Choose…"], ...choices("concept").map(c => [c.id, c.name])], row[n]); else { input.value = row[n]; input.maxLength = 2000; }
        input[pick ? "onchange" : "oninput"] = () => { row[n] = input.value; keep(); };
        return make("label", "field", text, input);
      });
      const out = button("Remove", () => { rows.splice(rows.indexOf(row), 1); whole.remove(); keep(); more.focus(); }, "plain"); out.setAttribute("aria-label", `Remove ${row[0] || "this line"}`);
      const whole = make("div", `line cells-${kinds.cells.length}`, ...inputs, ...(may ? [out] : []));
      return whole;
    }
    const more = button(kinds.add, () => { const row = kinds.cells.map(() => ""); rows.push(row); const added = line(row); lines.append(added); added.querySelector("input").focus(); });
    lines.append(...rows.map(line));
    return group(...(rows.length ? [] : may ? [] : [make("p", "note", "None")]), lines, ...(may ? [more] : []));
  }
  function gap(input) {     // the fact that is missing goes in the text, where it will be
    const what = make("input"), put = button("Put it in the text", insert), ask = make("div", "row gap", make("label", "field", "What is missing?", what), put), begin = button("I am missing a fact", () => { ask.hidden = !ask.hidden; begin.setAttribute("aria-expanded", !ask.hidden); if (!ask.hidden) what.focus(); }, "plain");
    let where = null; input.onblur = () => { where = [input.selectionStart, input.selectionEnd]; };
    ask.hidden = true; begin.setAttribute("aria-expanded", "false"); what.maxLength = 200; what.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); insert(); } };
    function insert() {
      const text = `[Missing: ${what.value.replaceAll("]", ")").trim()}]`, [from, to] = where ?? [input.value.length, input.value.length], space = from && !/\s$/.test(input.value.slice(0, from)) ? " " : "";
      input.setRangeText(space + text, from, to, "end"); what.value = ""; ask.hidden = true; begin.setAttribute("aria-expanded", "false"); input.focus(); input.oninput();
    }
    return make("div", "", begin, ask);
  }
  function field(p, f, target, may, path) {
    const c = control(p, f, target, may, path);
    return path ? c : make("div", "stack tight", c, about(p, f.name, c.invalid));
  }

  // ---- By country: what it changes there, or that it does not exist
  function countries(p) {
    const body = bodies.get(key(p)).body, names = data.markets, codes = Object.keys(names), article = p.kind === "article", what = article ? "answer" : "text";
    const exists = () => body.markets ?? codes, panel = make("section", "panel"), dl = make("dl", "facts countries");
    const there = codes.filter(m => exists().includes(m)), own = there.filter(m => Object.keys(body.by_market?.[m] ?? {}).length);
    panel.append(make("h2", "", "By country"), make("p", "note", !own.length && there.length === codes.length ? `The same ${what} in the ${codes.length} countries.` : `The common ${what} is used in ${there.length > own.length ? and(there.filter(m => !own.includes(m)).map(m => names[m])) : "no country"}.`), about(p, "markets"), dl);
    const redo = (m, work) => { work(); touched(p); render(`${p.kind}-${OWN}${m}`); };
    for (const m of codes) {
      const may = p.can.markets.includes(m), inside = make("div", "stack tight"), changes = body.by_market?.[m]; inside.id = `${p.kind}-${OWN}${m}`; inside.tabIndex = -1;
      const setExists = on => { body.markets = codes.filter(x => x === m ? on : exists().includes(x)); if (body.by_market) delete body.by_market[m]; };
      if (!exists().includes(m)) inside.append(make("span", "tag", "Does not exist here"), ...(may ? [make("div", "row", button(`Make it exist in ${names[m]}`, () => redo(m, () => setExists(true))))] : []));
      else {
        const start = f => redo(m, () => { body.by_market = { ...body.by_market, [m]: { ...changes, [f]: structuredClone(body[f] ?? "") } }; });
        const missing = p.fields.filter(f => f.name !== "source" && !(f.name in (changes ?? {})) && f.name in body), row = make("div", "row");
        if (changes && Object.keys(changes).length) {
          inside.append(make("span", "tag other", article && "answer" in changes ? "Its own answer" : "Changes here"),
            ...p.fields.filter(f => f.name in changes || f.name === "source").map(f => field(p, f, changes, may, OWN + m)),
            make("p", "note", Object.values(changes).some(v => v && typeof v === "object" && !Array.isArray(v)) ? "The lines that are not here come from the common ones." : `It replaces the general ${what} completely. If the general one changes tomorrow, ${names[m]} does not change by itself.`));
          if (may) row.append(button("Go back to the common one", () => redo(m, () => { delete body.by_market[m]; })));
        } else inside.append(make("span", "tag good", article ? "Same answer" : "The same"));
        if (may) {
          if (article && !("answer" in (changes ?? {}))) row.append(button(`Give ${names[m]} its own answer`, () => start("answer")));
          else if (!article && missing.length) {
            const pick = make("select"); options(pick, [["", `Give ${names[m]} its own…`], ...missing.map(f => [f.name, f.label])], ""); pick.setAttribute("aria-label", `Give ${names[m]} its own text`); pick.onchange = () => start(pick.value); row.append(pick);
          }
          row.append(button(`It does not exist in ${names[m]}`, () => redo(m, () => setExists(false)), "plain")); inside.append(row);
        }
      }
      inside.append(about(p, OWN + m)); dl.append(make("dt", "", names[m]), make("dd", "", inside));
    }
    return panel;
  }

  // ---- Words and fixed texts: they are written in their own page
  function texts(p) {
    return make("section", "panel", make("h2", "", "What changes"), make("p", "note", "They are written in Words and texts. Each one that you save there comes to this draft if the same people sign it."),
      ...data.problems.filter(x => x.kind === p.kind).map(x => make("p", "wrong", x.text)),
      ...p.changes.map(c => {
        const back = button("Undo", () => act("undo", { kind: p.kind, card: p.id, field: c.field }, null, gone), "plain"); back.setAttribute("aria-label", `Undo ${c.name}`);
        return make("div", "stack tight", make("div", "row", make("h3", "", c.name), ...(p.undo ? [back] : [])), make("div", "versus", make("div", "", make("h4", "", "Before"), marked(c.before, "del")), make("div", "", make("h4", "", "After"), marked(c.after, "ins"))));
      }),
      ...(p.maps.length ? [make("h2", "", "What the assistant will read"), ...p.maps.map(m => make("div", "stack tight", make("h3", "", m.name), make("div", "versus", make("div", "", make("h4", "", "Now"), make("p", "said-text", m.before)), make("div", "", make("h4", "", "With the draft"), make("p", "said-text", m.after)))))] : []));
  }

  /** What customers wrote, if the draft began with what is seen in their conversations */
  function wrote(s) {
    const box = make("div", "stack tight", make("p", "note", `It began in what is seen in the conversations${s.invented ? ", which are invented" : ""}. `, link("See them", address(`/quality/${s.id}`))));
    if (s.phrases.length) { const fold = make("details", "fold", make("summary", "", `What customers wrote (${s.phrases.length})`), make("ul", "", ...s.phrases.map(p => { const li = make("li", "", `“${p.text}”`); li.lang = p.language; return li; })), make("p", "note", "These phrases are asked when the draft is tested, to see whether the assistant finds the article.")); fold.open = true; box.append(fold); }
    return box;
  }

  // ---- The page
  function paintTop(error, wrongField, b) {
    const { draft, piece } = data, said = [];
    if (error) said.push(make("div", "notice bad", make("p", "", error), ...(b && b.dirty ? [button("Try again", () => { failed = false; flush().then(() => { if (!failed && !clash) paintTop(); }); })] : [])));
    if (error && b) status("Not saved");
    if (error) say(error);
    if (apart) said.push(apart());
    if (draft.conversation) said.push(make("p", "note", "It began in ", link(`conversation ${draft.conversation}`, address(`/conversations/${draft.conversation}`)), "."));
    if (draft.signal) said.push(wrote(draft.signal));
    if (draft.goes_back) said.push(make("p", "notice", draft.goes_back.says), ...(draft.goes_back.wrong ? [make("p", "notice bad", draft.goes_back.wrong)] : []));
    if (draft.says) said.push(make("div", "notice", make("p", "", draft.state === "in_review" ? "This draft is waiting for a signature." : draft.says), ...(draft.state === "in_review" ? [link("See it as whoever signs", address(`/reviews/${id}`), "button")] : [])));
    else if (draft.waits) said.push(make("p", "notice", `This draft is waiting for a signature. If you change something, the request is withdrawn${draft.authors.includes(desk.me.name) ? "." : ", you become an author and somebody else signs."}`));
    else if (piece && piece.state !== "removed" && !piece.can.common) said.push(make("p", "notice", piece.can.markets.length && piece.kind !== "topic" ? `You can only change what is said in ${and(piece.can.markets.map(m => data.markets[m]))}. The rest is for reading.` : "You can read this draft, but not change this piece."));
    for (const p of shown()) {
      for (const o of p.others) said.push(make("p", "notice", make("span", "", `${p === piece ? "" : `Topic «${p.name}». `}${o.text} `), link("See it", address(`/drafts/${o.id}`, { kind: p.kind, card: p.id }))));
      if (p.moved) said.push(moved(p));
    }
    top.replaceChildren(...said);
  }
  function moved(p) {
    const text = (name, value) => make("div", "", make("h4", "", name), marked([value], "mark")), keep = (name, how, cls) => button(name, () => act("settle", { kind: p.kind, card: p.id, keep: how }), cls);
    return make("section", "boxed stack", make("h2", "", "The published version has changed since you began"), make("p", "", p.moved.gone ? `“${p.name}” is not published any more.` : `“${p.name}”. Nobody can sign it until you choose.`),
      ...p.moved.differences.map(d => make("div", "", make("h3", "", d.name), make("div", "versus three", text("When you began", d.began), text("Published now", d.published), text("Yours", d.yours)))),
      ...(data.draft.says ? [] : [make("div", "row", keep("Keep my changes on top of it", "mine", "main"), keep("Leave the published one", "published"))]));
  }
  function head() {
    const p = data.piece, d = data.draft;
    if (!p) return make("div", "", crumbs(desk), make("div", "head", make("div", "", make("h1", "", d.title), make("p", "note", "Nothing is left in this draft."))));
    const due = make("div"); if (p.kind !== "document" && p.state !== "new") dates(desk, p.kind, p.id, { short: true }).then(x => due.append(x));
    const line = make("p", "row"), there = p.body.markets ? and(p.body.markets.map(m => data.markets[m])) || "No country" : "All countries";
    watch.push(() => { const now = data.piece, s = STATE[now.state]; line.replaceChildren(make("span", s[1], s[0]), make("span", "note", [sort(p.kind), p.kind === "article" ? `Topic: ${data.topic?.name ?? p.topic?.name ?? "none"}` : p.department, ...(["topic", "document"].includes(p.kind) ? [] : [there])].join(". "))); });
    const undo = button(p.state === "new" ? "Take it out of the draft" : "Undo everything in this piece", () => act("undo", { kind: p.kind, card: p.id }, null, gone)), out = button(`Remove this ${p.kind}`, () => act("remove", { kind: p.kind, card: p.id }, null, refers), "danger"), row = make("div", "row");
    watch.push(() => { const now = data.piece; row.replaceChildren(...(p.kind === "document" ? [link("Words and texts", address("/words/texts"), "button")] : now.state === "new" && !data.draft.goes_back ? [] : [link("Versions", address(`/versions/${p.kind}/${encodeURIComponent(p.id)}`), "button")]), ...(p.kind === "article" && now.state !== "removed" && !data.draft.says && (now.can.common || now.can.markets.length) ? [link("Move, split or join", address(`/drafts/${id}/reorganise`, { card: p.id }), "button")] : []), ...(now.undo ? [undo] : []), ...(now.can.common && ["article", "topic"].includes(p.kind) && now.state !== "new" ? [out] : [])); });
    return make("div", "", crumbs(desk, link(d.title, address(`/drafts/${id}`))), make("div", "head", make("div", "", make("h1", "", p.name), line, due), row));
  }
  function gone(reply) {     // a new piece that was taken out leaves nothing to show here
    if (reply.piece) return false;
    const [next] = reply.pieces; visit(next ? `/drafts/${id}` : "/drafts", next ? { kind: next.kind, card: next.id } : {}); return true;
  }
  function refers(reply) {
    if (!reply.refers) return false;
    const p = data.piece, panel = make("section", "boxed stack", make("h2", "", "Something needs it"), ...(reply.refers.length ? [make("p", "", "These pieces name it, and would be left without it:"), make("ul", "", ...reply.refers.map(r => make("li", "", link_(r))), ...(reply.more ? [make("li", "", `And ${reply.more} more`)] : []))] : []),
      ...(reply.questions.length ? [make("p", "", "These test questions expect it, and would fail:"), make("ul", "", ...reply.questions.map(q => make("li", "", q)))] : []),
      make("div", "row", button("Remove it anyway", () => act("remove", { kind: p.kind, card: p.id, sure: true }), "danger"), button("Keep it", () => paintTop())));
    panel.tabIndex = -1; top.replaceChildren(panel); panel.focus(); say("Something needs it"); return true;
  }
  function saysPanel() {      // the passages from which the piece was written, if it came out of the documents
    const box = make("section", "panel"), p = data.piece; box.hidden = true;
    call("extract_passages", { draft: id, kind: p.kind, card: p.id }).then(({ passages }) => {
      if (!passages.length) return;
      box.append(make("h2", "", "What the documents say"), ...passages.map(x => make("div", "from", make("p", "said-text", x.text), make("p", "note small", link(x.name, address(`/sources/${x.source}`)))))); box.hidden = false;
    }, () => {});
    return box;
  }
  function seesPanel() {
    const box = make("section", "panel");
    watch.push(() => {
      const s = data.sees, p = data.piece, body = bodies.get(key(p))?.piece.body ?? p.body, names = data.markets, inside = [make("h2", "", "What the assistant will see")];
      if (!s) { box.hidden = true; return; }
      if (!s.line) inside.push(make("p", "", "Nothing: no article of this topic exists in any country yet."));
      else {
        inside.push(make("h3", "", "Its topic"), s.listed ? make("pre", "", s.line) : make("p", "", `The company has more than ${s.limit} topics, so they are not listed for it. It finds this one by the words of its name, its description and its questions.`));
        if (s.near.length) inside.push(make("h3", "", s.near.length === 1 ? "The topic most like it" : "The two topics most like it"), make("pre", "", s.near.join("\n")));
        inside.push(...s.notices.map(n => make("p", "notice", n)), make("p", "note", `As in ${s.market}.`));
      }
      if (p.kind === "article" && p.state !== "removed") {
        const out = Object.keys(names).filter(m => !(body.markets ?? [m]).includes(m)), own = Object.keys(body.by_market ?? {}).filter(m => "answer" in body.by_market[m]);
        if (out.length) inside.push(make("p", "notice", `This piece does not exist in ${and(out.map(m => names[m]))}.`));
        if (own.length) inside.push(make("p", "notice", `In ${and(own.map(m => names[m]))} the answer is another.`));
      }
      inside.push(make("h3", "", "Articles that open with the topic"), facts(s.articles.map(a => [a.name, a.n ? String(a.n) : "None, so the topic is not there"])));
      box.replaceChildren(...inside);
    });
    return box;
  }
  function draftPanel() {
    const box = make("section", "panel"), left = make("section", "panel"), found = make("ul", "list"), input = make("input"), form = make("form", "stack", make("label", "field", "Add another piece", input), make("button", "", "Search"), found);
    input.type = "search"; input.placeholder = "Words of the piece"; input.maxLength = 200;
    form.onsubmit = async e => {
      e.preventDefault(); if (!input.value.trim()) return;
      try {
        const got = await call("content_search", { words: input.value }), changes = ["policy", "action", "escalation"];
        const all = [["topic", got.topics], ["article", got.articles], ...got.others.filter(o => !changes.includes(o.kind)).map(o => [o.kind, o])].flatMap(([kind, g]) => g.items.slice(0, 5).map(x => ({ kind, id: x.id, name: x.name.join("") })));
        found.replaceChildren(...(all.length ? all.map(x => { const a = link_(x, ""); a.append(make("span", "", x.name), make("span", "", x.kind)); return make("li", "", a); }) : [make("li", "note", "Nothing with those words.")])); say(many(all.length, "piece"));
      } catch (x) { found.replaceChildren(make("li", "wrong", x.message)); say(x.message); }
    };
    watch.push(() => {
      const { pieces, draft } = data, says = { changed: "Changed", new: "New", removed: "Removed" };
      box.replaceChildren(make("h2", "", "In this draft"), pieces.length ? make("ul", "list", ...pieces.map(x => { const a = link_(x, ""); a.append(make("span", "", x.name), make("span", "", says[x.state])); if (x.kind === at?.kind && x.id === at.card) a.setAttribute("aria-current", "true"); return make("li", "", a); })) : make("p", "note", "Nothing has been changed yet."),
        ...(draft.authors.length ? [make("p", "note", `Written by ${and(draft.authors)}, who cannot sign it.`)] : []),
        ...data.variants.map(x => make("div", "notice", make("div", "stack tight", make("p", "", `${pieces.length > 1 ? `${x.name}: ` : ""}${and(x.markets.map(m => m.name))} ${x.markets.length === 1 ? "has its" : "have their"} own text. ${x.markets.length === 1 ? "Its reviewers" : "Their reviewers"} will be told when it is published.`),
          make("ul", "links", ...x.markets.map(m => make("li", "", link(`What ${m.name} says`, address(`/markets/${x.kind}/${encodeURIComponent(x.id)}`, { market: m.id })))))))));
      const reasons = pieces.length && !draft.says ? data.left : []; left.hidden = !pieces.length || !!draft.says;
      const count = Math.max(0, reasons.length - 8);
      left.replaceChildren(make("h2", "", "Before somebody signs it"), reasons.length ? make("ul", "", ...reasons.slice(0, 8).map(t => make("li", "", t)), ...(count ? [make("li", "", `And ${count} more`)] : [])) : make("p", "", make("span", "tag good", "Nothing is left to put right in the text")));
    });
    return [box, left, ...(data.draft.write ? [make("section", "panel", form, link("Write a new one in this draft", address("/drafts/new", { draft: id, kind: "article", topic: data.sees?.topic }), "button"))] : data.draft.says || data.piece?.kind === "document" ? [] : [form])];
  }
  function foot() {
    const ask = make("div", "row", make("span", "", ""), button("Yes, discard it", async () => {
      clearTimeout(timer); await chain; for (const b of bodies.values()) { b.dirty = false; stash.set(kept(b.piece), null); }
      try { await call("draft_discard", { id }); visit("/drafts"); } catch (e) { paintTop(e.message); scrollTo(0, 0); }
    }, "danger"), button("Keep it", () => { ask.hidden = true; begin.hidden = false; begin.focus(); })), begin = button("Discard the draft", () => { ask.firstChild.textContent = data.pieces.length ? `${many(data.pieces.length, "changed piece")} will be lost.` : "Discard it?"; ask.hidden = false; begin.hidden = true; ask.querySelector("button").focus(); }, "plain");
    ask.hidden = true;
    return make("div", "foot", saved, button("Does it improve?", () => test.jump(), "plain"), button("Ask for a signature", () => sign.jump(), "plain"), make("div", "row push", ...(data.draft.mine ? [begin, ask] : []), button("Save and continue later", async () => { await flush(); if (!clash && !failed) visit("/drafts"); }, "main")));
  }
  // Testing it against what is published. The panel is made once, and asks again after each change
  const ready = async () => { await flush(); return !clash && !failed; }, revision = () => data.draft.revision;
  const sign = signature(desk, id, { revision, ready }), test = improve(desk, id, { act, revision, ready, painted: () => sign.changed() });
  const ask = at && at.kind !== "document" && !data.draft.says ? wish(desk, id, at, { act, revision, ready, asked: asked.ask }) : null;
  const done = steps(desk, id, { act });
  function refresh() { watch.forEach(w => w()); done.painted(data.steps, !data.draft.says); if (alive()) paintTop(); test.changed(); sign.changed(); ask?.changed(); }
  function repaint() {     // everything, leaving who is typing where they were
    const now = document.activeElement, box = now?.closest(".edit [id]"), all = x => [...x.querySelectorAll("input,textarea,select,button")], n = box ? all(box).indexOf(now) : -1, [from, to] = n < 0 ? [] : [now.selectionStart, now.selectionEnd];
    render(); if (n < 0) return;
    const there = document.getElementById(box.id), one = there && all(there)[n]; one?.focus({ preventScroll: true });
    if (from != null) one?.setSelectionRange(from, to);
  }
  function render(focus) {
    watch = []; const p = data.piece, y = scrollY;
    heads.replaceChildren(head()); main.replaceChildren(); side.replaceChildren();
    if (p) {
      if (ask && p.state !== "removed" && p.written_here) main.append(ask.node);
      if (p.state === "removed") main.append(make("section", "panel", make("p", "", "It will not exist when this draft is published. Until then, customers still get it.")));
      else {
        if (p.kind === "article") {
          const t = data.topic, panel = make("section", "panel", make("h2", "", "Its topic"));
          if (t && t.state !== "removed") panel.append(...t.fields.filter(f => ["name", "covers"].includes(f.name)).map(f => field(t, f, bodies.get(key(t)).body, t.can.common)));
          else if (p.topic?.made) panel.append(make("p", "", "It is made from the concept ", link_({ kind: "concept", id: p.topic.id }, p.topic.name), ". Its description is the questions of its articles."));
          else panel.append(make("p", "", "It has no topic now."));
          panel.append(about(p, "topic")); main.append(panel);
        }
        const body = bodies.get(key(p)).body;
        if (p.kind === "document") main.append(texts(p));
        else if (!p.written_here) main.append(make("section", "panel", make("h2", "", "What changes"), ["policy", "action"].includes(p.kind) ? make("div", "row", make("span", "note", "Its conditions are written in their own editor, with what would have happened with them."), link("Open its editor", address(`/policies/${p.kind === "action" ? "actions/" : ""}${encodeURIComponent(p.id)}`, { draft: id }), "button")) : make("p", "note", `A piece of this kind cannot be written here yet: you can go back to one of its versions, or undo it.`),
          ...data.problems.filter(x => x.kind === p.kind && x.card === p.id).map(x => make("p", "wrong", x.text)),
          ...(p.changes.length ? p.changes : p.state === "new" ? p.fields.filter(f => f.name in p.body).map(f => ({ name: f.label, before: [""], after: [typeof p.body[f.name] === "string" ? p.body[f.name] : JSON.stringify(p.body[f.name])] })) : []).map(c => make("div", "stack tight", make("h3", "", c.name),
            make("div", "versus", make("div", "", make("h4", "", "Before"), marked(c.before, "del")), make("div", "", make("h4", "", "After"), marked(c.after, "ins")))))));
        else main.append(make("section", "panel", make("h2", "", p.kind === "article" ? "The article" : "What it says"), ...p.fields.map(f => field(p, f, body, p.can.common)), about(p, "")));
        if (p.kind !== "topic" && p.written_here) main.append(countries(p));
      }
      side.append(saysPanel(), ...draftPanel(), seesPanel());
    } else side.append(...draftPanel());
    side.prepend(done.node); main.append(test.node, sign.node);
    refresh(); if (clash) conflict();
    if (focus !== undefined) { scrollTo(0, y); const to = focus && document.getElementById(focus); (to?.matches("[tabindex]") ? to : to?.querySelector("textarea,input,select,button") ?? to)?.focus({ preventScroll: true }); }
  }

  sync();
  const pair = asked.with && page && [page.card, asked.with];     // two topics that open one instead of the other: both are changed in this draft
  const called = pair && await Promise.all(pair.map(t => call("content_topic", { topic: t }).then(x => x.topic.name).catch(() => null)));
  if (pair && called.every(Boolean)) apart = () => make("nav", "notice", make("p", "", "You are telling two topics apart. What you change in either goes in this same draft."), make("div", "row", ...pair.map((card, n) => {
    const a = link(called[n], address(`/drafts/${id}`, { kind: page.kind, card, with: pair[1 - n] }), "button"); if (!n) a.setAttribute("aria-current", "page"); return a;
  })));
  for (const b of bodies.values()) {     // what could not be saved the last time that this page was open
    const was = stash.get(kept(b.piece));
    if (was && !data.draft.says && !same(was, b.body)) { b.body = was; b.dirty = true; }
  }
  render();
  status(data.pieces.length ? `Saved ${clock(data.draft.updated)}` : "Nothing changed");
  box.append(top, heads, make("div", "columns edit", main, side), ...(data.draft.says ? [] : [foot()]));
  if (waiting()) flush();
  onbeforeunload = e => { if (alive() && waiting()) { flush(); e.preventDefault(); } };
  document.onvisibilitychange = () => { if (document.hidden && waiting()) flush(); };
}
