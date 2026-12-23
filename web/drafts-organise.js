// Moving, splitting and joining the articles of a draft: /drafts/<id>/reorganise, with ?card= for the article and &op= for what to do.
// The form is painted once. What follows from it, before and after, is asked to the server a moment after each change, and nothing is saved until the button is pressed.
import { button, facts, link, many, marked, noModel } from "./parts.js";
import { make } from "./frame.js";

const WAIT = 350, PARTS = 4, COMMON = "*";
const OPS = [["move", "Move to another topic"], ["split", "Split in two"], ["join", "Join two"], ["own_answer", "Give a country its own answer"]];
const HALVES = [["A", "The first"], ["B", "The second"]];
const STATE = { changed: ["Changes", "tag wait"], new: ["New", "tag good"], removed: ["It goes", "tag bad"] };
const price = n => n == null ? "price not known yet" : n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;
let turn = 0;

/** Some choices of which one is pressed. all: [[value, text]] */
function pick(name, all, value, chosen) {
  const row = make("div", "tabs"); row.setAttribute("role", "group"); row.setAttribute("aria-label", name);
  const paint = now => { for (const b of row.children) b.setAttribute("aria-pressed", b.dataset.value === now); };
  row.append(...all.map(([v, text]) => { const b = button(text, () => { paint(v); chosen(v); }); b.dataset.value = v; return b; }));
  paint(value); row.put = paint;
  return row;
}
const field = (text, input, help) => make("label", "field", text, input, ...(help ? [make("small", "", help)] : []));
const area = (value, rows = 3) => { const t = make("textarea"); t.value = value ?? ""; t.rows = rows; t.maxLength = 10000; return t; };
const titled = (text, ...inside) => make("section", "panel", make("h2", "", text), ...inside);

