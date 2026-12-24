// The company's documents, read passage by passage, and how much each one weighs: /sources (all), /sources/new (add one, or a version with ?source=) and /sources/<id>.
// What comes out of them, /sources/review/<topic> and /sources/loose, is in sources-review.js.
// What a document says is shown as text and nothing else. The server reads the files, hides customers' data and checks everything again when it saves.
import { button, facts, fold, link } from "./parts.js";
import { affected } from "./sources-clashes.js";
import { turn } from "./sources-turn.js";

const HOME = "/sources", BIGGEST = 20e6, TYPES = ".pdf,.docx,.html,.htm,.md,.markdown,.txt,.csv,.xlsx,.eml,.vtt,.json";
export const WEIGHTS = { rules: ["Rules", "It wins if there is a clash. Terms, prices, regulations."], helps: ["Helps", "It explains, but sets no prices or requirements."],
  signal: ["Signal only", "It points out that something is missing. It proves nothing. Conversations, tickets, notes."] };
const STANDING = { in_use: ["In use", "tag good"], waiting: ["Waiting for its weight", "tag wait"], expired: ["No longer valid", "tag"], future: ["Not valid yet", "tag wait"], replaced: ["Replaced by another", "tag"], stopped: ["Not used any more", "tag bad"] };
const many = (n, word) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;
const and = names => new Intl.ListFormat("en-GB").format(names);
export const day = d => new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", ...(d.length === 10 ? { timeZone: "UTC" } : {}) });
const where = markets => markets.length ? and(markets) : "All countries";

export async function show(box, desk, id, topic) {
  if (id === "review" && topic) return (await import("./sources-review.js")).review(box, desk, topic);
  if (id === "loose") return (await import("./sources-review.js")).loose(box, desk);
  return !id ? all(box, desk) : id === "new" ? add(box, desk) : one(box, desk, Number(id));
}

export function crumbs({ make, address }, ...more) {
  const trail = make("nav", "crumbs", link("Sources", address(HOME)), ...more); trail.setAttribute("aria-label", "Where you are");
  return trail;
}
const standing = ({ make }, s) => make("span", STANDING[s][1], STANDING[s][0]);
const wrong = make => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };
function meanings({ make }) {
  return make("section", "panel", make("h2", "", "What each weight means"), facts(Object.values(WEIGHTS)));
}

