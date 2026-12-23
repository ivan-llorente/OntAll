// What came out of the documents: /sources/review/<topic>, the pieces beside the passages that prove them, and /sources/loose, the passages that no piece uses.
// All the texts are of documents or of the AI: they are shown as text and nothing else.
import { and, button, facts, fold, link, many, risk } from "./parts.js";
import { signature } from "./drafts-ask.js";
import { crumbs, day, placed, WEIGHTS } from "./sources.js";
import { clash } from "./sources-clashes.js";
import { turn } from "./sources-turn.js";

const MARK = { none: ["Without a document", "tag wait"], published: ["Already published, without a document", "tag"], gap: ["Something is missing", "tag bad"], no_rule: ["Without a source that rules", "tag wait"] };
const KIND = { article: "Answer", product: "Product", service: "Service", reason: "Reason", procedure: "Guide for the staff", policy: "Policy", action: "Action" };
const wrong = make => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };

// ---- One topic
export async function review(box, desk, topic) {
  const { make, call, address, visit, say } = desk, which = Number(new URLSearchParams(location.search).get("draft")), r = await call("extract_review", { topic, ...(which ? { draft: which } : {}) }), d = r.draft, n = r.pieces?.length ?? 0;
  const here = `/sources/review/${encodeURIComponent(topic)}`, reload = () => visit(here, d && r.drafts.length > 1 ? { draft: d.id } : {}), clashing = r.clashes.filter(k => ["open", "asked"].includes(k.state)).length;
  const again = r.owns ? await turn(desk, { topic }, reload) : null;
  const count = [n && many(n, "piece"), clashing && `${clashing} clash${clashing === 1 ? "" : "es"}`, r.told?.length && `${many(r.told.length, "rule")} described`, r.gaps && many(r.gaps, "gap")].filter(Boolean);
  const title = make("h1", "", d ? `${r.name}: ${count.length ? and(count) : "nothing to change"}` : r.name);
  box.append(make("div", "", crumbs(desk), make("div", "head", make("div", "", title, make("p", "note", d ? `Written by the AI from the documents, ${day(r.at)}. Nothing reaches customers yet.` : "What the documents say about this topic, turned into pieces that somebody signs.")),
    make("div", "row", link("See the topic", address(`/content/topic/${encodeURIComponent(topic)}`), "button"), ...(d ? [link("Open the draft", address(`/drafts/${d.id}`), "button")] : []), ...(r.next && r.next.id !== topic ? [link(`Next topic: ${r.next.name}`, address(`/sources/review/${encodeURIComponent(r.next.id)}`), "button")] : [])))));
  if (d && d.state === "published") title.nextSibling.textContent = `Written by the AI from the documents, ${day(r.at)}. It is published.`;
  if (d?.on) title.nextSibling.append(` ${d.state === "published" ? "It was for" : "It is for"} ${day(d.on)}: ${d.state === "published" ? "that day it was published" : "it can be signed now, and it is published when that day begins"}.`);
  if (r.drafts.length > 1) { const tabs = make("nav", "tabs", ...r.drafts.map(x => { const a = link(x.on ? `For ${day(x.on)}` : `Draft ${x.id}`, address(here, { draft: x.id })); if (x.id === d?.id) a.setAttribute("aria-current", "page"); return a; })); tabs.setAttribute("aria-label", "The drafts of this topic"); box.append(tabs); }
  if (r.clashes.length) box.append(make("section", "stack wide clashes", ...r.clashes.map(k => clash(desk, k, reload))));
  const loose = r.loose ? [make("p", "", link(`${many(r.loose, "passage")} of this topic ${r.loose === 1 ? "has" : "have"} no place`, address("/sources/loose")))] : [];
  if (!d) {
    box.append(make("div", "empty", make("h2", "", "Nothing has been written yet"), make("p", "", r.read ? `${many(r.read, "passage")} ${r.read === 1 ? "speaks" : "speak"} of it.` : "No passage about it has been read yet."), ...(r.owns ? [] : [make("p", "note", "Only the owner of its department can start it.")])), ...loose, ...(again ? [again] : []));
    return;
  }

  // The same number on both sides. Choosing it lights what it joins
  const number = new Map(r.passages.map((p, i) => [p.id, i + 1])), left = new Map(), right = new Map();
  let lit = null;
  function light(id, from) {
    lit = lit === id ? null : id;
    for (const [k, all] of [...left, ...right]) for (const x of all) { x.classList.toggle("lit", k === lit); x.querySelectorAll("button.ref").forEach(b => { if (Number(b.dataset.of) === k) b.setAttribute("aria-pressed", k === lit); }); }
    if (!lit) return say("Nothing is marked.");
    const to = (from === "left" ? right : left).get(id)?.[0]; if (to?.closest("details")) to.closest("details").open = true; to?.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    say(`Passage ${number.get(id)}: it proves ${many(right.get(id)?.length ?? 0, "sentence")}.`);
  }
  const ref = (id, from) => { const b = button(String(number.get(id)), () => light(id, from), "ref"); b.dataset.of = id; b.setAttribute("aria-pressed", "false"); b.setAttribute("aria-label", `Passage ${number.get(id)}`); return b; };
  const remember = (map, id, node) => { map.has(id) ? map.get(id).push(node) : map.set(id, [node]); };

  const says = r.passages.map(p => {
    const li = make("li", "", ref(p.id, "left"), make("div", "stack tight", ...(p.cells ? [facts(p.cells.map(([h, v]) => [h || "No heading", v || make("span", "note", "Empty")]))] : [make("p", p.text ? "said-text" : "note", p.text ?? p.hidden)]),
      make("p", "note small", ...(p.source ? [link(p.source_name, address(`/sources/${p.source}`))] : [p.source_name]), ` · ${[p.weight && WEIGHTS[p.weight][0], placed(p), p.place.section, p.language, p.date && `From ${day(p.date)}`].filter(Boolean).join(" · ")}`),
      ...(p.old ? [make("p", "note small", "The document has changed since then.")] : [])));
    remember(left, p.id, li); return li;
  });
  const sentence = s => {
    const li = make("li", "", make("div", "", make("span", "said-text", s.text), ...(s.countries?.length ? [make("span", "note", ` Only in ${s.countries.join(", ")}.`)] : []), ...(s.mark ? [" ", make("span", MARK[s.mark][1], MARK[s.mark][0])] : [])), make("div", "refs", ...s.passages.map(id => ref(id, "right"))));
    for (const id of s.passages) remember(right, id, li); return li;
  };
  const part = f => make("div", "stack tight", make("h4", "part", [f.name, f.country].filter(Boolean).join(", "), ...(f.internal ? [" ", make("span", "tag", "Only for the staff")] : [])), make("ul", "proved", ...f.sentences.map(sentence)));
  // Each piece is opened by itself: what nobody has opened is counted, and it is said before sending it
  const open = ["open", "returned"].includes(d.state), closed = new Set(r.pieces.filter(p => p.by_ai && !p.opened)), told_ = make("p", "note");
  const tell = () => { told_.textContent = !open || !n ? "" : closed.size ? `You have not opened ${closed.size} of ${n}.` : `You have opened ${n === 1 ? "it" : `all ${n}`}.`; };
  tell();
  const knows = r.pieces.map(p => {
    const box = make("details", "panel piece", make("summary", "", make("h3", "", p.name), make("span", "note small", KIND[p.kind] ?? p.kind), make("span", "tag", p.new ? "New" : "Changes a piece"), ...(p.risk === "high" ? [risk(p.risk)] : []), ...(p.waits ? [make("span", "tag bad", "Waits for an answer")] : []), ...(p.by_ai ? [] : [make("span", "tag other", "Changed by a person")])),
      ...(p.why ? [make("p", "note small", `${p.risk[0].toUpperCase()}${p.risk.slice(1)} risk: ${p.why}`)] : []), ...p.fields.map(part), ...(r.may_edit && open ? [make("div", "row", link("Change it", address(`/drafts/${d.id}`, { kind: p.kind, card: p.id }), "button"))] : []));
    box.ontoggle = async () => { if (!box.open || !closed.has(p)) return; closed.delete(p); tell(); try { await call("piece_open", { draft: d.id, kind: p.kind, card: p.id }); } catch (e) { closed.add(p); tell(); say(e.message); } };
    return box;
  });
  const apart = r.waiting && r.waiting < n && open && r.owns ? [button(`Set apart the ${r.waiting === 1 ? "one that waits" : `${r.waiting} that wait`}, to go on with the rest`, async e => {
    const b = e.target; b.disabled = true; refused.textContent = "";
    try { const got = await call("clash_apart", { id: d.id, revision: d.revision }); say("They are in another draft."); visit(here, { draft: got.draft }); } catch (x) { b.disabled = false; refused.textContent = x.message; }
  })] : [], refused = wrong(make);
  const told = r.told.length ? [make("section", "panel", make("h3", "", "Rules and actions"), make("p", "note", "The documents describe them. A person writes their conditions: these texts are not in the draft."), ...r.told.map(t => make("div", "stack tight", make("h4", "part", [KIND[t.kind], t.of].filter(Boolean).join(": ")), make("ul", "proved", ...t.sentences.map(sentence)))))] : [];
  const out = r.refused.length ? [fold(`What code took out (${r.refused.length})`, make("ul", "rows", ...r.refused.map(x => make("li", "", make("div", "", x.why), ...(x.text ? [make("p", "note said-text", `“${x.text}”`)] : []), make("div", "note small", x.piece)))))] : [];
  const same = r.same.length ? [fold(`${many(r.same.length, "piece")} already ${r.same.length === 1 ? "says" : "say"} the same`, make("ul", "", ...r.same.map(x => make("li", "", x.name))))] : [];
  box.append(make("div", "against", make("section", "stack", make("h2", "", "What the documents say"), says.length ? make("ol", "quoted", ...says) : make("p", "note", "No passage proves anything here."), ...loose),
    make("section", "stack wide", make("h2", "", "What the chat would know"), told_, ...(apart.length ? [make("div", "row", ...apart), refused] : []), ...(knows.length || told.length ? knows : [make("p", "note", "Nothing changes: no piece came out, or what is published already says it.")]), ...told, ...same, ...out)));
  const last = make("div", "columns edit"), ask = n ? signature(desk, d.id, { ready: async () => true, first: () => { const p = box.querySelector("details.piece:not([open])"); if (p) { p.open = true; p.querySelector("summary").focus(); } }, revision: () => d.revision, sends: `Send the ${many(n, "piece")} to be signed` }) : null;
  if (ask) { last.append(ask.node); ask.changed(); }
  if (again) last.append(again);
  box.append(last);
}

