// What the system suggests: at the side of the content, in the articles of a topic and in the topic map. Code has seen it by counting words, and says which ones.
import { button, link } from "./parts.js";
import { make } from "./frame.js";

const WAIT = 1500;
const SHORT = { covers: () => "Not in the description", overlap: (x, id) => `Like one in “${other(x, id).topic.name}”`, same: (x, id) => `Repeated in “${other(x, id).topic.name}”`, contradict: () => "Contradicts another", twins: () => "Its linked one says another figure", split: () => "Answers two things", dry: () => "Very dry answer", source: () => "No source" };
const other = (x, id) => x.pairs[0].a.id === id ? x.pairs[0].b : x.pairs[0].a;
export const facing = ({ address }, { a, b }, text = "See both", cls = "button") => link(text, address("/topics/compare", { a: a.id ?? a, b: b.id ?? b }), cls);

/** One suggestion, with what can be done about it. `changed` is called when the list is not as it was */
export function one(desk, x, changed) {
  const { call, address, visit, say } = desk, box = make("div", "stack tight suggestion"), wrong = make("p", "wrong"), pair = x.pairs?.[0]; wrong.setAttribute("role", "alert");
  const at = x.change.indexOf(true), piece = x.pieces[at], next = x.pieces[1 - at];      // the first of its pieces that this person may change
  async function trying(b, work) { b.disabled = true; wrong.textContent = ""; try { await work(); } catch (e) { b.disabled = false; wrong.textContent = e.message; } }
  const open = (text, path, more) => { const b = button(text, () => trying(b, async () => visit(`/drafts/${(await call("draft_open", { kind: piece.kind, card: piece.id })).id}${path}`, more))); return b; };
  const page = more => ({ kind: piece.kind, card: piece.id, ...more });
  const acts = {
    covers: () => [open("Make it easier to find", "", page({ ask: "find" }))], split: () => [open("Split it", "/reorganise", { card: piece.id, op: "split" })],
    overlap: () => [open("Clarify the descriptions", "", page({ with: next.id }))], dry: () => [open("Edit", "", page())], source: () => [open("Edit", "", page())],
    same: () => [open("Join them", "/reorganise", { card: piece.id, op: "join", with: next.id }), keep(desk, pair, trying, changed)], contradict: () => [], twins: () => [] }[x.rule];

  async function set(state, reason, b) { await trying(b, async () => { await call("suggestion_set", { id: x.id, state, was: x.state, reason }); x.state = state; state === "open" ? (paint(), say("It is back.")) : aside(state); }); }
  function aside(state) {
    const back = button("Undo", () => set("open", "", back));
    box.replaceChildren(make("p", "note", `${state === "fine" ? "It is fine as it is" : "Not now"}: ${x.says} It comes back if the piece changes.`), make("div", "row", back), wrong); say("Set aside."); back.focus();
  }
  function paint() {
    const why = make("input"), form = make("form", "stack tight boxed", make("label", "field", "Why, if you want to say it", why), make("div", "row", make("button", "", "It is fine"), button("Cancel", () => { form.hidden = true; fine.focus(); }, "plain")));
    const later = button("Not now", () => set("later", "", later), "plain"), fine = button("It is fine as it is", () => { form.hidden = false; why.focus(); }, "plain");
    why.maxLength = 500; form.hidden = true; form.onsubmit = e => { e.preventDefault(); set("fine", why.value, form.querySelector("button")); };
    box.replaceChildren(make("p", "", make("b", "", x.says)), make("p", "note", x.why), ...(x.tested ?? []).map(t => make("p", "", t)),
      ...(x.articles ? [make("details", "fold", make("summary", "", "Which articles"), make("ul", "", ...x.articles.map(a => make("li", "", link(a.name, address(`/content/article/${encodeURIComponent(a.id)}`))))))] : []),
      make("div", "row", ...(at >= 0 ? acts() : []), ...(pair ? [facing(desk, pair)] : ["dry", "source", "split"].includes(x.rule) ? [link("See it", address(`/content/article/${encodeURIComponent(x.pieces[0].id)}`), "button")] : [])),
      ...(x.can ? [make("div", "row", later, fine), form] : []), wrong);
  }
  paint();
  return box;
}

export function keep(desk, { a, b }, trying, changed) {      // two articles that stay apart on purpose
  const go = button("Keep both and warn me if they stop matching", () => trying(go, async () => { await desk.call("twin_add", { a: a.id, b: b.id }); desk.say("Linked. You will be warned if their figures stop matching."); await changed?.(); }));
  return go;
}

/** Asks until they are worked out. paint(data) also gets the states "working" and "failed" */
export function follow({ call, alive }, name, body, paint) {
  let turn = 0;
  async function load(again) {
    const now = ++turn;
    let data;
    try { data = await call(name, { ...body(), ...(again === true ? { again } : {}) }); } catch (e) { data = { state: "error", error: e.message }; }
    if (now !== turn || !alive()) return;
    paint(data); if (data.state === "working") setTimeout(() => now === turn && load(), WAIT);
  }
  return load;
}
export function unready(data, again) {      // what is said when they are not there
  if (data.state === "working") return make("p", "note", "Being worked out. It takes a few seconds after something is published.");
  return make("div", "notice", make("p", "", data.error ?? "They could not be worked out. The details are in the window where the server runs."), button("Try again", () => again(true)));
}

/** The list at the side of the content */
export function suggested(desk) {
  const box = make("aside", "panel boxed suggested"), list = make("div", "stack"); list.setAttribute("aria-live", "polite");
  const load = follow(desk, "suggestion_list", () => ({}), data => list.replaceChildren(...(data.state !== "ready" ? [unready(data, load)] : data.items.length ? [make("ul", "rows", ...data.items.map(x => make("li", "", one(desk, x, load))))] : [make("p", "", "Nothing to point out now.")])));
  box.append(make("h2", "", "The system suggests"), make("p", "note", "These are suggestions. You can change any piece even if it does not appear here."), list, link("See the topic map", desk.address("/topics")));
  list.append(make("p", "note", "Loading…")); load();
  return box;
}

/** A button that opens and closes a row of its own under the one where it is, with a suggestion */
export function under(text, columns, content) {
  let row = null;
  const b = button(text, () => {
    if (row) { row.remove(); row = null; } else { const td = make("td", "whole", content()); td.colSpan = columns; row = make("tr", "opened", td); b.closest("tr").after(row); }
    b.setAttribute("aria-expanded", !!row);
  }, "ask");
  b.setAttribute("aria-expanded", "false");
  return b;
}

/** The column "Can be improved" of the articles of a topic. cell(id) gives the one of an article, that fills itself */
export function improvements(desk, topic) {
  const cells = new Map(); let data = null;
  function fill(id) {
    const td = cells.get(id), found = data?.articles?.[id];
    td.replaceChildren(...(!data ? [make("span", "note", "Loading…")] : data.state === "working" ? [make("span", "note", "Being worked out")] : data.state !== "ready" ? [button("Try again", () => load(true))]
      : found ? [make("div", "stack tight", ...found.map(x => under(SHORT[x.rule](x, id), 4, () => one(desk, x, load))))] : [make("span", "note", "Nothing seen")]));
  }
  const load = follow(desk, "suggestion_topic", () => ({ topic }), got => { data = got; for (const id of cells.keys()) { const tr = cells.get(id).closest("tr"); if (tr?.nextSibling?.className === "opened") tr.nextSibling.remove(); fill(id); } });
  load();
  return { cell(id) { const td = make("td"); td.dataset.of = "Can be improved"; cells.set(id, td); fill(id); return td; } };
}