export async function organise(box, desk, id) {
  const { call, address, visit, options, say, alive } = desk, asked = new URLSearchParams(location.search), card = asked.get("card");
  const trail = (...more) => { const t = make("nav", "crumbs", link("Content", address("/content")), link("Drafts", address("/drafts")), ...more); t.setAttribute("aria-label", "Where you are"); return t; };
  const heading = make("div", "", make("h1", "", "Change how the content is organised"), make("p", "note", "Sometimes the text is right but in the wrong place, or answers too many things. Each change stays in a draft."));
  if (!card) {
    const { draft, pieces } = await call("draft_get", { id }), articles = pieces.filter(p => p.kind === "article" && p.state !== "removed");
    return box.append(make("div", "", trail(link(draft.title, address(`/drafts/${id}`))), make("div", "head", heading)), articles.length ? titled("Which article?", make("ul", "list", ...articles.map(p => make("li", "", link(p.name, address(`/drafts/${id}/reorganise`, { card: p.id }))))))
      : make("div", "empty", make("p", "", "This draft has no article yet. Open the one that you want to move, split or join, and press Change."), link("See the content", address("/content"), "button")));
  }
  const data = await call("organise_get", { draft: id, card }), { article, can } = data, home = address(`/drafts/${id}`, { kind: "article", card });
  const top = make("div", "", trail(link(data.draft.title, address(`/drafts/${id}`)), ...(article.name === data.draft.title ? [] : [link(article.name, home)])), make("div", "head", heading), make("p", "", make("b", "", article.name), ...(article.topic ? [make("span", "note", ` Topic: ${article.topic}`)] : [])));
  if (data.draft.says || !can.all && !can.markets.length) return box.append(top, make("div", "notice", make("p", "", data.draft.says || "You can read this article, but not change it."), link("Back to the draft", home, "button")));

  const allowed = op => op === "move" ? can.all && data.topics.length : op === "own_answer" ? can.markets.length : can.all;
  const why = { move: can.all ? "This company has no topics of its own: the program makes one from each concept, so nothing can be moved." : "", own_answer: "" };
  let op = OPS.map(o => o[0]).find(o => o === asked.get("op") && allowed(o)) ?? OPS.map(o => o[0]).find(allowed), form, seen = 0, timer = null, busy = false, dirty = false, last = null;
  const forms = {}, holder = make("div"), error = make("p", "wrong"), result = make("div", "stack wide"), follows = make("aside", "stack wide");
  const go = button("Save in the draft and test", save, "main"), state = make("span", "note"); error.setAttribute("role", "alert");

  // ---- Each operation: its form, and what it asks for. `ready` says why nothing can be asked yet
  function other(name, chosen) {      // another article: those alike first, or any by its words
    const list = make("div", "stack tight"), input = make("input"), look = make("form", "row gap", field("Search for another", input), make("button", "", "Search")), said = make("p", "note"); input.type = "search"; input.maxLength = 200;
    const paint = (all, value) => list.replaceChildren(...all.map(a => {
      const radio = make("input"); radio.type = "radio"; radio.name = name; radio.value = a.id; radio.checked = a.id === value; radio.onchange = () => chosen(a);
      return make("label", "check", radio, make("span", "", a.name, ...(a.topic ? [make("span", "note", ` ${a.topic}`)] : [])));
    }));
    look.onsubmit = async e => {
      e.preventDefault(); if (!input.value.trim()) return;
      try {
        const { articles } = await call("content_search", { words: input.value }), all = articles.items.map(x => ({ id: x.id, name: x.name.join("") })).filter(a => a.id !== card).slice(0, 10);
        paint(all); said.textContent = all.length ? "" : "Nothing with those words."; say(many(all.length, "article"));
      } catch (x) { said.textContent = x.message; }
    };
    return { node: make("div", "stack", list, look, said), paint };
  }

  function move() {
    const picked = new Set([card]), to = make("select"), name = make("input"), covers = area("", 2), fresh = make("div", "stack boxed", field("Name of the new topic", name), field("What it is about", covers, "It is what the assistant reads to decide which topic to open.")), remove = new Set();
    const search = asked.get("to"), says = make("p", "note"), rows = [article, ...data.same_topic];
    options(to, [["", "Choose a topic…"], ["new", "Create a new topic here"], ...data.topics.map(t => [t.id, `${t.name} (${many(t.n, "article")})`])], data.topics.some(t => t.id === search) ? search : "");
    const paint = () => { fresh.hidden = to.value !== "new"; const t = data.topics.find(x => x.id === to.value); says.textContent = t ? `${t.covers}. ${t.department}` : ""; };
    to.onchange = () => { remove.clear(); paint(); changed(); }; name.maxLength = 300; name.oninput = covers.oninput = changed; paint();
    const checks = rows.map(a => { const c = make("input"); c.type = "checkbox"; c.checked = picked.has(a.id); c.onchange = () => { c.checked ? picked.add(a.id) : picked.delete(a.id); remove.clear(); changed(); }; return make("label", "check", c, a.name); });
    const set = make("fieldset", "", make("legend", "", "Which articles"), ...checks.slice(0, 1), ...(checks.length > 1 ? [make("details", "fold", make("summary", "", `${many(checks.length - 1, "more article")} of “${article.topic}”`), make("div", "stack tight", ...checks.slice(1)))] : []));
    return { node: make("div", "stack", make("p", "note", "It goes where a customer would look for it. For example, whoever asks about their accountant thinks about who can see their account, not about which account to choose."), set, field("Where it goes", to), says, fresh), remove,
      ready: () => !picked.size ? "Choose at least one article." : to.value ? "" : "Choose where it goes.",
      given: () => ({ op: "move", articles: [...picked], ...(to.value === "new" ? { new: { name: name.value, covers: covers.value } } : { to: to.value }), remove: [...remove] }) };
  }

  function split() {
    const sides = {}, about = { A: make("input"), B: make("input") }, add = { A: make("input"), B: make("input") }, tests = {}, rows = {}, ask = button("Propose a division", divide), said = make("p", "wrong"), told = make("p", "note"); let proposal = null;
    said.setAttribute("role", "alert");
    const line = (x, all) => { const p = pick(`Where it goes: ${x.text}`, all, undefined, v => { sides[x.id] = v; changed(); }); rows[x.id] = p; return make("li", "place", make("p", "said-text", x.text), p); };
    const both = [...HALVES, ["both", "Both"], ["out", "Take it out"]], one = [...HALVES, ["out", "Take it out"]], names = { [COMMON]: "The common text", ...data.markets };
    const places = data.divide.texts.map(t => make("div", "stack tight", make("h3", "", names[t.market]), ...(t.market === COMMON && t.used_in.length < Object.keys(data.markets).length ? [make("p", "note", t.used_in.length ? `Used in ${t.used_in.map(m => data.markets[m]).join(", ")}.` : "No country uses it: each one has its own.")] : []),
      make("ul", "rows", ...data.divide.questions.filter(q => q.market === t.market && q.market !== COMMON).map(q => line(q, one)), ...t.sentences.map(s => line(s, both)))));
    const loose = data.divide.questions.filter(q => q.market !== COMMON && !data.divide.texts.some(t => t.market === q.market));
    for (const x of Object.values(about)) { x.maxLength = data.longest.about; x.oninput = changed; } for (const x of Object.values(add)) { x.maxLength = data.longest.name; x.oninput = changed; }
    async function divide() {
      ask.disabled = true; said.textContent = ""; ask.textContent = "Dividing…"; say("Dividing…");
      try {
        const got = await call("organise_divide", { draft: id, revision: data.draft.revision, article: card }); if (!alive()) return;
        proposal = got.proposal; Object.assign(sides, got.sides); for (const [k, v] of Object.entries(got.sides)) rows[k]?.put(v);
        for (const k of "AB") if (!about[k].value) about[k].value = got.about[k];
        const left = Object.keys(rows).filter(k => !sides[k]).length; told.textContent = `${got.why} It is only a proposal: look at each sentence.${left ? ` It has left ${many(left, "one")} for you to place.` : ""}`; say(told.textContent); changed();
      } catch (e) { said.textContent = e.message; } finally { ask.disabled = !data.engine.ready; ask.textContent = "Propose a division"; }
    }
    ask.disabled = !data.engine.ready;
    const checks = data.tests.map(t => make("li", "place", make("div", "", make("p", "said-text", `“${t.text}”`), make("p", "note small", `${t.kind === "phrase" ? "Phrase" : "Test question"}, ${t.country}, ${t.language}`)), pick(`Which one it belongs to: ${t.text}`, HALVES, undefined, v => { tests[t.key] = v; changed(); })));
    return { node: make("div", "stack wide", make("div", "stack", make("p", "note", "Say where each question and each sentence goes. The first keeps its address, its versions and its history. The second is new."),
        make("div", "row", ask, make("span", "note", data.engine.ready ? `One call to ${data.engine.model} with your key: ${price(data.cost)}.` : "")), ...(data.engine.ready ? [] : [noModel(data.engine)]), said, told),
      titled("The questions", make("ul", "rows", ...[...data.divide.questions.filter(q => q.market === COMMON), ...loose].map(q => line(q, one))), make("div", "pair", field("Another question for the first", add.A), field("Another question for the second", add.B))),
      titled("What it answers", ...places, make("div", "pair", field("What the first one is about", about.A, "It is written in the gap of a country that says nothing about it."), field("What the second one is about", about.B, "Such as: deadline to reply"))),
      ...(checks.length ? [titled("Its test questions and phrases", make("p", "note", "Say which one each belongs to. Those that you leave stay with the first, and are marked."), make("ul", "rows", ...checks))] : [])),
      ready: () => Object.keys(sides).length || add.B.value.trim() ? "" : "Say where each question and each sentence goes.",
      given: () => ({ op: "split", article: card, sides, tests, about: { A: about.A.value, B: about.B.value }, add: { A: [add.A.value].filter(x => x.trim()), B: [add.B.value].filter(x => x.trim()) }, ...(proposal ? { proposal } : {}) }) };
  }

  function join() {
    let with_ = null, keep = "this", table = "", choices = {}; const remove = new Set(), stays = make("div"), compare = make("div", "stack");
    const chosen = a => { with_ = a; choices = {}; table = ""; compare.replaceChildren(); remove.clear();
      stays.replaceChildren(field("Which one stays, with its address and its history", (() => { const s = make("select"); options(s, [["this", article.name], ["other", a.name]], keep); s.onchange = () => { keep = s.value; choices = {}; table = ""; remove.clear(); changed(); }; return s; })())); changed(); };
    const find = other("join-with", chosen), start = data.alike.find(a => a.id === asked.get("with")) ?? data.same_topic.find(a => a.id === asked.get("with"));
    find.paint([...(start && !data.alike.includes(start) ? [start] : []), ...data.alike], start?.id); if (start) queueMicrotask(() => chosen(start));
    function paint(reply) {      // what each one says in each country, and what stays. Painted again only if the texts are others, so as not to take away what is being typed
      const now = JSON.stringify(reply.rows.map(r => [r.market, r.a, r.b])); if (now === table) return mark(reply); table = now;
      const [a, b] = keep === "this" ? [article.name, with_.name] : [with_.name, article.name];
      compare.replaceChildren(make("h3", "", "What each one says today, and what will stay"), ...reply.rows.map(r => {
        const text = area(r.text ?? "", 3), typed = field(`New text for ${r.market === COMMON ? "every country without its own" : r.name}`, text), only = make("p", "note"), box = make("div", "stack boxed");
        typed.hidden = true; text.oninput = () => { choices[r.market] = { text: text.value }; changed(); };
        const all = [...(r.a ? [["A", "The one of the first"]] : []), ...(r.b ? [["B", "The one of the second"]] : []), ...(r.market !== COMMON && r.a && r.b && r.own.length < 2 && !r.own.length ? [["common", "The common one"]] : []), ["new", "A new text"]];
        const ways = pick(`What stays: ${r.name}`, all, r.choice, v => { typed.hidden = v !== "new"; if (v === "common") delete choices[r.market]; else choices[r.market] = v === "new" ? { text: text.value } : v; if (v === "new") text.focus(); changed(); });
        const side = (name, x, own) => make("div", "", make("h4", "", `${name}${own ? ", its own answer" : ""}`), x ? make("p", "said-text", x) : make("p", "note", "It does not exist here"));
        box.append(make("div", "row", make("h4", "part", r.name), only), make("div", "versus", side(a, r.a, r.own.includes("A")), side(b, r.b, r.own.includes("B"))), ...(r.same || r.market === COMMON && !r.used_in.length && !r.b ? [] : [ways, typed]));
        box.dataset.of = r.market; box.ways = ways; box.only = only;
        return box;
      }));
      mark(reply);
    }
    function mark(reply) {
      for (const b of compare.querySelectorAll("[data-of]")) {
        const r = reply.rows.find(x => x.market === b.dataset.of), open = reply.open.some(x => x.at === r.market);
        b.ways.put(typeof r.choice === "object" && r.choice ? "new" : r.choice);
        b.only.textContent = open ? "Choose which one stays" : r.same ? "They say the same" : r.figures ? "Different figures" : ""; b.only.className = open ? "tag bad" : r.figures ? "tag wait" : "note";
      }
    }
    return { node: make("div", "stack wide", make("div", "stack", make("p", "note", "Their questions are added up without repeating any. A country's own answer is never lost unless you choose another."), make("fieldset", "", make("legend", "", "Which article is joined with this one"), find.node), stays), compare), remove, paint,
      ready: () => with_ ? "" : "Choose the other article.", given: () => ({ op: "join", keep: keep === "this" ? card : with_.id, other: keep === "this" ? with_.id : card, choices, remove: [...remove] }) };
  }

  function own() {
    const where = data.answers.filter(a => a.exists && can.markets.includes(a.market)), select = make("select"), text = area("", 4), says = make("p", "note"), first = where.find(a => a.market === asked.get("market")) ?? where.find(a => !a.own) ?? where[0];
    options(select, where.map(a => [a.market, a.name]), first.market);
    const paint = () => { const a = data.answers.find(x => x.market === select.value); text.value = a.answer; says.textContent = a.own ? "It has its own answer already: this one would replace it." : "It gets the common answer now."; };
    select.onchange = () => { paint(); changed(); }; text.oninput = changed; paint();
    return { node: make("div", "stack wide", make("div", "stack", field("Country", select), says, field("What is answered there", text)),
        titled("What each country says today", facts(data.answers.map(a => [a.name, a.exists ? make("div", "stack tight", make("span", `tag ${a.own ? "other" : ""}`, a.own ? "Its own answer" : "The common one"), make("p", "said-text", a.answer)) : make("span", "tag", "Does not exist here")])))),
      ready: () => text.value === data.answers.find(x => x.market === select.value).answer ? "Write what is answered there." : "", given: () => ({ op: "own_answer", article: card, market: select.value, answer: text.value }) };
  }
  const make_ = { move, split, join, own_answer: own };

  // ---- Before, after, what is updated by itself and what to look at first
  function changed() { dirty = true; clearTimeout(timer); timer = setTimeout(look, WAIT); go.disabled = true; state.textContent = ""; }
  async function look() {
    clearTimeout(timer); const now = ++turn, mine = form, missing = form.ready();
    error.textContent = ""; go.disabled = true;
    if (missing) { last = null; follows.replaceChildren(); return void result.replaceChildren(make("p", "note", `${missing} Then you will see here how it is left.`)); }
    try {
      const got = await call("organise_try", { draft: id, revision: data.draft.revision, ...form.given() }); if (now !== turn || mine !== form || !alive()) return;
      last = got; form.paint?.(got); paint(got);
    } catch (e) {
      if (now !== turn || mine !== form || !alive()) return;
      last = null; result.replaceChildren(); follows.replaceChildren(); error.textContent = e.message; if (e.status === 409) stale();
    }
  }
  function stale() { result.replaceChildren(make("div", "row", button("See it as it is now", () => visit(`/drafts/${id}/reorganise`, { card, op })))); }
  function piece(p) {
    const part = c => make("div", "stack tight", make("h4", "part", c.name), make("div", "versus", make("div", "", make("h4", "", "Before"), marked(c.before, "del")), make("div", "", make("h4", "", "After"), marked(c.after, "ins"))));
    const more = p.parts.slice(PARTS);
    return make("div", "stack", make("div", "row", make("h3", "", p.name), make("span", STATE[p.state][1], STATE[p.state][0]), ...(p.kind === "topic" ? [make("span", "note", "Topic")] : [])), ...(p.state === "removed" ? [make("p", "note", "It will not exist when the draft is published. Its history stays, and says where it went.")] : [...p.parts.slice(0, PARTS).map(part), ...(more.length ? [make("details", "fold", make("summary", "", `${many(more.length, "more part")} that ${more.length === 1 ? "changes" : "change"}`), make("div", "stack", ...more.map(part)))] : [])]));
  }
  function notice(n) {
    const box = make("div", `notice${n.kind === "empty" && !n.removed ? " bad" : ""}`, make("p", "", n.text));
    if (n.kind === "alike") box.append(make("ul", "", ...n.articles.map(a => make("li", "", a.name))), ...(form.given().articles?.length === 1 ? n.articles.slice(0, 1).map(a => button(`Join it with “${a.name}”`, () => visit(`/drafts/${id}/reorganise`, { card, op: "join", with: a.id }))) : []));
    if (n.kind === "covers") box.append(link("Adjust the description", address(`/drafts/${id}`, { kind: "topic", card: n.topic }), "button"));
    if (n.kind === "empty" && form.remove) { const c = make("input"); c.type = "checkbox"; c.checked = !!n.removed; c.onchange = () => { c.checked ? form.remove.add(n.topic) : form.remove.delete(n.topic); changed(); }; box.append(make("label", "check", c, "Remove that topic too")); }
    return box;
  }
  function paint(r) {
    result.replaceChildren(make("h2", "", "Before and after"), ...r.pieces.map(piece));
    const auto = [];
    if (op === "move") auto.push("The phrases and the test questions expect the new topic: they follow their article.");
    if (r.tests.length) auto.push(`${many(r.tests.length, "test")}, of questions and phrases, will ask about ${op === "join" ? "the one that stays" : "the second"}.`);
    if (op === "split") auto.push("Both keep the concepts of the article.");
    if (op === "join") auto.push("The one that goes stays in the history, with a link to the one that stays.");
    if (op === "own_answer") auto.push("Nothing else. The other countries stay as they are.");
    if (op !== "own_answer") auto.push("It changes when the draft is published. Its test in the draft already counts with it.");
    const first = [...r.open.map(x => make("p", "notice bad", x.text)), ...(r.unsure ? [make("p", "notice", `Nobody has said which one ${many(r.unsure, "test")} belong${r.unsure === 1 ? "s" : ""} to. They stay with the first, marked.`)] : []), ...r.notices.map(notice)];
    follows.replaceChildren(titled("Look at this first", ...(first.length ? first : [make("p", "", make("span", "tag good", "Nothing to look at"))])), ...(r.lost.length ? [titled("What will not be said any more", make("ul", "", ...r.lost.map(x => make("li", "", `“${x.text}”, in ${x.where}`))))] : []),
      titled("It is updated by itself", ...(auto.length ? [make("ul", "", ...auto.map(x => make("li", "", x)))] : [])));
    go.disabled = busy || !r.ready; state.textContent = r.ready ? r.says : `${many(r.open.length, "thing")} to decide first`; say(state.textContent);
  }
  async function save() {
    if (!last?.ready || busy) return;
    busy = true; go.disabled = true; error.textContent = "";
    try { const made = await call("organise_save", { draft: id, revision: data.draft.revision, ...form.given() }); dirty = false; onbeforeunload = null; await visit(`/drafts/${id}`, { kind: made.kind, card: made.card }, "#improve"); }
    catch (e) { busy = false; error.textContent = e.message; error.scrollIntoView({ block: "center" }); if (e.status === 409) stale(); else go.disabled = false; }
  }

  // ---- The page
  const tabs = pick("What to do", OPS.filter(o => allowed(o[0])), op, value => { op = value; desk.move(`/drafts/${id}/reorganise`, { card, op }); open(); });
  function open() { form = forms[op] ??= make_[op](); holder.replaceChildren(form.node); look(); }
  open();
  box.append(top, ...(data.draft.waits ? [make("p", "notice", "This draft is waiting for a signature. If you change something, the request is withdrawn.")] : []), ...(!can.all ? [make("p", "notice", "You can only give an answer of its own to your countries. Whoever owns the article can move it, split it or join it.")] : why.move && !data.topics.length ? [make("p", "note", why.move)] : []),
    tabs, make("div", "columns edit organise", make("div", "stack wide", holder, make("section", "panel", error, result)), follows), make("div", "foot", state, make("div", "row push", link("Cancel", home, "button"), go)));
  onbeforeunload = e => { if (alive() && dirty && last) e.preventDefault(); };
}