// ---- The passages without a place
export async function loose(box, desk) {
  const { make, call, address, visit, say, options } = desk, r = await call("loose_list"), c = r.counts;
  const count = (n, text, cls = "") => make("div", cls, make("dt", "", text), make("dd", "", n.toLocaleString("en-GB")));
  box.append(make("div", "", crumbs(desk), make("div", "head", make("div", "", make("h1", "", "Passages without a place"), make("p", "note", "They say something, and no piece uses it. Say what to do with each one.")))));
  if (!r.total) return void box.append(make("div", "empty", make("h2", "", "No document has been read yet"), make("p", "", "First add a source and say how much it weighs."), link("See the sources", address("/sources"), "button")));
  box.append(make("dl", "metrics", count(c.loose, "without a place", "first"), count(c.used, "used in a piece"), count(c.not_knowledge, "not knowledge"), count(c.history, "history"), count(c.future, "for later"), ...(c.unread ? [count(c.unread, "not read yet")] : []), ...(c.waiting ? [count(c.waiting, "read, not written yet")] : [])));
  if (r.no_kind) box.append(make("p", "notice", `No kind of piece fits ${many(r.no_kind, "passage")}. If they are many, the assistant may need a new kind.`));
  if (r.unseen) box.append(make("p", "note", `${many(r.unseen, "more passage")} ${r.unseen === 1 ? "is" : "are"} of sources with internal content of other departments.`));
  if (!r.groups.length) return void box.append(make("div", "empty", make("h2", "", c.unread || c.waiting ? "Nothing here yet" : "Every passage has a place"), make("p", "", c.unread || c.waiting ? "They appear here once the passages have been read and written." : "There is nothing to decide.")));

  const pieces = new Map(r.pieces.map(p => [`${p.name} (${KIND[p.kind].toLowerCase()})`, p])), all = make("datalist", "", ...[...pieces.keys()].map(x => { const o = make("option"); o.value = x; return o; })); all.id = "pieces";
  function ways(p, li) {
    const inside = make("div"), error = wrong(make), buttons = make("div", "row");
    const send = async (body, b) => {
      b.disabled = true; error.textContent = "";
      try {
        const got = await call("loose_decide", { passage: p.id, ...body });
        if (got.draft) return void visit(`/drafts/${got.draft.id}`, { kind: got.draft.kind, card: got.draft.card });
        const said = { not_knowledge: "It is not knowledge.", asked: "Asked.", no_kind: "Noted: no kind of piece fits." }[body.decision];
        li.replaceChildren(make("div", "note small", placed(p)), make("p", "note", said)); li.tabIndex = -1; li.focus(); say(said);
      } catch (e) { b.disabled = false; error.textContent = e.message; }
    };
    const form = (go, get, ...fields) => () => { const b = make("button", "main", go), f = make("form", "boxed stack", ...fields, make("div", "row", b, button("Cancel", () => { inside.replaceChildren(); buttons.querySelector("button")?.focus(); }))); f.onsubmit = e => { e.preventDefault(); const body = get(); body ? send(body, b) : 0; }; inside.replaceChildren(f); f.querySelector("input,select").focus(); };
    const name = make("input"), topic = make("select"), which = make("input"), who = make("select");
    name.required = which.required = true; name.maxLength = 200; which.setAttribute("list", "pieces"); which.placeholder = "Write part of its name";
    options(topic, r.topics.map(t => [t.id, t.name]), r.topics.some(t => t.id === p.topic) ? p.topic : r.topics[0]?.id); options(who, r.people.map(x => [x.id, x.name]), r.people[0]?.id);
    if (r.topics.length) buttons.append(button("Create a piece", form("Create it", () => ({ decision: "piece", topic: topic.value, name: name.value }), make("label", "field", "What would a customer ask?", name), make("label", "field", "Topic", topic))));
    if (r.pieces.length) buttons.append(button("Add it to an existing one", form("Open that piece", () => { const x = pieces.get(which.value); if (!x) { error.textContent = "Choose one of the list."; return null; } return { decision: "existing", kind: x.kind, card: x.id }; }, make("label", "field", "Which one?", which))));
    if (p.settles) { const b = button("It is not knowledge", () => send({ decision: "not_knowledge" }, b)); buttons.append(b); }
    if (r.people.length && (r.topics.length || r.pieces.length)) buttons.append(button("Ask somebody", form("Ask", () => ({ decision: "asked", to: who.value }), make("label", "field", "Who?", who, make("small", "", "They see it at the top of this page.")))));
    if (p.settles && !p.no_kind) { const b = button("No kind of piece fits", () => send({ decision: "no_kind" }, b)); buttons.append(b); }
    return buttons.childNodes.length ? [buttons, inside, error] : [make("p", "note", "Somebody of its department decides.")];
  }
  const passage = p => {
    const li = make("li", "");
    li.append(make("div", "note small", link(p.source_name, address(`/sources/${p.source}`)), make("div", "", placed(p)), make("div", "", WEIGHTS[p.weight][0])), make("div", "stack tight",
      ...(p.asked ? [make("p", "", make("span", "tag wait", p.asked.id === desk.me.id ? `${p.asked.by} asks you` : `Asked to ${p.asked.name}`))] : []), ...(p.no_kind ? [make("p", "", make("span", "tag other", "No kind of piece fits"))] : []),
      p.cells ? facts(p.cells.map(([h, v]) => [h || "No heading", v || make("span", "note", "Empty")])) : make("p", "said-text", p.text), ...ways(p, li)));
    return li;
  };
  box.append(all, ...r.groups.map(g => make("section", "panel", make("h2", "", `${g.name} (${g.passages.length})`), make("ol", "passages", ...g.passages.map(passage)))));
}