// ---- Every source
async function all(box, desk) {
  const { make, call, address, options, say, move } = desk, [data, left, queue] = await Promise.all([call("source_list"), call("loose_count"), call("topic_queue")]);
  const asked = new URLSearchParams(location.search).get("department"), known = data.departments.some(d => d.id === asked);
  const pick = make("select"), title = make("h1"), figures = make("div"), rows = make("div"), start = make("section", "panel");
  options(pick, [["all", "All departments"], ...data.departments.map(d => [d.id, d.name])], known || asked === "all" ? asked : data.department || "all");
  function paint() {
    const team = pick.value === "all" ? null : pick.value, mine = data.sources.filter(s => !team || s.department === team), name = team ? data.departments.find(d => d.id === team).name : companyOf(desk);
    title.textContent = `The sources of ${name}`;
    const count = (n, text, cls = "") => make("div", cls, make("dt", "", text), make("dd", "", String(n))), of = x => mine.filter(s => s.standing === x).length;
    figures.replaceChildren(...(mine.length ? [make("dl", "metrics", count(mine.length, mine.length === 1 ? "source" : "sources", "first"), count(of("in_use"), "in use"), count(of("waiting"), "waiting for their weight"), count(of("expired") + of("replaced"), "no longer valid or replaced"))] : []));
    const heads = ["Source", "Weight", "Language and countries", "Last change", "What came out of it"], cell = (n, ...inside) => { const td = make("td", "", make("div", "", ...inside)); td.dataset.of = heads[n]; return td; };
    const head = make("tr", "", ...heads.map(x => { const th = make("th", "", x); th.scope = "col"; return th; }));
    rows.replaceChildren(mine.length ? make("div", "table sources", make("table", "", make("thead", "", head), make("tbody", "", ...mine.map(s => {
      const th = make("th", "title", link(s.name, address(`${HOME}/${s.id}`)), make("div", "note small", [s.kind, s.pages ? many(s.pages, "page") : many(s.passages, "passage"), ...(team ? [] : [data.departments.find(d => d.id === s.department)?.name ?? s.department]), ...(s.internal ? ["Internal"] : [])].join(" · "))); th.scope = "row";
      return make("tr", "", th, cell(1, make("div", "", s.weight ? WEIGHTS[s.weight][0] : "Not said yet"), standing(desk, s.standing)), cell(2, `${s.language}. ${where(s.markets)}`), cell(3, day(s.updated)), cell(4, s.pieces ? many(s.pieces, "piece") : make("span", "note", "Nothing yet")));
    })))) : make("div", "empty", make("h2", "", "There are no sources yet"), make("p", "", "Add the documents where this knowledge is written: terms, manuals, pages, tables or emails."), ...(data.add ? [link("Add a source", address(`${HOME}/new`, { department: team }), "button")] : [])));
    const topics = queue.topics.filter(t => !team || t.department === team), row = t => make("li", "stack tight", make("div", "row", link(t.name, address(`${HOME}/review/${encodeURIComponent(t.id)}`)), make("span", "note small push", [many(t.phrases, "phrase"), ...(t.tickets ? [many(t.tickets, "ticket")] : [])].join(", "))), make("span", t.todo ? "tag wait" : "note small", t.says));
    const of_ = x => topics.filter(t => t.state === x).length;
    start.replaceChildren(make("h2", "", "Where to start"), ...(topics.length ? [make("p", "", `${many(topics.length, "topic")}: ${of_("published")} published, ${of_("review")} in review, ${of_("none")} not started.`), ...(topics.some(t => t.todo) ? [make("div", "row", link("Go to the first with something to do", address(`${HOME}/review/${encodeURIComponent(topics.find(t => t.todo).id)}`), "button"))] : []),
      make("ol", "rows start", ...topics.slice(0, 12).map(row)), ...(topics.length > 12 ? [fold(`${many(topics.length - 12, "more topic")}`, make("ol", "rows start", ...topics.slice(12).map(row)))] : []),
      make("p", "note small", `Ordered by the test phrases of each topic and the tickets that name what it is about. It does not count real conversations yet. Open one to turn into pieces what the documents say about it.`)] : [make("p", "note", "This department has no topics yet.")]));
  }
  pick.onchange = () => { move(HOME, { department: pick.value }); paint(); say(title.textContent); };
  paint();
  box.append(make("div", "head", make("div", "", title, make("p", "note", "You say which source rules. The AI never decides it.")), ...(data.add ? [link("Add a source", address(`${HOME}/new`), "button main")] : [])),
    ...(left.total ? [make("p", "", link(`${many(left.counts.loose, "passage")} without a place`, address(`${HOME}/loose`)), ` of ${left.total.toLocaleString("en-GB")}${left.asked_you ? `. Somebody asks you about ${left.asked_you}` : ""}`)] : []),
    make("label", "field narrow", "Department", pick), figures, make("div", "columns", make("div", "stack wide", rows, make("p", "note", "The chat does not search in these documents. Their passages are turned into pieces, and somebody signs them.")), make("aside", "stack wide", start, meanings(desk))));
}
const companyOf = desk => desk.companyName;

// ---- Passages
export function placed(p) {     // where it is, in words
  const x = p.place, first = [x.page && `Page ${x.page}`, x.sheet && `Sheet ${x.sheet}`, x.minute && `Minute ${x.minute}`, x.author, x.at, x.quoted && "Quoted from an earlier message", x.row && `Row ${x.row}`, x.paragraph && `Paragraph ${x.paragraph}`, x.line && !x.minute && `Line ${x.line}`].filter(Boolean);
  return first.join(" · ") || "At the beginning";
}
function passage({ make }, p, notes, language) {
  const text = p.cells ? facts(p.cells.map(([h, v]) => [h || "No heading", v || make("span", "note", "Empty")])) : make("p", `said-text${p.kind === "heading" ? " strong" : ""}`, p.text);
  const called = p.notes.map(n => make("p", "note said-text", make("span", "only-read", "It calls this note: "), notes[n] ?? `Note in passage ${n}`));
  return make("li", "", make("div", "note small", make("span", "", placed(p)), ...(p.kind === "note" ? [make("div", "", "Note")] : []), ...(p.language && language && p.language !== language ? [make("div", "", `Language: ${p.language}`)] : [])), make("div", "stack tight", text, ...called));
}
const list = (desk, passages, notes, language) => desk.make("ol", "passages", ...passages.map(p => passage(desk, p, notes, language)));
const read = ({ make }, r) => [...(r.unread?.length ? [make("div", "notice", make("p", "", r.unread.length === 1 ? `Page ${r.unread[0]} has no text. It may be an image.` : `Pages ${and(r.unread.map(String))} have no text. They may be images.`))] : []),
  ...(r.notices?.length ? [make("ul", "note", ...r.notices.map(x => make("li", "", x)))] : [])];

