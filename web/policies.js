// The rules of the assistant: /policies (all of them), /policies/<id> (a policy) and /policies/actions/<id> (an action), with ?market= (what one country asks for) and ?draft=.
// Its three forms side by side, whether they say the same, and what would have happened with it. Code works all of that out; the AI is only called by the button that says how much it costs.
import { signature } from "./drafts-ask.js";
import { dates } from "./review-dates.js";
import { and, button, capital, fold, link, many, noModel, origin, table, when } from "./parts.js";

const price = n => n == null ? "price not known yet" : n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;
const WAY = { widens: "tag wait", mixed: "tag wait", restricts: "tag good" }, HOW = { "=": "is", "!=": "is not", "<=": "is at most", ">=": "is at least", in: "is one of" };
const STATE = { open: "being written", returned: "sent back", in_review: "waiting for a signature", scheduled: "signed" };
const NAMES = { rule: "What it says", checks: "What the code checks", conditions: "What the code checks", if_fails: "What the customer hears if it is not met", say_if_not: "What the customer hears if it is not met", level: "What it takes to do it", policies: "Policies that it has to meet" };
const RESULT = { allowed: ["It becomes allowed", "tag wait"], refused: ["It becomes refused", "tag bad"], other: ["Something else is asked for first", "tag"] };

export async function show(box, desk, ...path) {
  return !path[0] ? list(box, desk) : path[0] === "actions" ? path[1] ? rule(box, desk, "action", path[1]) : desk.visit("/policies") : rule(box, desk, "policy", path[0]);
}

const at = (kind, id) => `/policies/${kind === "action" ? "actions/" : ""}${encodeURIComponent(id)}`;

// ---- All of them
async function list(box, desk) {
  const { call, make, address } = desk, data = await call("policy_list", {});
  const about = (kind, r) => [link(r.name, address(at(kind, r.id))), make("p", "note", `${r.department}${r.used.length ? `. For: ${and(r.used)}` : ""}${r.level ? `. Level: ${r.level}` : ""}`)];
  const state = r => [make("div", "row", ...(r.own.length ? [make("span", "tag other", `Its own in ${and(r.own)}`)] : []), ...(r.reports ? [make("span", "tag bad", many(r.reports, "report"))] : []), ...(!r.own.length && !r.reports && !r.drafts.length ? [make("span", "note", "The same everywhere")] : [])),
    ...r.drafts.map(d => make("p", "note", link("A draft", address(`/drafts/${d.id}`)), ` of ${d.by ?? "the AI"}, ${STATE[d.state]}`))];
  const part = (kind, name, note, rows) => make("section", "panel", make("h2", "", name), make("p", "note", note), rows.length ? table([kind === "policy" ? "Policy" : "Action", "What the code checks", "Now"], rows.map(r => [about(kind, r), r.checks, state(r)]), "ruled") : make("p", "", kind === "policy" ? "This company has no policies." : "This company has no actions."));
  box.append(make("div", "head", make("div", "", make("h1", "", "Policies"), make("p", "note", "Code checks them before every action. The assistant can neither change them nor go past them."))),
    make("div", "stack wide", part("policy", "Policies", "What has to be met, whatever the customer says.", data.policies), part("action", "Actions", "What the assistant can do. Each one has conditions of its own, and the policies that it has to meet.", data.actions)));
}

