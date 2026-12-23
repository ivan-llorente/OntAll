// What each country says of its own: /markets?market= (what has changed in the originals, and all its own texts) and /markets/<kind>/<id>?market= (&original=, the draft that is going to change it), to decide on one.
// Only what that country says is written here. The AI is only called by a button that says how much it costs.
import { signature } from "./drafts-ask.js";
import { improve } from "./drafts-test.js";
import { and, button, fold, link, many, marked, noModel, or, origin, sort, table, when } from "./parts.js";

const price = n => n == null ? "price not known yet" : n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;
const STATE = { pending: ["Pending", "tag wait"], decided: ["Decided", "tag good"], not_applicable: ["Not applicable", "tag"] };
const own = all => all.map(x => all.length > 1 ? `${x.name}: ${x.text}` : x.text).join("\n") || "Only its source";

export async function show(box, desk, kind, id) {
  return kind && id ? decide(box, desk, kind, id) : list(box, desk);
}

// ---- The country
async function list(box, desk) {
  const { call, make, address, move, options, say, alive } = desk, pick = make("select"), title = make("h1"), note = make("p", "note"), page = make("div", "stack wide"), wrong = make("p", "wrong"); wrong.setAttribute("role", "alert");
  let data;
  const at = (x, more = {}) => address(`/markets/${x.kind}/${encodeURIComponent(x.id)}`, { market: data.market, ...more });
  const changes = x => x.changed.map(c => make("div", "stack tight", ...(x.changed.length > 1 ? [make("h4", "part", c.name)] : []), marked(c.before, "del"), marked(c.after, "ins"))).concat(x.style ? [make("span", "tag", "Only the wording changes")] : []);
  const state = r => [make("span", STATE[r.state][1], STATE[r.state][0]), ...(r.did ? [make("p", "note", `${r.did}.${r.by ? ` ${r.by}, ${when(r.at)}.` : ""}`)] : r.state === "not_applicable" ? [make("p", "note", "The original is again as it was, or the piece was removed.")] : [])];
  const pieces = all => make("ul", "rows", ...all.map(x => make("li", "stack tight", make("div", "row", link(x.name, x.own ? at(x) : address(`/content/${x.kind}/${encodeURIComponent(x.id)}`)), make("span", "note", sort(x.kind))), ...(x.own ? [make("p", "said-text", own(x.own))] : []))));

  function paint() {
    const n = data.pending, mine = data.rows.some(r => r.decides);
    title.textContent = n ? `${data.country}: ${many(n, "original")} ${n === 1 ? "has" : "have"} changed and ${mine ? "your" : "its"} answer is different` : `${data.country}: no original waits for a decision`;
    note.textContent = `${data.who.length ? `${or(data.who)} ${data.who.length === 1 ? "decides" : "decide"} here.` : data.covers ? "Nobody reviews the countries in this company, so the owner of each piece decides." : "Nobody reviews this country now."} Until then, customers get what ${data.country} says today.`;
    page.replaceChildren(
      make("section", "panel", make("h2", "", "Originals that have changed"), data.rows.length ? table(["Piece", "What changed in the original", `What ${data.country} says`, "Since", "State"], data.rows.map(r => [[r.there ? link(r.name, at(r)) : make("span", "", r.name), make("p", "note", sort(r.kind))], changes(r), make("p", "said-text", own(r.own)), when(r.since), state(r)]), "variants")
        : make("p", "", `No original has changed where ${data.country} has its own text.`)),
      ...(data.soon.length ? [make("section", "panel", make("h2", "", "Originals that are going to change"), make("p", "note", "They wait for a signature. You can prepare yours now, and publish both at once."), table(["Piece", "What is going to change", `What ${data.country} says`], data.soon.map(x => [[link(x.name, at(x, { original: x.draft })), make("p", "note", sort(x.kind))], changes(x), make("p", "said-text", own(x.own))]), "variants"))] : []),
      make("section", "panel", make("h2", "", `What ${data.country} says of its own (${data.own.length})`), data.own.length ? make("div", "stack", ...groups(data.own)) : make("p", "", "It takes the original in everything.")),
      make("section", "panel", make("h2", "", `What does not exist in ${data.country} (${data.none.length})`), data.none.length ? fold("See them", pieces(data.none)) : make("p", "", "Everything exists here.")),
      ...(data.rules.length ? [make("section", "panel", make("h2", "", "Rules"), make("p", "note", `A rule can be stricter in ${data.country} than in the rest: a shorter time, a lower maximum.`), make("ul", "rows", ...data.rules.map(x => make("li", "row", link(x.name, at(x)), ...(x.own ? [make("span", "tag other", "Its own")] : [])))))] : []));
  }
  const groups = all => [...new Set(all.map(x => x.kind))].map(k => { const some = all.filter(x => x.kind === k); return fold(`${sort(k)} (${some.length})`, pieces(some)); });
  async function load(market) {
    const got = await call("market_list", market ? { market } : {}); if (!alive()) return;
    data = got; wrong.textContent = ""; move("/markets", { market: data.market }); options(pick, Object.entries(data.markets), data.market); paint();
  }
  pick.onchange = async () => { try { await load(pick.value); say(title.textContent); } catch (e) { pick.value = data.market; wrong.textContent = e.message; } };
  await load(new URLSearchParams(location.search).get("market"));
  box.append(make("div", "head", make("div", "", title, note)), make("label", "field narrow", "Country", pick), wrong, page);
}