function changes({ make }, c) {     // what is different from the version before
  const total = c.same + c.changed + c.new, one = p => make("li", "", make("div", "note small", placed(p)), make("p", "said-text", p.text));
  const more = (n, all) => n > all.length ? [make("p", "note", `And ${n - all.length} more.`)] : [];
  return make("section", "panel", make("h2", "", c.changed + c.new + c.removed ? `Compared with version ${c.with}: ${c.changed} of ${total} passages changed, ${c.new} new and ${c.removed} removed` : `It says the same as version ${c.with}`),
    ...(c.changed ? [make("div", "stack", ...c.first.changed.map(([a, b]) => make("div", "versus", make("div", "", make("h3", "", `Before · ${placed(a)}`), make("p", "said-text", a.text)), make("div", "", make("h3", "", `Now · ${placed(b)}`), make("p", "said-text", b.text)))), ...more(c.changed, c.first.changed))] : []),
    ...["new", "removed"].filter(k => c[k]).map(k => fold(`${k === "new" ? "New" : "Removed"} (${c[k]})`, make("ul", "rows", ...c.first[k].map(one)), ...more(c[k], c.first[k]))));
}

// ---- What a person says of a source. It is made once, so that nothing chosen is lost
let made = 0;     // each group of choices needs a name of its own
function choices(make, name, all, value, change) {
  const group = `${name}-${++made}`;
  return all.map(([v, text, note]) => { const input = make("input"); input.type = "radio"; input.name = group; input.value = v; input.checked = v === value; input.onchange = change; return make("label", "check", input, make("span", "", text, ...(note ? [make("span", "note", ` ${note}`)] : []))); });
}
const chosen = nodes => nodes.map(n => n.querySelector("input")).find(x => x.checked)?.value;
function group(make, title, ...inside) { return make("fieldset", "", make("legend", "", title), ...inside); }

function weigher({ make }, value, change) {
  const all = choices(make, "weight", Object.entries(WEIGHTS).map(([k, [name, note]]) => [k, name, note]), value, change), why = make("p", "note"), box = group(make, "How much does it weigh?", ...all, why);
  return { box, get: () => chosen(all), only: signal => {      // with customers' data there is only one choice, but the person still makes it
    for (const label of all) { const input = label.querySelector("input"); input.disabled = signal && input.value !== "signal"; if (input.disabled) input.checked = false; }
    why.textContent = signal ? "It has customers' data, so it can only be a signal." : "";
  } };
}

function days({ make }, from, until) {
  const field = (text, value) => { const i = make("input"); i.type = "date"; i.value = value || ""; return [make("label", "field", text, i), i]; };
  const [a, begins] = field("Valid from, if it says so", from), [b, ends] = field("Valid until, that day included", until);
  return { box: make("div", "pair", a, b), get: () => ({ valid_from: begins.value, valid_until: ends.value }) };
}