// ---- In the draft: how it was organised, with what can be undone whole, and the tests that nobody has placed
/** `page`: act(name, args, focus, done) changes the draft */
export function steps(desk, id, page) {
  const { call, address, say } = desk, node = make("section", "panel"); let seen = "";
  node.id = "steps"; node.tabIndex = -1;
  function painted(all, write) {
    node.hidden = !all.length; const now = JSON.stringify([all, write]); if (now === seen) return; seen = now;
    node.replaceChildren(make("h2", "", "How it was organised"), ...all.map(s => {
      const under = make("div", "stack"), undo = button("Undo this change", () => page.act("organise_undo", { draft: id, step: s.id }, null, sure), "plain"); undo.setAttribute("aria-label", `Undo this change: ${s.says}`);
      function sure(reply) {
        if (!reply.lost) { desk.visit(`/drafts/${id}`, reply.piece ? { kind: reply.piece.kind, card: reply.piece.id } : {}); say("Undone"); return true; }
        const yes = button("Undo it all", () => page.act("organise_undo", { draft: id, step: s.id, sure: true }, null, sure), "danger");
        under.replaceChildren(make("div", "boxed stack", make("p", "", "Something was changed on top of it, and would be lost:"), make("ul", "", ...reply.lost.map(x => make("li", "", x))), make("div", "row", yes, button("Leave it", () => { under.replaceChildren(); undo.focus(); })))); yes.focus(); say("Something would be lost"); return true;
      }
      return make("div", "stack tight", make("p", "", s.says), make("p", "note", `By ${s.by}.`), ...(s.lost.length ? [make("details", "fold", make("summary", "", `${many(s.lost.length, "sentence")} not said any more`), make("ul", "", ...s.lost.map(x => make("li", "", `“${x.text}”, in ${x.where}`))))] : []),
        ...(s.unsure ? [make("div", "notice", make("p", "", `Nobody has said which half ${many(s.unsure, "test")} belong${s.unsure === 1 ? "s" : ""} to. Meanwhile, the first.`), button("Say which", () => place(s, under)))] : []), ...(write ? [make("div", "row", undo)] : []), under);
    }));
  }
  async function place(s, under) {
    try {
      const got = await call("organise_tests", { draft: id, step: s.id }), said = {}, go = button("Save", () => page.act("organise_belongs", { draft: id, step: s.id, tests: said }, null, () => { desk.visit(location.pathname, Object.fromEntries(new URLSearchParams(location.search)), "#steps"); return true; }), "main"); go.disabled = true;
      const names = [["A", got.halves[0]?.name ?? "The first"], ["B", got.halves[1]?.name ?? "The second"]];
      under.replaceChildren(make("div", "stack", ...got.tests.map(t => make("div", "stack tight", make("p", "said-text", `“${t.text}”`), make("p", "note small", `${t.country}, ${t.language}`), ...(got.can ? [pick(`Which one it belongs to: ${t.text}`, names, undefined, v => { said[t.key] = v; go.disabled = false; })] : []))), ...(got.can ? [make("div", "row", go)] : [])));
      under.querySelector("button")?.focus();
    } catch (e) { under.replaceChildren(make("p", "wrong", e.message)); }
  }
  return { node, painted };
}