// ---- One
async function rule(box, desk, kind, id) {
  const { call, make, address, visit, move, options, say, alive } = desk, asked = Object.fromEntries(new URLSearchParams(location.search)), where = at(kind, id);
  const piece = { kind, card: id, ...(asked.market ? { market: asked.market } : {}), ...(Number(asked.draft) ? { draft: Number(asked.draft) } : {}) };
  const head = make("div", "head"), top = make("div", "stack"), form = make("form", "panel policy"), notes = make("section", "panel"), past = make("section", "panel"), due = make("section", "panel"), after = make("div"), trail = make("nav", "crumbs", link("Policies", address("/policies")));
  trail.setAttribute("aria-label", "Where you are"); notes.setAttribute("aria-live", "polite");
  let data = await call("policy_get", piece), panel = null, typed = null, trying = false, tryingFailed = "";
  const checks = kind === "policy" ? "checks" : "conditions", hears = kind === "policy" ? "if_fails" : "say_if_not";
  const copy = x => JSON.parse(JSON.stringify(x)), now = f => data.fields[f].now ?? (f === checks || f === "policies" ? [] : ""), dirty = () => JSON.stringify(sending()) !== "{}";
  const fresh = () => { typed = Object.fromEntries(Object.keys(data.fields).map(f => [f, copy(now(f))])); };
  const sending = () => Object.fromEntries(Object.keys(data.fields).filter(f => JSON.stringify(typed[f]) !== JSON.stringify(now(f))).map(f => [f, typed[f]]));
  const failing = (node, e) => { node.textContent = e.message; if (e.status === 409) node.append(" ", button("See how it is now", again)); };

  async function again() {
    try { const got = await call("policy_get", piece); if (alive()) { data = got; fresh(); paint(); attempt(); } } catch (e) { say(e.message); }
  }
  function came(got) {
    data = got; if (data.draft) { piece.draft = data.draft.id; move(where, { market: piece.market, draft: piece.draft }); }
    fresh(); paint();
  }

  // ---- The three forms
  function condition(c, n) {
    const about = data.data[c[0]] ?? { name: c[0], type: "text", how: ["="] }, thing = make("select"), how = make("select"), old = (data.fields[checks].before ?? []).find(x => x[0] === c[0]), off = !data.can;
    const list_ = typed[checks];
    const first = a => a.type === "number" ? 0 : a.type === "yesno" ? false : a.choices ? a.choices[0].id : "";
    options(thing, Object.entries(data.data).filter(([k, x]) => !x.unseen || k === c[0]).map(([k, x]) => [k, capital(x.name)]), c[0]); options(how, about.how.map(x => [x, HOW[x]]), c[1]);
    thing.id = `c-${n}-thing`; how.id = `c-${n}-how`; thing.disabled = how.disabled = off;
    thing.onchange = () => { const a = data.data[thing.value]; list_[n] = [thing.value, a.how[0], first(a)]; painted(thing.id); };
    how.onchange = () => { const many_ = how.value === "in"; list_[n] = [c[0], how.value, many_ ? Array.isArray(c[2]) ? c[2] : c[2] === "" ? [] : [c[2]] : Array.isArray(c[2]) ? c[2][0] ?? first(about) : c[2]]; painted(how.id); };
    let value;
    if (c[1] === "in" && about.choices) value = make("fieldset", "", make("legend", "", "Value"), make("div", "row", ...about.choices.map(x => { const tick = make("input"); tick.type = "checkbox"; tick.disabled = off; tick.checked = c[2].includes(x.id); tick.onchange = () => { c[2] = about.choices.map(y => y.id).filter(y => y === x.id ? tick.checked : c[2].includes(y)); allow(); }; return make("label", "check", tick, capital(x.name)); })));
    else if (about.type === "yesno") { value = make("select"); options(value, [["true", "Yes"], ["false", "No"]], String(c[2])); value.onchange = () => { c[2] = value.value === "true"; allow(); }; }
    else if (about.choices) { value = make("select"); options(value, about.choices.map(x => [x.id, capital(x.name)]), c[2]); value.onchange = () => { c[2] = value.value; allow(); }; }
    else {
      value = make("input"); value.value = Array.isArray(c[2]) ? c[2].join(", ") : c[2] ?? "";
      if (about.type === "number") { value.type = "number"; value.step = "any"; value.required = true; } else value.maxLength = 200;
      value.oninput = () => { c[2] = about.type === "number" ? value.value === "" ? null : Number(value.value) : c[1] === "in" ? value.value.split(",").map(x => x.trim()).filter(Boolean) : value.value; allow(); };
    }
    const others = about.type === "number" ? Object.entries(data.data).filter(([k, x]) => x.type === "number" && k !== c[0]) : [], against = make("select"), datum = typeof c[2] === "string" && about.type === "number";
    if (others.length) { options(against, [["", "A number"], ...others.map(([k, x]) => [k, capital(x.name)])], datum ? c[2] : ""); against.id = `c-${n}-against`; against.disabled = off; against.onchange = () => { c[2] = against.value || 0; painted(against.id); }; }
    let shown = value;
    if (value.tagName !== "FIELDSET") { value.id = `c-${n}-value`; value.disabled = off; shown = make("label", "field short", "Value", value); }
    const same = old && JSON.stringify(old) === JSON.stringify(c), was = !data.draft?.changed && same ? "" : same ? "As before" : old ? `Before: ${HOW[old[1]]} ${says(old)}` : data.fields[checks].before ? "New" : "";
    return make("li", "condition", make("div", "row", make("label", "field grow", "Datum", thing), make("label", "field", "Comparison", how), ...(others.length ? [make("label", "field", "With", against)] : []), ...(datum ? [] : [shown]),
      ...(off ? [] : [button("Remove", () => { list_.splice(n, 1); painted("c-add"); }, "plain")])), ...(was ? [make("p", "note", was)] : []));
  }
  const one = (about, x) => typeof x === "boolean" ? x ? "yes" : "no" : about?.choices?.find(y => y.id === x)?.name ?? data.data[x]?.name ?? String(x);
  const says = ([k, , x]) => Array.isArray(x) ? x.map(y => one(data.data[k], y)).join(", ") : one(data.data[k], x);

  function conditions() {
    const all = typed[checks], gone = (data.fields[checks].before ?? []).filter(x => !all.some(y => y[0] === x[0])), add = button("Add a condition", () => { const [k, x] = Object.entries(data.data).find(([k, x]) => !x.unseen && !all.some(y => y[0] === k)) ?? Object.entries(data.data)[0]; all.push([k, x.how[0], x.type === "number" ? 0 : x.type === "yesno" ? false : x.choices ? x.choices[0].id : ""]); painted(`c-${all.length - 1}-thing`); });
    add.id = "c-add";
    return make("div", "stack tight", make("h3", "", NAMES[checks]), all.length ? make("ul", "rows", ...all.map(condition)) : make("p", "", "Nothing is checked here."), ...gone.map(x => make("p", "note", `Removed: ${data.data[x[0]]?.name ?? x[0]} ${HOW[x[1]]} ${says(x)}`)), ...(data.can ? [make("div", "row", add)] : []),
      make("p", "from", make("b", "", "In words, as it is saved: "), data.words.now), ...(data.words.before !== data.words.now ? [make("p", "note", `Before: ${data.words.before}`)] : []));
  }
  function text(f) {
    const area = make("textarea"); area.id = `f-${f}`; area.rows = 3; area.maxLength = 5000; area.value = typed[f]; area.readOnly = !data.can; area.oninput = () => { typed[f] = area.value; allow(); };
    const was = data.fields[f].before;
    return make("div", "stack tight", make("label", "field", make("h3", "", NAMES[f]), area), ...(was && was !== now(f) ? [make("p", "note", `Before: “${was}”`)] : []));
  }
  /** Where the rule comes from. A new figure without it cannot be approved. What is written here is added to the sources that already say what they prove */
  function source() {
    const input = make("input"), was = now("source"), several = Array.isArray(was), kept = several ? was : null;
    input.id = "f-source"; input.maxLength = 500; input.readOnly = !data.can; input.value = several ? (typed.source.length > kept.length ? typed.source.at(-1).where : "") : typed.source;
    input.oninput = () => { const x = input.value.trim(); typed.source = several ? x ? [...kept, { where: x }] : kept : x; allow(); };
    return make("div", "stack tight", ...(several ? [make("h3", "", "Where it comes from"), origin(was)] : []), ...(data.can || !several ? [make("label", "field", several ? "Another source" : make("h3", "", "Where it comes from"), input, make("small", "", "An address, or the name of a document. Whoever signs has to say what proves a new figure."))] : []));
  }
  function level() {
    const was = data.levels.find(x => x.id === data.fields.level.before);
    return make("fieldset", "", make("legend", "", make("h3", "", NAMES.level)), ...data.levels.map(x => { const r = make("input"); r.type = "radio"; r.name = "level"; r.checked = typed.level === x.id; r.disabled = !data.can; r.onchange = () => { typed.level = x.id; allow(); }; return make("label", "check", r, make("span", "", make("b", "", x.name), ` ${x.says}`)); }),
      ...(was && was.id !== now("level") ? [make("p", "note", `Before: ${was.name}`)] : []));
  }
  function policies() {
    const order = data.policies.filter(x => data.can || now("policies").includes(x.id) || (data.fields.policies.before ?? []).includes(x.id)).sort((a, b) => now("policies").includes(b.id) - now("policies").includes(a.id)), was = data.fields.policies.before ?? [];
    const open = x => { const a = link("Open it", address(at("policy", x.id), { market: piece.market }), "go"); a.setAttribute("aria-label", `Open: ${x.rule}`); return a; };
    const line = x => { const t = make("input"); t.type = "checkbox"; t.checked = typed.policies.includes(x.id); t.disabled = !data.can; t.onchange = () => { typed.policies = t.checked ? [...typed.policies, x.id] : typed.policies.filter(y => y !== x.id); allow(); };
      return make("div", "row", make("label", "check", t, x.rule), open(x), ...(was.includes(x.id) !== now("policies").includes(x.id) ? [make("span", "tag", was.includes(x.id) ? "Removed" : "New")] : [])); };
    return make("fieldset", "", make("legend", "", make("h3", "", NAMES.policies)), ...(order.length ? order.map(line) : [make("p", "", data.policies.length ? "None." : "This company has no policies.")]));
  }
  function sounds() {
    const wrong = make("p", "wrong"), inside = []; wrong.setAttribute("role", "alert");
    if (!now(hears) || !data.spoken.length) return [];
    for (const s of data.sounds) {
      const right = button("It sounds right", async () => { right.disabled = true; try { came(await call("policy_sounds_right", { ...piece, sound: s.id })); say("Noted."); } catch (e) { right.disabled = false; failing(wrong, e); } });
      inside.push(make("li", "stack tight", make("div", "row", make("b", "", s.language), make("span", s.by ? "tag good" : "tag", s.by ? `Reviewed by ${s.by}` : "Nobody has reviewed it")), make("p", "said-text", s.text), ...(s.lost.length ? [make("p", "wrong", `It does not say ${and(s.lost)}.`)] : []), ...(s.reviews ? [make("div", "row", right)] : [])));
    }
    const go = button(data.sounds.length ? "Hear it again" : `Hear it in ${and(data.spoken)}`, async () => {
      go.disabled = true; wrong.textContent = ""; go.textContent = "Asking the model…";
      try { came(await call("policy_sound", piece)); say("Here is how it sounds."); } catch (e) { if (alive()) { go.disabled = false; go.textContent = "Hear it again"; failing(wrong, e); } }
    });
    const list_ = data.sounds.length ? [make("ul", "rows", ...inside)] : [];
    return [fold(`How it sounds to customers${data.sounds.length ? ` (${data.sounds.length})` : ""}`, make("p", "note", "The assistant words it again in each conversation, so this is a sample."), ...list_, ...(data.can ? data.engine.ready ? [make("div", "row", go, make("span", "note", `One call to ${data.engine.model}, ${price(data.cost)}. It reads what is saved.`))] : [noModel(data.engine)] : []), wrong)];
  }
  const wrong = make("p", "wrong"), save = make("button", "main", "Save in the draft"), back = button("Undo what is not saved", () => { fresh(); painted(); }, "plain"); wrong.setAttribute("role", "alert");
  function allow() { save.disabled = back.disabled = !dirty(); }
  function painted(focus) { paintForm(); if (focus) document.getElementById(focus)?.focus(); }
  function paintForm() {
    const open = form.querySelector("details")?.open;
    form.replaceChildren(make("h2", "", kind === "policy" ? "The rule, in its three forms" : "What it asks for"), ...(kind === "policy" ? [text("rule"), conditions(), text(hears), ...sounds(), source()] : [conditions(), text(hears), ...sounds(), level(), policies(), source()]), wrong, ...(data.can ? [make("div", "row", save, back)] : []));
    if (open) form.querySelector("details").open = true;
    allow();
  }
  form.onsubmit = async e => {
    e.preventDefault(); wrong.textContent = ""; save.disabled = true; save.textContent = "Saving…";
    try { const got = await call("policy_save", { ...piece, version: data.version, revision: data.draft?.revision ?? 0, fields: sending() }); if (!alive()) return; panel = null; came(got); say("Saved in the draft. Customers do not get it until somebody signs."); attempt(); }
    catch (x) { if (!alive()) return; failing(wrong, x); if (x.field) (document.getElementById(`f-${x.field}`) ?? form.querySelector(".condition select"))?.focus(); } finally { save.textContent = "Save in the draft"; allow(); }
  };

  // ---- Whether they say the same
  function paintNotes() {
    const all = [...data.undefined.map(x => make("li", "", make("span", "tag wait", "Define it"), " ", x.text)), ...data.notes.map(x => make("li", "", make("span", x.ok ? "tag good" : "tag bad", x.ok ? "The same" : "Look at it"), " ", x.text))];
    notes.replaceChildren(make("h2", "", "Do they match?"), all.length ? make("ul", "rows", ...all) : make("p", "", "Code finds no figure in one form that is missing from the others."), make("p", "note", `Code only compares figures and terms, of what is saved. ${data.undefined.length ? "It cannot be sent until its terms are defined." : "A person reads the rest."}`),
      ...(data.reports ? [make("p", "", `The staff has reported it ${data.reports === 1 ? "once" : `${data.reports} times`}. `, link("See the inbox", address("/inbox")))] : []));
  }

  // ---- What would have happened
  async function attempt() {
    if (trying || !data.draft?.changed || !data.author || !["open", "returned"].includes(data.draft.state) || data.replay && !data.replay.old) return;
    trying = true; tryingFailed = ""; paintPast();
    try { const got = await call("policy_replay", { ...piece, draft: data.draft.id }); if (!alive()) return; data = got; trying = false; paint(true); say(figures(data.replay)); }
    catch (e) { trying = false; tryingFailed = e.message; if (alive()) paintPast(); }
  }
  const figures = r => `${r.same.toLocaleString("en-GB")} the same, ${r.allowed} become allowed, ${r.refused} become refused${r.other ? `, ${r.other} are asked for something else first` : ""}, ${r.unknown} cannot be checked.`;
  function one_case(c) {
    const answer = (value, name) => { const b = button(name, async () => {
      b.disabled = true;
      try { const got = await call("policy_wanted", { ...piece, draft: data.draft.id, answers: { [c.n]: value } }); if (!alive()) return; data = got; paint(true); document.getElementById(`k-${c.n}-${value}`)?.focus(); panel?.changed(); } catch (e) { b.disabled = false; say(e.message); tryingFailed = e.message; paintPast(); }
    }); b.id = `k-${c.n}-${value}`; b.setAttribute("aria-pressed", c.wanted === value); b.disabled = !classifies(); return b; };
    return make("li", "stack tight", ...told(make, address, c), ...("wanted" in c ? [make("div", "row tabs", make("span", "", "Is it what you wanted?"), answer(true, "It is what I wanted"), answer(false, "It should not change"), ...(c.by ? [make("span", "note", c.by)] : []))] : []));
  }
  const classifies = () => data.author && ["open", "returned"].includes(data.draft.state) && !data.replay.old;
  function paintPast() {
    const r = data.replay, title = make("h2", "", "What would have happened in the last 90 days"), inside = [];
    if (tryingFailed) inside.push(make("div", "notice bad", make("p", "", tryingFailed), button("Try it again", attempt)));
    if (trying) inside.push(make("p", "", "Asking the gate again…"));
    else if (!data.draft?.changed && !data.can) inside.push(make("p", "", "When somebody changes the rule, it says here which real decisions would change."));
    else if (!data.draft?.changed) inside.push(make("p", "", "Change something and save it. Then the gate is asked again with the real decisions of the last days, and you see here which ones would change."));
    else if (!r) inside.push(...(tryingFailed ? [] : [make("p", "", data.author ? "It has not been tried yet." : "Whoever writes it has not tried it yet.")]));
    if (r && !trying) {
      if (r.old) inside.push(make("p", "notice", "The rule has changed since this was tried."));
      const left = r.cases.filter(c => c.wanted == null).length;
      inside.push(make("p", "", make("b", "", figures(r)), ` ${many(r.total, "real decision")}, without the customer's identity.${r.more ? " There were more: these are the last ones." : ""}`), ...(r.unknown ? [make("p", "note", "A decision cannot be checked when its values have expired, or when the new rule needs a datum that nobody looked at then. Nothing is supposed.")] : []),
        ...(r.few ? [make("p", "notice", `There are few decisions: this proves little.${r.cases.some(c => !c.real) ? " So there are also invented cases, on the limit of what changes." : ""}`)] : []));
      if (r.cases.length) inside.push(make("h3", "", r.changes > r.cases.filter(c => c.real).length ? `A sample of ${r.cases.filter(c => c.real).length} of the ${r.changes} that change` : "The ones that change, one by one"), ...("wanted" in r.cases[0] ? [make("p", "note", left ? `${left} of ${r.cases.length} still to be classified.` : "All of them are classified.")] : [make("p", "note", "Whoever signs sees what the author said of them after saying it too.")]), make("ul", "rows", ...r.cases.map(one_case)));
      else if (!r.old) inside.push(make("p", "", "None of them changes."));
    }
    past.setAttribute("aria-busy", trying); past.replaceChildren(title, ...inside);
  }

  function paintTop() {
    const d = data.draft, pick = make("select"), said = [];
    options(pick, [["", "All countries"], ...data.markets.map(m => [m.id, m.own ? `${m.name}, its own` : m.name])], data.market ?? "");
    pick.onchange = () => { if (dirty() && !confirmed(pick)) return; visit(where, { market: pick.value }); };
    head.replaceChildren(make("div", "", make("h1", "", data.changed ? data.heading : data.name), make("p", "row", make("span", "tag", data.country ?? "All countries"), make("span", "note", data.department), make("span", "note", d?.changed ? `Draft on version ${data.version}` : `Version ${data.version}`), ...(data.says ? [make("span", WAY[data.way] ?? "tag", data.says)] : []))), make("label", "field narrow", "Country", pick));
    if (data.used.length) said.push(make("p", "note", "Checked before: ", ...data.used.flatMap((a, n) => [...(n ? [", "] : []), link(a.name, address(at("action", a.id)))])));
    if (data.where.length) said.push(fold("By country", make("ul", "", ...data.where.map(w => make("li", "", `${w.name}: ${w.says}`)))));
    for (const x of data.others) said.push(make("div", "notice", make("p", "", `${x.by ? `${x.by} has` : "There is"} another draft with this rule, ${STATE[x.state]}.`), link("See it", address(where, { market: piece.market, draft: x.id }), "button")));
    for (const x of data.not_touched) said.push(make("div", "notice", make("p", "", `${and(x.markets.map(m => m.name))} ${x.markets.length === 1 ? "has a text of its own and does" : "have texts of their own and do"} not change. Whoever reviews ${x.markets.length === 1 ? "it" : "them"} is told when this is published.`)));
    if (data.phases && d?.changed) said.push(make("p", "notice", data.phases));
    if (d && ["in_review", "scheduled"].includes(d.state)) said.push(make("div", "notice", make("p", "", `This draft is ${STATE[d.state]}. Withdraw the request to change it.`), link("See it as whoever signs", address(`/reviews/${d.id}`), "button")));
    else if (d && !["open", "returned"].includes(d.state)) said.push(make("div", "notice", make("p", "", `This draft is ${d.state} and does not change any more.`), link("See the rule as it is now", address(where, { market: piece.market }), "button")));
    else if (!data.can) said.push(make("p", "notice", "You can read it, and not change it: that needs another permission."));
    if (d && d.pieces > 1) said.push(make("p", "note", "This draft changes other pieces too. ", link("Open the draft", address(`/drafts/${d.id}`))));
    top.replaceChildren(...said);
  }
  let sure = "";      // a country picked with something typed: the second time it goes
  function confirmed(pick) {
    if (sure === pick.value) return true;
    sure = pick.value; pick.value = data.market ?? ""; wrong.textContent = "What you have written is not saved. Save it, or pick the country again to lose it."; wrong.scrollIntoView({ block: "center" }); return false;
  }
  function paintAfter() {
    const d = data.draft;
    if (!d?.changed || !data.author && !["open", "returned"].includes(d.state)) return void after.replaceChildren();
    if (!panel) { panel = signature(desk, d.id, { ready: async () => !dirty(), revision: () => data.draft.revision, sends: "Send to review", here: again }); after.replaceChildren(panel.node, make("p", "note", `Whoever signs classifies ${data.replay?.cases.length ? `a sample of ${Math.min(data.sample, data.replay.cases.length)} cases` : "a sample of the cases that change"} without seeing your answers.`)); }
    panel.changed();
  }
  /** `keep`: nothing of the rule has changed, so what is being typed stays */
  function paint(keep) { paintTop(); if (keep !== true) paintForm(); paintNotes(); paintPast(); paintAfter(); }
  fresh(); paint();
  box.append(make("div", "", trail, head), top, make("div", "stack wide", form, notes, due, past, after));
  const next = await dates(desk, kind, id); if (next.hidden) due.remove(); else due.append(make("h2", "", "Next review"), next);
  attempt();
}

