// "The documents do not agree": the question, a button for each value with who says it, and what the answer means. Whoever answers does not write the pieces: the server does.
// All the texts are of documents or of the AI: they are shown as text and nothing else.
import { and, button, link, many, when } from "./parts.js";

const WEIGHT = { rules: "Rules", helps: "Helps", signal: "Signal only" };

/** `k`: a clash, as the server gives it. `done`: what the page does after each answer */
export function clash(desk, k, done) {
  const { make, call, options, say, address } = desk, error = make("p", "wrong"), more = make("div"), buttons = make("div", "row"), settled = k.state === "settled";
  error.setAttribute("role", "alert");
  const every = () => node.querySelectorAll("button");
  async function send(name, body, text) {
    for (const b of every()) b.disabled = true; error.textContent = "";
    try { await call(name, { id: k.id, revision: k.revision, ...body }); say(text); await done(); }
    catch (e) { for (const b of every()) b.disabled = false; error.textContent = e.message; if (e.status === 409) error.append(" ", button("See how it is now", done)); }
  }
  const from = v => v.published && !v.sources.length ? "What is published" : and(v.sources.map(s => `${s.name} (${WEIGHT[s.weight] ?? "without a weight"})`));
  async function choose(v) {
    if (!v.less) return send("clash_settle", { chosen: v.n }, `${v.value} stays.`);
    const pick = make("select"), go = make("button", "main", `Use ${v.value}`), form = make("form", "stack boxed"), given = (await call("source_list")).sources.filter(s => s.standing === "in_use" && s.weight !== "signal" && s.reads && !v.sources.some(x => x.id === s.id));
    form.append(make("p", "", "You have chosen the source with less weight. A document that supports it is needed, and Risk and compliance will be told."));
    if (given.length) { options(pick, [["", "Choose one"], ...given.map(s => [s.id, s.name])], ""); pick.required = true; form.append(make("label", "field", "Which document supports it?", pick)); }
    else form.append(make("p", "note", "There is no other document in use. Add it first in Sources."));
    form.append(make("div", "row", ...(given.length ? [go] : [link("Add a source", address("/sources/new"), "button")]), button("Cancel", () => { more.replaceChildren(); buttons.querySelector("button")?.focus(); }, "plain")));
    form.onsubmit = e => { e.preventDefault(); send("clash_settle", { chosen: v.n, document: Number(pick.value) }, `${v.value} stays, and Risk and compliance will be told.`); };
    more.replaceChildren(form); form.querySelector("select, a").focus();
  }
  const value = v => {
    const b = button("", () => choose(v).catch(e => { error.textContent = e.message; }), "value");
    b.append(make("b", "", v.value), make("span", "", from(v))); b.disabled = !k.answers;
    if (settled) b.setAttribute("aria-pressed", v.n === k.chosen);
    return b;
  };
  buttons.classList.add("values"); buttons.append(...(k.state === "noted" ? [] : k.values.map(value)));
  const inside = [];
  if (k.state === "noted") inside.push(make("p", "", `${and(k.values.filter(v => v.sources.some(s => s.weight === "signal")).map(v => `${from(v)}: ${v.value}`))}. It proves nothing, so nothing changes, but its department should know that somebody does it another way.`));
  else if (settled) inside.push(make("p", "said-text", k.says), make("p", "note", `Answered by ${k.by}, ${when(k.at)}.${k.document ? ` It is supported by “${k.document.name}”.` : ""} ${k.signed ? "A piece that says it is already signed, so it cannot be changed here." : k.answers ? "It can be changed until a piece that says it is signed." : ""}`));
  else inside.push(make("p", "note", `${k.equal ? "They weigh the same." : "The first one weighs more."} ${k.pieces.length ? "Until somebody answers, these pieces cannot be sent to be signed:" : "No piece says it yet."}`));
  if (k.pieces.length && k.state !== "noted") inside.push(make("ul", "", ...k.pieces.map(p => make("li", "", p.name))));
  if (k.state === "asked") inside.push(make("p", "notice", `${k.asked_to} has been asked. The affected pieces wait; the rest can go on.`));
  if (k.state !== "noted" && !k.answers && !settled) inside.push(make("p", "note", `Only the owner of ${k.team ?? "its department"} or Risk and compliance can answer.`));
  const unsure = k.asks ? [button("I do not know, ask Risk and compliance", () => send("clash_ask", {}, "Risk and compliance has been asked."), "plain")] : [];
  const node = make("article", `panel clash ${k.state}`, make("header", "", make("h3", "", k.state === "noted" ? "Somebody does it another way" : settled ? "Answered" : "The documents do not agree"), make("span", "note small push", k.everywhere || !k.countries.length ? "All countries" : and(k.countries))),
    make("p", "strong", k.question), buttons, more, ...inside, ...(unsure.length ? [make("div", "row", ...unsure)] : []), error);
  return node;
}

/** "What this version changes", in the page of a source. Nothing, if it changes nothing of what is written */
export async function affected(desk, source, done) {
  const { make, call, say } = desk, r = await call("source_compare", { source });
  if (r.nothing) return null;
  const error = make("p", "wrong"), day = r.on && new Date(r.on).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  error.setAttribute("role", "alert");
  const again = r.list.filter(x => x.how === "again"), links = r.list.filter(x => x.how === "link"), needs = r.calls > 0;
  const go = button(r.pieces ? `Change ${many(r.pieces, "piece")}` : "Tell their owners", async () => {
    go.disabled = true; error.textContent = "";
    try { await call("source_apply", { source, version: r.version }); say(r.pieces ? "Writing the drafts…" : "Told."); await done(); } catch (e) { go.disabled = false; error.textContent = e.message; }
  }, "main");
  const names = all => make("ul", "rows", ...all.map(x => make("li", "stack tight", make("b", "", x.name), ...(x.sentences ?? [x.text]).map(t => make("p", "note said-text", `“${t}”`)))));
  const part = (title, note, all) => all.length ? [make("h3", "", title), make("p", "note", note), names(all)] : [];
  return make("section", "panel", make("h2", "", `What version ${r.version} changes in the pieces`), make("p", "strong", r.says),
    ...part("Written again", "A draft with the before and after, for somebody to sign.", again),
    ...part("Only the link to the document", "The document says the same with other words, so the sentence stays.", links),
    ...part("Without a proof", "The passage is no longer there. What is published stays, and its owner decides.", r.lost),
    ...(day ? [make("p", "notice", `This version is valid from ${day}. The drafts can be signed now, and they are published when that day begins.`)] : []),
    ...(needs && !r.engine.ready ? [make("p", "notice", `${r.engine.key} is not set, so the model cannot be called. Stop the server, set it and start it again.`)] : r.busy ? [make("p", "notice", "Another run is going on now. Wait until it finishes.")]
      : r.may ? [make("div", "row", go, make("span", "note", needs ? `${many(r.calls, "call")} to the model (${r.engine.model}). ${r.cost == null ? "Price not known yet" : r.cost < .01 ? "Less than $0.01" : `About $${r.cost.toFixed(2)}`}.` : "It does not call the model."))] : [make("p", "note", "Only the owner of its department can apply it.")]), error);
}