function describer(desk, form, was = {}, says = {}) {     // `was`: what is known of it. `says`: what the document seems to say, only as a hint
  const { make, options } = desk, name = make("input"), team = make("select"), language = make("select"), countries = make("div", "row"), change = () => paint();
  name.value = was.name ?? says.name ?? ""; name.maxLength = 200; name.required = true;
  options(team, [...(was.department ? [] : [["", "Choose one"]]), ...form.departments.map(d => [d.id, d.name])], was.department ?? "");
  options(language, [...(was.language ? [] : [["", "Choose one"]]), ...Object.entries(form.languages)], was.language ?? says.language ?? "");
  const whole = make("input"), each = Object.fromEntries(Object.keys(form.markets).map(m => [m, make("input")])), boxes = [whole, ...Object.values(each)];
  for (const b of boxes) b.type = "checkbox";
  whole.checked = was.markets?.length === 0; for (const [m, b] of Object.entries(each)) b.checked = !!was.markets?.includes(m);
  whole.onchange = () => { if (whole.checked) for (const b of Object.values(each)) b.checked = false; paint(); };
  for (const b of Object.values(each)) b.onchange = () => { if (b.checked) whole.checked = false; paint(); };
  countries.append(...[[whole, "All countries"], ...Object.entries(each).map(([m, b]) => [b, form.markets[m]])].map(([b, text]) => make("label", "check", b, text)));
  const hint = make("div", "row"), found = (says.markets || []);
  if (found.length) hint.append(make("p", "note", `The document says: ${and(found.map(m => form.markets[m]))}.`), button("Choose these", () => { whole.checked = false; for (const [m, b] of Object.entries(each)) b.checked = found.includes(m) && !b.disabled; paint(); }));
  const internal = choices(make, "internal", [["yes", "Yes"], ["no", "No"]], was.internal === undefined ? null : was.internal ? "yes" : "no", change);
  const heavy = weigher(desk, null, null), theirs = make("p", "note"), dates = days(desk, was.valid_from, was.valid_until);
  const mine = () => { const d = form.departments.find(x => x.id === team.value), to = Object.keys(each).filter(m => each[m].checked); return !d ? null : { d, owner: whole.checked ? d.owner_of_all : to.length ? to.every(m => d.owner.includes(m)) : d.owner.length > 0 }; };
  function paint() {
    const x = mine(); whole.disabled = !!x && !x.d.all; if (whole.disabled) whole.checked = false;
    for (const [m, b] of Object.entries(each)) { b.disabled = !!x && !x.d.markets.includes(m); if (b.disabled) b.checked = false; }
    heavy.box.hidden = !x?.owner; theirs.hidden = !x || x.owner; theirs.textContent = x && !x.owner ? `Somebody of ${x.d.name} will say how much it weighs. Until then it cannot be used.` : "";
  }
  team.onchange = paint; paint();
  const nodes = [make("label", "field", "Name", name), make("div", "pair", make("label", "field", "Department", team), make("label", "field", "Language", language)), group(make, "Where does it apply?", countries, hint),
    make("div", "stack", dates.box, ...(says.dates?.length ? [make("p", "note", `The document says: ${says.dates.map(x => `“${x}”`).join(" ")}`)] : [])),
    group(make, "Does it have internal content?", make("div", "row", ...internal), make("p", "note", `Things that customers must not know. Only people of its department will read it.${says.internal ? ` The word “internal” is in ${many(says.internal, "passage")}.` : ""}`))];
  return { nodes, weight: [heavy.box, theirs], only: heavy.only, get: () => ({ name: name.value, department: team.value, language: language.value, markets: whole.checked ? "all" : Object.keys(each).filter(m => each[m].checked), ...dates.get(),
    ...(chosen(internal) ? { internal: chosen(internal) === "yes" } : {}) }), heavy: () => mine()?.owner ? { weight: heavy.get() } : {} };
}

// ---- Adding a source, or a version of one
const encoded = file => new Promise((done, no) => { const r = new FileReader(); r.onload = () => done(r.result.slice(r.result.indexOf(",") + 1)); r.onerror = () => no(new Error("The browser could not read this file.")); r.readAsDataURL(file); });