/** A decision that changes, in words: which one, what happened and what would */
export function told(make, address, c) {
  return [make("div", "row", make("span", RESULT[c.way][1], RESULT[c.way][0]), c.real ? c.reference ? link(`Conversation ${c.reference}`, address(`/conversations/${c.reference}`)) : make("span", "note", "A real decision") : make("span", "tag other", "Invented")),
    make("p", "", c.situation), make("p", "note", `Until now: ${c.before.says}. With the change: ${c.after.says}.`), ...(c.after.text ? [make("p", "note", `The customer would hear: “${c.after.text}”`)] : [])];
}

/** The rules of a draft for whoever signs it: what they check, which way they go, and the cases. `classify`: sends the answers of the sample, all at once */
export function forSigner({ make, address, say }, x, draft, classify) {
  if (!x) return [];
  const r = x.replay, given = {}, wrong = make("p", "wrong"), go = button("Send my answers", async () => {
    go.disabled = true; wrong.textContent = "";
    try { await classify(given); say("Saved. Now you see what the author said."); } catch (e) { go.disabled = false; wrong.textContent = e.message; }
  }, "main");
  wrong.setAttribute("role", "alert"); go.disabled = true;
  const pick = c => { const set = make("fieldset", "", make("legend", "", "Should it change?"), make("div", "row", ...[[true, "Yes, it is right"], [false, "It should not change"]].map(([v, name]) => { const i = make("input"); i.type = "radio"; i.name = `case-${c.n}`; i.onchange = () => { given[c.n] = v; go.disabled = Object.keys(given).length < x.sample.length; }; return make("label", "check", i, name); }))); return set; };
  const word = v => v ? "It is what was wanted" : "It should not change";
  const line = c => make("li", "stack tight", ...told(make, address, c), ...(x.waits ? [pick(c)] : "wanted" in c ? [make("div", "row", ...("mine" in c && c.mine !== c.wanted ? [make("span", "tag bad", "You do not agree")] : []), make("span", "", `${c.by ?? "The author"}: ${c.wanted == null ? "not classified" : word(c.wanted)}.${"mine" in c ? ` You: ${word(c.mine)}.` : ""}`))] : []));
  const cases = r?.cases ?? [], first = cases.filter(c => "mine" in c), rest = cases.filter(c => !("mine" in c)), apart = first.length && rest.length;
  return [make("section", "panel", make("h2", "", "What the rule allows"), make("div", "row", make("span", WAY[x.way] ?? "tag", x.says)), ...(x.phases ? [make("p", "notice", x.phases)] : []),
    ...x.rules.map(p => make("div", "stack tight", make("h3", "", link(p.heading || p.name, address(at(p.kind, p.id), { draft }))), ...(p.before && p.after && p.before !== p.after ? [make("div", "versus", make("div", "", make("h4", "", "It checked"), make("p", "", p.before)), make("div", "", make("h4", "", "It would check"), make("p", "", p.after)))] : []),
      ...(p.countries.length ? [fold(`By country (${p.countries.length})`, make("ul", "", ...p.countries.map(c => make("li", "", `${c.name}: ${c.says}.${c.after ? ` ${c.after}` : ""}`))))] : []))),
    ...(r ? [make("h3", "", `What would have happened in the last ${r.days} days`), make("p", "", `${r.same.toLocaleString("en-GB")} the same, ${r.allowed} become allowed, ${r.refused} become refused${r.other ? `, ${r.other} are asked for something else first` : ""}, ${r.unknown} cannot be checked. ${many(r.total, "real decision")}, tried ${when(r.at)}.`), ...(r.few ? [make("p", "notice", "There are few decisions: this proves little.")] : []),
      ...(cases.length ? [...(x.waits ? [make("p", "", `Classify these ${x.sample.length === 1 ? "case" : `${x.sample.length} cases`} before you decide. You see what the author said when you have sent yours.`)] : []), make("ul", "rows", ...(apart ? first : cases).map(line)), ...(apart ? [fold(`The other ${rest.length}`, make("ul", "rows", ...rest.map(line)))] : []), ...(x.waits ? [make("div", "row", go), wrong] : [])] : [make("p", "", "None of them changes.")])]
      : [make("p", "note", "It was not tried with past decisions.")]))];
}