// ---- One piece in one country
async function decide(box, desk, kind, id) {
  const { call, make, address, say, alive } = desk, asked = Object.fromEntries(new URLSearchParams(location.search));
  const piece = { kind, card: id, ...(asked.market ? { market: asked.market } : { market: (await call("market_list", {})).market }), ...(Number(asked.original) ? { original: Number(asked.original) } : {}) };
  const head = make("div", "head"), top = make("div", "stack"), texts = make("div", "stack wide"), work = make("section", "panel"), after = make("div", "stack wide"), rest = make("div", "stack wide"), wrong = make("p", "wrong"); wrong.setAttribute("role", "alert");
  let data = await call("market_get", piece), proposal = null, fields = [], source = null, panels = null, shown = 0;

  const there = at => address(`/content/${kind}/${encodeURIComponent(id)}`, { market: at });
  const waits = () => data.draft && data.draft.written;
  async function again(got) { data = got ?? await call("market_get", piece); if (alive()) paint(); }
  async function doing(b, text, job) {      // a button that is working, and what went wrong
    const was = b.textContent, all = [...work.querySelectorAll("button")].map(x => [x, x.disabled]); for (const [x] of all) x.disabled = true; b.textContent = text; wrong.textContent = "";
    try { await job(); } catch (e) {
      if (!alive()) return;
      wrong.textContent = e.message;
      if (e.status === 409) wrong.append(" ", button("See how it is now", () => again().catch(x => { wrong.textContent = x.message; })));
      for (const [x, off] of all) x.disabled = off; b.textContent = was; allow(); wrong.scrollIntoView({ block: "nearest" });
    }
  }
  const save = (b, what, more, done) => doing(b, "Saving…", async () => { const got = await call("market_save", { ...piece, do: what, version: data.version, revision: data.draft?.revision ?? 0, ...more }); proposal = null; await again(got); say(done); (after.querySelector("#signature") ?? after).scrollIntoView({ block: "start" }); });

  const notice = (...inside) => make("div", "notice", make("p", "", ...inside));

  // ---- The three texts
  function three(t) {
    const column = (name, all, tag) => make("div", "", make("h4", "", name), marked(all, tag)), changed = data.state === "draft" || data.state === "pending";
    return make("div", "stack tight", make("h3", "", t.name), ...(t.style ? [make("p", "", make("span", "tag", "Only the wording changes"))] : changed && !t.changed ? [make("p", "note", "The original does not change here.")] : []),
      !changed ? make("div", "versus", column("The original", [t.before.join("")]), column(data.country, t.here, "mark"))
        : make("div", "versus three", column(data.state === "draft" ? "The original, published" : "The original before", t.before, "del"), column(data.state === "draft" ? "The original, proposed" : "The original now", t.after, "ins"), column(`${data.country}, published`, t.here, "mark")));
  }

  // ---- What they write
  function field(t, n) {
    if (!t.form) return null;
    if (t.form === "conditions") {
      const inputs = t.value.map(c => { const x = make("input"); if (c.number) { x.type = "number"; x.min = 0; x.step = "any"; } else x.readOnly = true; x.value = Array.isArray(c.value) ? c.value.join(", ") : c.value; return x; });
      return { node: make("fieldset", "", make("legend", "", t.name), ...t.value.map((c, i) => make("label", "field narrow", `${c.thing.replaceAll("_", " ").replaceAll("-", " ").replace(".", ": ")} ${({ "<=": "at most", ">=": "at least", "=": "is", "!=": "is not", in: "is one of" })[c.how] ?? c.how}`, inputs[i]))), inputs, value: () => ({ field: t.field, numbers: t.value.map((c, i) => c.number ? inputs[i].value === "" ? NaN : Number(inputs[i].value) : null) }) };
    }
    const input = make("textarea"); input.rows = t.line ? 1 : 4; input.id = `market-${n}`; input.maxLength = 10000; input.value = t.value;
    return { key: `${t.field}/${t.line}`, node: make("label", "field", t.name, input, ...(t.form === "list" ? [make("small", "", "One on each line.")] : [])), inputs: [input], put: x => { input.value = x; }, value: () => ({ field: t.field, line: t.line, text: input.value }) };
  }
  let first = "";
  const written = () => JSON.stringify([fields.map(f => f.inputs.map(x => x.value)), source?.value]);
  function allow() { const b = work.querySelector("#market-save"); if (b) b.disabled = written() === first; }
  const signs = names => names.length ? names.map(x => x.length ? or(x) : "nobody can now").join(", and then ") : "nobody";

  function deciding() {
    const c = data.country, rule = kind === "policy", changes = [];
    fields = data.texts.map(field).filter(Boolean); source = null;
    if (data.source.text !== null) { source = make("input"); source.maxLength = 2000; source.value = data.source.text; }
    for (const x of [...fields.flatMap(f => f.inputs), ...(source ? [source] : [])]) x.addEventListener("input", allow);
    const others = data.texts.filter(t => !t.form), go = button(waits() ? "Save the changes" : "Save as a draft", () => save(go, "change", { texts: fields.map(f => f.value()), ...(source ? { source: source.value } : {}), ...(proposal ? { proposal: proposal.proposal } : {}) }, "Saved in a draft. Customers do not get it until somebody signs."), "main"); go.id = "market-save";
    const combine = button(`Combine · ${price(data.combine.cost)}`, () => doing(combine, "Combining…", async () => {
      proposal = await call("market_combine", { ...piece, version: data.version }); if (!alive()) return;
      const got = proposal; await again(); for (const x of got.texts) fields.find(f => f.key === `${x.field}/${x.line}`)?.put(x.text);
      proposal = got; told(); allow(); say(`A text for ${c}. Read it before you save it.`); fields[0]?.inputs[0].focus();
    }));
    const keep = button(`Keep ${c}'s`, () => doing(keep, "Saving…", async () => { await again(await call("market_keep", { ...piece, version: data.version })); say("Noted. Nothing changes for customers."); head.querySelector("h1").focus(); }));
    const sure = make("div"), ask = (what, text, yes, ...more) => { const b = button(yes, () => save(b, what, {}, "Saved in a draft. Customers do not get it until somebody signs."), what === "not_here" ? "danger" : "main"); sure.replaceChildren(make("div", "notice", make("div", "stack", make("p", "", text), ...more, make("div", "row", b, button("Leave it", () => { sure.replaceChildren(); }))))); b.focus(); };
    const adopt = button("Adopt the original", () => ask("adopt", `${c}'s own text is deleted (${and(data.loses.map(x => x.toLowerCase()))}), and it says what the rest say.${data.original ? " If this is published before the original changes, customers get the original of today: publish both together." : ""} ${signs(data.signs.adopt)} will sign.`, "Put it in a draft"));
    const out = button("Do not offer it here", () => ask("not_here", `The piece stops existing in ${c}. It is high risk. ${signs(data.signs.not_here)} will sign.`, "Put it in a draft", make("h4", "", "What a customer who asks will hear"), make("p", "", data.silence)));
    combine.disabled = !data.combine.engine.ready; combine.id = "market-combine";
    if (data.combine.can) changes.push(combine); if (data.keep) changes.push(keep); if (data.adopt) changes.push(adopt);
    const by = rule ? `If it is stricter than now and than in the rest, ${signs(data.signs.stricter)} will sign. If it is not, or the program cannot tell, ${signs(data.signs.change)} will.` : data.signs.change ? `As you have written it, ${signs(data.signs.change)} will sign.` : "";
    work.replaceChildren(make("h2", "", rule ? `The rule in ${c}` : `Proposal for ${c}`), ...(changes.length ? [make("div", "row", ...changes)] : []),
      ...(data.combine.can ? [data.combine.engine.ready ? make("p", "note", `Combine puts ${c}'s figures in the new wording. It is one call to ${data.combine.engine.model} with your key, and you read it before it is saved.`) : noModel(data.combine.engine)] : []),
      ...(data.needs_own ? [make("p", "note", "Here each country needs its own text, so the original cannot be adopted.")] : []), sure, make("div", "stack told"), ...fields.map(f => f.node),
      ...others.map(t => make("p", "note", `${t.name} is not written here: `, )).map((p, n) => { p.append(link("change it in a draft", there(data.market)), "."); p.dataset.of = others[n].field; return p; }),
      ...(fields.length ? [...(source ? [make("label", "field", `Source for ${c}`, source, make("small", "", "An address, or the name of a document. What only this country says needs its own."))] : [make("div", "stack tight", make("h4", "", `Source for ${c}`), origin(data.source.own))]), make("p", "", by), ...(["in_review", "scheduled"].includes(data.draft?.state) ? [make("p", "notice", "Your draft is waiting for a signature or to be published. If you change something, that is withdrawn.")] : []), make("div", "row", go)] : [make("p", "", `${c} takes the original.`)]), wrong,
      ...(rule ? [] : [make("div", "row", out)]));
    first = written(); told(); allow();
  }
  function told() {      // what the AI says of its proposal
    const at = work.querySelector(".told"); if (!at) return;
    at.replaceChildren(...(proposal ? [make("div", "notice", make("div", "stack", make("p", "", `The AI proposes this text. Nothing is saved yet.${proposal.why ? ` ${proposal.why}` : ""}`), ...(proposal.lost.length ? [make("p", "", `It no longer says ${and(proposal.lost)}.`)] : []),
      ...(proposal.facts.length ? [make("ul", "", ...proposal.facts.map(f => make("li", "", make("b", "", f.says), `: ${f.text}.`)))] : [])))] : []));
  }

  // ---- The draft, once there is one
  function drafted() {
    if (!waits()) { panels = null; shown = 0; return void after.replaceChildren(); }
    if (shown !== data.draft.id) {
      shown = data.draft.id; const ready = async () => { if (written() !== first) { wrong.textContent = "Save what you have written first."; return false; } return true; }, revision = () => data.draft.revision, act = async (name, args) => { await call(`draft_${name}`, { id: shown, revision: revision(), ...args }); await again(); };
      const sign = signature(desk, shown, { revision, ready, here: async () => again() }), test = improve(desk, shown, { act, revision, ready, painted: () => sign.changed() });
      test.node.querySelector("h2").textContent = `What the chat would answer in ${data.country}`;
      panels = { sign, test };
      after.replaceChildren(notice("It is in a draft, and customers do not get it yet. ", link("See the draft", address(`/drafts/${shown}`))), ...(data.original ? [make("p", "note", "The test uses the original that is published today, not the proposed one.")] : []), test.node, sign.node);
    }
    panels.test.changed(); panels.sign.changed();
  }

  function paint() {
    const c = data.country, h = make("h1", "", data.state === "none" ? `“${data.name}” does not exist in ${c}` : data.state === "draft" ? `“${data.name}” in ${c}: the original is going to change` : data.state === "pending" ? `“${data.name}” in ${c}: the original has changed` : `“${data.name}” in ${c}`); h.tabIndex = -1;
    const says = data.state === "none" ? "Customers of this country do not get it." : !data.own ? `${c} takes the original.` : `${c} has its own ${data.figures ? "figures" : "text"}. ${["draft", "pending"].includes(data.state) ? `The new original does not overwrite ${data.figures ? "them" : "it"}: you decide what is adopted.` : "The original has not changed since somebody looked at it."}`;
    head.replaceChildren(make("div", "", h, make("p", "note", says)), make("div", "row", ...(data.kind === "policy" && data.state !== "none" ? [link("Add a requirement", address(`/policies/${encodeURIComponent(id)}`, { market: data.market }), "button")] : []), link("See it in Content", there(data.market), "button")));
    top.replaceChildren(...(data.since ? [make("p", "note", `It changed ${when(data.since)}.`)] : []), ...(data.original ? [notice("The change of the original waits to be published: ", link(data.original.title, address(`/reviews/${data.original.id}`)), ". You can prepare yours now and publish both at once.")] : []),
      ...data.others.map(d => notice(`${d.by || "Somebody"} also has a draft with what ${c} says: `, link(`draft ${d.id}`, address(`/drafts/${d.id}`)), ".")));
    texts.replaceChildren(...(data.texts.length && (data.own || data.state === "draft") ? [make("section", "panel", make("h2", "", data.texts.some(t => t.changed) ? "Three texts" : "Two texts"), ...data.texts.map(three))] : []));
    if (data.decides) { work.hidden = false; deciding(); } else { work.hidden = !data.exists; work.replaceChildren(make("h2", "", "The decision"), make("p", "", data.who.length ? `Only whoever reviews ${c} decides: ${or(data.who)}.` : `Nobody reviews ${c} now. Ask the access administrator.`)); }
    drafted();
    rest.replaceChildren(make("section", "panel", make("h2", "", Object.keys(data.markets).length > 1 ? "Every country" : "The country"), make("ul", "rows", ...data.countries.map(x => { const li = make("li", "row", make("b", "", x.name), make("span", x.state === "own" ? "tag other" : x.state === "none" ? "tag bad" : "tag", x.says)); if (x.id === data.market) li.append(make("span", "note", "This one")); else if (x.state === "own") li.append(link(`See ${x.name}`, address(`/markets/${kind}/${encodeURIComponent(id)}`, { market: x.id }))); return li; })),
      make("p", "note", "The country comes from the contract, not from the language. Somebody who writes in German with a Spanish contract gets Spain's answer.")));
  }
  paint();
  const trail = make("nav", "crumbs", link("Content", address("/content")), link("Countries", address("/markets", { market: data.market }))); trail.setAttribute("aria-label", "Where you are");
  box.append(make("div", "", trail, head), top, texts, work, after, rest);
}