async function add(box, desk) {
  const { make, call, address, visit, say, options, alive } = desk, asked = new URLSearchParams(location.search), of = Number(asked.get("source")) || null;
  const form = await call("source_form"), was = of ? await call("source_get", { id: of }) : null;
  const file = make("input"), words = make("textarea"), said = wrong(make), go = make("button", "main", "Read it"), after = make("div", "stack wide");
  file.type = "file"; file.accept = TYPES; words.rows = 5;
  file.onchange = () => { if (file.files.length) words.value = ""; }; words.oninput = () => { if (words.value) file.value = ""; };
  let sent = null, turn = 0;
  const base = of ? { source: of } : {};

  const first = make("form", "panel boxed", make("h2", "", "1. Choose the document"), make("label", "field", "A file", file, make("small", "", "PDF with text, DOCX, HTML, Markdown, TXT, CSV, XLSX, EML, VTT or JSON of messages. Up to 20 MB.")),
    make("label", "field", "Or paste the text", words), said, make("div", "row", go));
  first.onsubmit = async e => {
    e.preventDefault(); said.textContent = ""; go.disabled = true; go.textContent = "Reading…"; say("Reading…"); after.replaceChildren();
    try {
      const f = file.files[0];
      if (!f && !words.value.trim()) throw new Error("Choose a file, or paste a text.");
      if (f?.size > BIGGEST) throw new Error("This file is too big: 20 MB at most.");
      sent = f ? { file_name: f.name, content: await encoded(f) } : { text: words.value };
      const r = await call("source_read", { ...sent, ...base });
      if (!alive()) return;
      r.already ? already(r.already, said) : step(r);
    } catch (x) { said.textContent = x.message; } finally { go.disabled = false; go.textContent = "Read it"; }
  };
  function already(x, at) {
    at.replaceChildren("This document is already loaded: ", link(x.name, address(`${HOME}/${x.id}`)), `, version ${x.number}.`); say(at.textContent);
  }

  function step(r) {
    const kept = new Set(), extra = make("textarea"), bad = wrong(make), error = wrong(make), save = make("button", "main", of ? "Save the version" : "Save the source"), looked = make("input");
    const about = of ? null : describer(desk, form, asked.get("department") ? { department: form.departments.some(d => d.id === asked.get("department")) ? asked.get("department") : undefined } : {}, r.says), dates = of ? days(desk) : null, passages = make("section", "panel"), data = make("section", "panel"), changed = make("div"), other = make("select");
    extra.rows = 2; looked.type = "checkbox"; let good = [];
    if (!of) options(other, [["", "No"], ...form.replaceable.map(x => [String(x.id), x.name])], "");

    function paint() {
      const count = make("h2", "", `We have read ${many(r.total, "passage")}. Is anything missing?`); count.tabIndex = -1;
      passages.replaceChildren(count, ...read(desk, r), list(desk, r.passages, Object.fromEntries(r.passages.map(p => [p.position, p.text])), null), ...(r.total > r.passages.length ? [make("p", "note", `These are the first ${r.passages.length}. All of them will be in the page of the source.`)] : []));
      const row = f => {
        const input = make("input"); input.type = "checkbox"; input.checked = !f.kept; input.disabled = !f.may_keep;
        input.onchange = () => { input.checked ? kept.delete(f.value) : kept.add(f.value); again(); };
        return make("li", "row", make("label", "check", input, `Hide “${f.value}”`), make("span", "note", `${f.says}, ${many(f.times, "time")}${f.kept ? ". You say that it is not a customer's" : ""}`));
      };
      data.replaceChildren(make("h2", "", "2. Customers' data"), ...(r.found.length ? [make("div", r.customer_data ? "notice" : "notice good", make("p", "", r.customer_data ? "This document has customers' data. It can only be a signal, and the data is hidden. The file itself is not kept." : "You say that nothing of this is a customer's.")), make("ul", "rows", ...r.found.map(row))] : [make("p", "", "We have not found any. We look for names beside an account, phones, emails and numbers, so a name by itself may be missed.")]),
        make("label", "field", "Is there anything else to hide? One on each line", extra), make("div", "row", button("Hide it", again)), bad, make("label", "check", looked, "I have looked at the passages, and no customer's data is left"));
      about?.only(r.customer_data); changed.replaceChildren(...(r.changes ? [changes(desk, r.changes)] : []));
    }
    async function again() {
      const now = ++turn, hide = extra.value.split("\n").filter(x => x.trim()); bad.textContent = ""; save.disabled = true;
      try { const got = await call("source_read", { ...sent, ...base, kept: [...kept], hide }); if (now !== turn || !alive()) return; r = got; good = hide; looked.checked = false; paint(); say("Read again."); }
      catch (x) { if (now === turn) { bad.textContent = x.message; if (x.field === "hide") extra.focus(); } } finally { if (now === turn) save.disabled = false; }
    }
    const last = make("form", "panel boxed", make("h2", "", of ? "3. When does it count?" : "3. What is it?"), ...(of ? [dates.box, ...(r.says.dates.length ? [make("p", "note", `The document says: ${r.says.dates.map(x => `“${x}”`).join(" ")}`)] : []), make("p", "note", "Without a date it counts from today. The earlier version is kept.")]
      : [...about.nodes, make("label", "field", "Does it replace another source?", other, make("small", "", "From the day this one counts, the other will only be history.")), ...about.weight]), error, make("div", "row", save, link("Cancel", address(of ? `${HOME}/${of}` : HOME), "button")));
    last.onsubmit = async e => {
      e.preventDefault(); error.textContent = "";
      if (extra.value.split("\n").filter(x => x.trim()).join("\n") !== good.join("\n")) { error.textContent = "There is something written to hide. Press “Hide it” first."; return; }
      save.disabled = true;
      try {
        const got = await call("source_add", { ...sent, ...base, kept: [...kept], hide: good, looked: looked.checked, ...(of ? { ...dates.get(), revision: was.revision } : { ...about.get(), ...about.heavy(), replaces: Number(other.value) || null }) });
        got.already ? already(got.already, error) : visit(`${HOME}/${got.id}`);
      } catch (x) { error.textContent = x.message; } finally { save.disabled = false; }
    };
    paint(); after.replaceChildren(make("div", "columns finding-one", make("div", "stack wide", changed, passages), make("div", "stack wide", data, last)));
    say(passages.querySelector("h2").textContent); passages.querySelector("h2").focus();
  }
  const title = of ? `A new version of “${was.name}”` : "Add a source";
  box.append(make("div", "", crumbs(desk, ...(of ? [link(was.name, address(`${HOME}/${of}`))] : [])), make("div", "head", make("div", "", make("h1", "", title), make("p", "note", "Reading it does not call the AI. Nothing is saved until you say so.")))), first, after);
}

// ---- One source
async function one(box, desk, id) {
  const { make, call, address, visit, say } = desk, version = Number(new URLSearchParams(location.search).get("version")) || undefined;
  const s = await call("source_get", { id, version }), error = wrong(make), again = () => visit(`${HOME}/${id}`);
  const act = async (b, name, body, done) => { b.disabled = true; error.textContent = ""; try { await call(name, { id, revision: s.revision, ...body }); await again(); say(done); } catch (e) { b.disabled = false; error.textContent = e.message; } };
  const tags = make("div", "row", standing(desk, s.standing), make("span", "", s.weight ? `Weight: ${WEIGHTS[s.weight][0]}` : "Nobody has said how much it weighs"));
  if (!s.reads) return void box.append(make("div", "", crumbs(desk), make("div", "head", make("div", "", make("h1", "", s.name), make("p", "note", s.department_name)))), tags, make("div", "notice", make("p", "", `This source has internal content. Only people with a permission in ${s.department_name} can read it.`)));

  const v = s.versions.find(x => x.number === s.shown), top = [], buttons = make("div", "row");
  if (s.may.version) buttons.append(link("Add a version", address(`${HOME}/new`, { source: id }), "button"));
  if (s.may.stop) { const b = button("Stop using it", () => act(b, "source_use", { use: false }, "It is not used any more.")); buttons.append(b); }
  if (s.may.again) { const b = button("Use it again", () => act(b, "source_use", { use: true }, "It is used again."), "main"); buttons.append(b); }
  const says = { waiting: "It cannot be used until somebody of its department says how much it weighs.", expired: "Its passages only count as history.", future: "Its passages do not count yet.", stopped: "Nothing new will come out of it.", replaced: "Its passages only count as history." }[s.standing];
  if (says) top.push(make("div", "notice", make("p", "", says, ...(s.replaced_by ? [" It was replaced by ", link(s.replaced_by.name, address(`${HOME}/${s.replaced_by.id}`)), "."] : []))));
  if (s.may.weigh) {
    const heavy = weigher(desk, s.weight, null), b = button(s.weight ? "Change the weight" : "Save the weight", () => act(b, "source_set", { weight: heavy.get() }, "Saved."), s.weight ? "" : "main"); heavy.only(s.customer_data);
    top.push(s.weight ? fold("Change how much it weighs", make("div", "boxed stack", heavy.box, make("div", "row", b))) : make("div", "boxed stack", heavy.box, make("div", "row", b)));
  }
  if (s.may.correct) {
    const inside = make("div", "boxed stack"), part = fold("Correct what is said of it", inside);
    part.ontoggle = async () => {
      if (!part.open || inside.childNodes.length) return;
      try {
        const about = describer(desk, await call("source_form"), { name: s.name, department: s.department, language: s.language_id, markets: s.market_ids, internal: s.internal, valid_from: v.valid_from, valid_until: v.valid_until }), b = button("Save", () => act(b, "source_set", { ...about.get(), version: v.id }, "Saved."), "main");
        inside.append(...about.nodes, make("p", "note", `The dates are those of version ${v.number}.`), make("div", "row", b));
      } catch (e) { error.textContent = e.message; }
    };
    top.push(part);
  }
  const pieces = s.may.weigh && s.weight && s.standing !== "stopped" && s.shown === s.counts ? await turn(desk, { source: id }, again) : null;
  const touched = s.versions.length > 1 && s.weight && s.weight !== "signal" ? await affected(desk, id, again) : null;
  const came = s.pieces ? make("div", "", many(s.pieces, "piece"), ...(s.topics.length ? [make("ul", "links", ...s.topics.map(t => make("li", "", link(t.name, address(`${HOME}/review/${encodeURIComponent(t.id)}`)))))] : [])) : "None yet";
  const valid = x => x.valid_from && x.valid_until ? `${day(x.valid_from)} to ${day(x.valid_until)}` : x.valid_from ? `From ${day(x.valid_from)}` : x.valid_until ? `Until ${day(x.valid_until)}` : "It does not say";
  const rows = make("div", "stack"), listed = list(desk, s.passages, s.notes, s.language_id), next = button("Show more", async () => {
    next.disabled = true; error.textContent = "";
    try { const more = await call("source_get", { id, version: s.shown, after: s.after }); s.after = more.after; listed.append(...more.passages.map(p => passage(desk, p, more.notes, s.language_id))); next.hidden = !s.after; say(`${many(more.passages.length, "more passage")}.`); } catch (e) { error.textContent = e.message; } finally { next.disabled = false; }
  });
  next.hidden = !s.after; rows.append(listed, make("div", "row", next));
  const past = make("ul", "list", ...s.versions.map(x => { const a = link("", address(`${HOME}/${id}`, { version: x.number })); a.append(make("span", "", `Version ${x.number}`, make("span", "note small", ` ${day(x.added)}, ${x.by}`)), make("span", "", x.number === s.counts ? "It counts" : "")); if (x.number === s.shown) a.setAttribute("aria-current", "true"); return make("li", "", a); }));
  box.append(make("div", "", crumbs(desk), make("div", "head", make("div", "", make("h1", "", s.name), make("p", "note", `${s.department_name}. ${s.kind}.`)), buttons)), tags, error, ...top.map(x => make("div", "", x)), ...(touched ? [touched] : []), ...(pieces ? [pieces] : []),
    make("div", "columns", make("div", "stack wide", ...(s.changes ? [changes(desk, s.changes)] : []), make("section", "panel", make("h2", "", `${many(v.passages, "passage")}${s.versions.length > 1 ? ` in version ${v.number}` : ""}`), ...read(desk, v), rows)),
      make("aside", "stack wide", facts([["Countries", where(s.markets)], ["Language", s.language], ["Valid", valid(v)], ["Internal", s.internal ? "Yes" : "No"], ["Replaces", v.replaces ? link(v.replaces_name, address(`${HOME}/${v.replaces}`)) : "Nothing"], ["File", v.file_name || "Pasted text"], ["Customers' data", v.customer_data ? "It had. It is hidden, and the file is not kept" : "None found"], ["Pieces", came]]),
        make("section", "panel", make("h2", "", "Versions"), past), meanings(desk))));
}
