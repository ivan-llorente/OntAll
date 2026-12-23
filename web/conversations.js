// The conversations with customers: /conversations finds one and /conversations/<number> rebuilds it, with what was said and what happened inside.
// What is personal has already been hidden by the server: what this page does not show, it does not have.
import { and, button, capital, fold, link, many, sort, when } from "./parts.js";

const TAG = { done: "good", refused: "bad", failed: "bad", unknown: "wait", halfway: "wait", app: "wait", person: "other", answered: "", nothing: "" };
const FROM = { model: "Written by the model", approved_text: "Approved text, put there by code", interface: "Text of the page", person: "Written by a person of the team", button: "With a button" };
const BY = { read: "model", noted: "model", proposed: "model", gate: "code", result: "code", handover: "code", note: "code" };
const WHO = { visitor: "Somebody who had not signed in", representative: "Somebody who wrote for another person", agent: "A human agent, with their assistant" };
const result = (make, r) => make("span", `tag ${TAG[r.result]}`, r.says);
const day = at => new Date(at).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
const alarm = make => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };

export const save = (name, text) => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], { type: "application/json" })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); };

export async function show(box, desk, n) {
  return n ? trace(box, desk, n) : list(box, desk);
}

// ---- Finding one
const FILTERS = [["number", "Number of the case"], ["piece", "Piece used"], ["action", "Action"], ["rule", "Rule that decided"], ["result", "Result"], ["person", "Passed to a person"], ["market", "Country"], ["language", "Language"], ["from", "From"], ["to", "Until"]];

async function list(box, desk) {
  const { call, make, address, move, options, say, alive } = desk, asked = Object.fromEntries(new URLSearchParams(location.search));
  const filters = Object.fromEntries(FILTERS.map(([k]) => [k, asked[k] || ""])), wrong = alarm(make), rows = make("div", "stack"), bar = make("form", "row filters finder");
  let page = Math.max(0, Number(asked.page) || 0), tests = asked.tests === "1", turn = 0;
  const given = () => ({ ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v)), ...(tests ? { tests: true } : {}) });
  const inputs = Object.fromEntries(FILTERS.map(([k]) => [k, make(["number", "piece", "from", "to"].includes(k) ? "input" : "select")]));

  const row = r => {
    const title = r.cases.length ? `Case ${r.cases.join(", ")}` : `Conversation ${r.number}`, what = [r.action, r.country, r.language].filter(Boolean).join(". ");
    return make("li", "row found", link(title, address(`/conversations/${r.number}`)), result(make, r), ...(r.lost ? [make("span", "tag bad", "Promised, and nobody has it")] : []), ...(r.test ? [make("span", "tag", "Test")] : []), ...(r.agent ? [make("span", "tag", "Human agent")] : []),
      make("span", "note", what), make("span", "note push", when(r.at)));
  };
  function clear() { for (const k in filters) inputs[k].value = filters[k] = ""; page = 0; return again(); }
  async function load() {
    const now = ++turn, got = await call("trace_list", { ...given(), page }); if (now !== turn) return null;
    const pages = Math.ceil(got.total / got.size), to = n => button(n < page ? "Later ones" : "Earlier ones", () => { page = n; again(); }), some = Object.values(filters).some(Boolean);
    const turns = make("div", "row", ...(page ? [to(page - 1)] : []), ...(pages > 1 ? [make("span", "note", `Page ${page + 1} of ${pages}`)] : []), ...(page + 1 < pages ? [to(page + 1)] : []));
    rows.replaceChildren(...(got.conversations.length ? [make("ul", "rows", ...got.conversations.map(row)), turns]
      : [make("div", "empty", make("p", "", some ? "No conversation with these filters." : page ? "There is nothing on this page." : got.masked ? (got.any && !tests ? "Nobody has talked to the chat yet, apart from tests." : "Nobody has talked to the chat yet.") : "None of your cases has a conversation yet."), ...(some || page ? [button(some ? "Remove the filters" : "See the last ones", clear)] : []))]));
    return got;
  }
  async function again() {
    wrong.textContent = "";
    try { const got = await load(); if (!got || !alive()) return; move("/conversations", { ...filters, page: page || "", tests: tests ? "1" : "" }); say(many(got.total, "conversation")); } catch (e) { wrong.textContent = e.message; }
  }

  let first;
  try { first = await load(); } catch (e) {     // the address may bring a filter that makes no sense
    if (e.status !== 400) throw e;
    for (const k in filters) filters[k] = ""; page = 0; first = await load(); wrong.textContent = `${e.message} The filters of the address were removed.`;
  }
  const all = { action: first.actions.map(x => [x.id, x.name]), rule: first.rules.map(x => [x.id, x.name]), result: Object.entries(first.results), person: [["yes", "Yes"], ["no", "No"], ["lost", "Promised, and nobody has it"]], market: Object.entries(first.markets), language: Object.entries(first.languages) };
  for (const [k, input] of Object.entries(inputs)) {
    if (all[k]) options(input, [["", "All"], ...all[k]], filters[k]); else { input.type = k === "from" || k === "to" ? "date" : "search"; input.value = filters[k]; input.maxLength = 100; }
    input.onchange = () => { filters[k] = input.value.trim(); page = 0; again(); };
  }
  bar.onsubmit = e => { e.preventDefault(); document.activeElement?.blur(); };
  const check = make("input"); check.type = "checkbox"; check.checked = tests; check.onchange = () => { tests = check.checked; page = 0; again(); };
  bar.append(...FILTERS.map(([k, name]) => make("label", "field", name, inputs[k])), make("label", "check", check, "Show tests"));
  box.append(make("div", "head", make("div", "", make("h1", "", "Conversations"), make("p", "note", first.masked ? "What was said and what happened inside, with personal data hidden. A conversation is found by the number of its case, never by the customer's name." : "The conversations of the cases that you handle."))),
    bar, wrong, rows, ...(first.accesses ? [await control(desk)] : []));
}

/** For independent control: who has seen what, and the permissions of a person in a file */
async function control(desk) {
  const { call, make, options, address, say } = desk, rows = make("div", "stack"), said = alarm(make), select = make("select"); let shown = 0;
  async function more() {
    const got = await call("trace_accesses", { page: Math.floor(shown / 30) }); rows.querySelector(".more")?.remove();
    rows.append(...(got.total ? [make("ul", "rows", ...got.accesses.map(a => make("li", "stack tight", make("div", "row found", make("b", "", a.by), a.what, link(`Conversation ${a.number}`, address(`/conversations/${a.number}`)), make("span", "note push", when(a.at))), make("p", "note", `Case ${a.case}. “${a.reason}”`))))] : [make("p", "note", "Nobody has seen a hidden datum.")]));
    shown += got.accesses.length;
    if (shown < got.total) rows.append(button(`Show more, ${shown} of ${got.total}`, () => more().catch(e => { said.textContent = e.message; }), "more"));
    return got;
  }
  const first = await more(); options(select, first.people.map(p => [p.id, p.name]), first.people[0]?.id);
  const file = exporter(desk, said, () => ({ what: "person", person: select.value }), "Export their permissions");
  return make("section", "panel", make("h2", "", "Who has seen a hidden datum"), rows, make("h2", "", "The permissions of a person"), make("div", "row filters", make("label", "field", "Person", select), file), said);
}

/** A button that saves a file and says its fingerprint */
export function exporter({ call, make, say }, said, given, name) {
  const mark = make("p", "note small"), b = button(name, async () => {
    b.disabled = true; said.textContent = "";
    try { const f = await call("trace_export", given()); save(f.name, f.text); mark.textContent = `Saved as ${f.name}. Fingerprint: ${f.fingerprint}`; say("The file is saved, and it is noted that you exported it."); } catch (e) { said.textContent = e.message; }
    b.disabled = false;
  });
  mark.className += " print"; return make("div", "stack tight", b, mark);
}

// ---- One conversation
async function trace(box, desk, n) {
  const { call, make, address, visit, options, say, alive } = desk, number = Number(n);
  let data = await call("trace_get", { number: Number.isInteger(number) && number > 0 ? number : 0 }), clock = null;
  const top = make("div", "stack"), body = make("div", "stack wide"), beside = make("div", "stack wide"), wrong = alarm(make), forms = make("div");

  // ---- What was said, and what happened inside
  const message = m => {
    const small = [m.who === "chat" ? m.origin ? FROM[m.origin] : "Who wrote it: not recorded" : m.origin ? FROM[m.origin] : null].filter(Boolean).join("");
    return make("div", `msg${m.who === "customer" ? " me" : m.origin === "model" ? "" : " fixed"}`, make("span", "only-read", m.who === "customer" ? "The customer: " : "The chat: "), m.text, ...(small ? [make("small", "", small)] : []));
  };
  const version = p => p.version ? `«${p.name}», version ${p.version}` : `«${p.name}»`;
  const answer = c => c.excepted ? ["No, but it was authorised", "wait"] : c.waits ? ["Waiting for a datum", ""] : c.unknown ? ["Could not be checked", "bad"] : c.holds === null ? ["Not reached", ""] : c.holds ? ["Yes", "good"] : ["No", "bad"];
  function inside(s) {
    if (s.kind === "read") {
      const list = all => make("ul", "", ...all.map(p => make("li", "", version(p), ...(p.version || !s.recorded ? [] : [make("span", "note", ", never published")]), ...(p.kind ? [make("span", "note", `, ${sort(p.kind).toLowerCase()}`)] : []))));
      return [...(s.main.length ? [list(s.main)] : []), ...(s.recorded ? [] : [make("p", "note", "Version: Not recorded")]), ...(s.rest.length ? [fold(`${many(s.rest.length, "more piece")} that came with the topic`, list(s.rest))] : [])];
    }
    if (s.kind === "gate") {
      if (!s.checks) return [make("p", "note", "Not recorded: this conversation is from before each check was kept. Below is the rule that decided.")];
      return [make("ol", "checks", ...s.checks.map(c => { const [text, tag] = answer(c); return make("li", c.holds === null ? "later" : "", make("div", "", make("span", "", c.text), ...c.values.map(v => make("span", "note", v))), make("span", `tag ${tag}`, text)); })),
        ...({ off: [make("p", "note", "The values were not kept: the settings said so.")], deleted: [make("p", "note", "The values were deleted, because the time that they are kept has passed.")] }[s.values] || [])];
    }
    if (s.kind === "result") return [make("p", "", s.text), ...(s.rule ? [make("p", "note", `Rule: ${s.rule}`)] : [])];
    if (s.kind === "handover") return [make("p", s.arrived === false ? "wrong" : "", s.text)];
    return [make("p", "", s.text), ...(s.values || []).map(v => make("p", "", v)), ...(s.kind === "proposed" && !s.values.length ? [make("p", "note", "No values are kept.")] : [])];
  }
  const step = (s, n) => make("li", "", make("span", `by by-${s.title.startsWith("Read the") ? "data" : BY[s.kind]}`, capital(s.title.startsWith("Read the") ? "data" : BY[s.kind])), make("div", "", make("b", "", `${n + 1}. ${s.title}`), ...inside(s)));
  const turn = t => make("section", "exchange", make("div", "stack spoken", make("h3", "", `${data.turns.length > 1 ? `Turn ${t.n}. ` : ""}What was said`), make("p", "note small", when(t.at)), ...(t.said.length ? t.said.map(message) : [make("p", "note", "Not recorded")])),
    make("div", "stack", make("h3", "", "What happened inside"), t.steps.length ? make("ul", "trace", ...t.steps.map(step)) : make("p", "note", data.turns.length ? "Nothing apart from what was said." : "Not recorded")));

  // ---- What can be done from here. One form at a time
  let open = null;
  const field = (label, input) => { input.maxLength = 2000; return make("label", "field", label, input); };
  function form(name, says, inputs, go, work) {
    const said = alarm(make), send = button(go, async () => {
      send.disabled = true; said.textContent = "";
      try { await work(); } catch (e) { send.disabled = false; said.textContent = e.message; inputs.find(([k]) => k === e.field)?.[2].focus(); }
    }, "main"), node = make("div", "stack boxed", make("h2", "", name), ...(says ? [make("p", "note", says)] : []), ...inputs.map(([, label, input]) => field(label, input)), make("div", "row", send, button("Cancel", () => { forms.replaceChildren(); open?.focus(); open = null; }, "plain")), said);
    return () => { forms.replaceChildren(node); (inputs[0]?.[2] || send).focus(); };
  }
  const opener = (text, start) => { const b = button(text, () => { open = b; start(); }); return b; };
  async function after(got, words) { if (!alive()) return; data = got; forms.replaceChildren(); paint(); say(words); top.querySelector("h1").focus?.(); }

  function actions() {
    const all = [], can = data.can;
    if (data.pieces.length) {
      const piece = make("select"); options(piece, data.pieces.map((p, i) => [i, `${p.name}, ${sort(p.kind).toLowerCase()}`]), 0);
      all.push(opener("Create a proposal from here", form("Create a proposal from here", "It opens a draft with the piece, and the draft remembers this conversation. Customers get nothing new until it is signed.", [["card", "Piece to change", piece]], "Open the draft", async () => {
        const p = data.pieces[piece.value], d = await call("trace_draft", { number, kind: p.kind, card: p.id }); await visit(`/drafts/${d.id}`, { kind: d.kind, card: d.card });
      })));
    }
    const closed = data.hidden.filter(h => !h.open);
    if (can.reveal && closed.length) {
      const which = make("select"), reason = make("textarea"), num = make("input"); options(which, closed.map(h => [h.field, `${h.mark}: ${h.kind.toLowerCase()}`]), closed[0].field); reason.rows = 2; num.value = data.cases[0] || "";
      all.push(opener("See a hidden datum", form("See a hidden datum", `You will see this one only, for ${data.minutes} minutes. It stays in your name, and independent control reads it.`, [["field", "Which one", which], ["reason", "Why you need it", reason], ["case", "Number of the case or complaint", num]], `See it for ${data.minutes} minutes`, async () => {
        await after(await call("trace_reveal", { number, field: which.value, reason: reason.value, case: num.value }), "The datum is in view.");
      })));
    }
    if (can.hide) {
      const words = make("input");
      all.push(opener("This should be hidden", form("This should be hidden", "A name or a number that is still in view. It is hidden in this conversation from now on.", [["text", "What it is, as it is written", words]], "Hide it", async () => { await after(await call("trace_hide", { number, text: words.value }), "It is hidden now."); })));
    }
    const note = make("textarea"); note.rows = 3;
    all.push(opener("Write a note", form("Write a note", "It goes beside the conversation, with your name. The conversation does not change.", [["text", "Note", note]], "Save the note", async () => { await after(await call("trace_remark", { number, text: note.value }), "The note is saved."); })));
    if (can.finding) {
      const text = make("textarea"); text.rows = 3;
      all.push(opener("Note a finding", form("Note a finding", "It goes to whoever is in charge of the department, to look at. It changes nothing.", [["text", "What you have found", text]], "Send the finding", async () => { await after(await call("trace_remark", { number, text: text.value, finding: true }), "The finding is sent."); })));
    }
    return all;
  }

  function paint() {
    clearTimeout(clock);
    const open = data.hidden.filter(h => h.open), h1 = make("h1", "", data.title), crumbs = make("nav", "crumbs", link("Conversations", address("/conversations"))); h1.tabIndex = -1; crumbs.setAttribute("aria-label", "Where you are");
    const meta = [data.cases.length ? `Case ${data.cases.join(", ")}` : `Conversation ${data.number}`, data.country, data.language, when(data.started)].join(". ");
    top.replaceChildren(crumbs, make("div", "head", make("div", "", h1, make("p", "note", meta), make("div", "row", result(make, data), ...(data.lost ? [make("span", "tag bad", "Promised, and nobody has it")] : []), ...(data.test ? [make("span", "tag", "Test")] : []), ...(data.invented ? [make("span", "tag other", "Invented")] : []), ...(data.ended ? [] : [make("span", "tag wait", "Still open")])))), make("div", "row", ...actions()), forms, wrong,
      ...(data.clear ? [make("div", "notice", make("p", "", "You have a case of this conversation, so nothing is hidden. Use it only for that case."))] : []),
      ...(open.length ? [make("div", "notice", make("p", "", `You can see ${and(open.map(h => h.kind.toLowerCase()))} until ${new Date(Math.min(...open.map(h => new Date(h.until)))).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZoneName: "short" })}. It stays in your name.`))] : []),
      ...(data.forgotten ? [make("div", "notice", make("p", "", `Its values and figures were deleted on ${day(data.forgotten)}, because the time that they are kept has passed. What was decided stays.`))] : []));
    const who = WHO[data.who] || (data.customer ? `Customer, ${data.customer}` : "Customer");
    body.replaceChildren(make("section", "panel", make("h2", "", who), ...(data.clear ? [] : [make("p", "note", `Personal data are hidden. Seeing one needs a reason and a case, lasts ${data.minutes} minutes and stays in your name.`)]), ...data.turns.map(turn)));
    const said = alarm(make);
    beside.replaceChildren(
      ...(data.similar ? [make("section", "panel", make("h2", "", "Similar cases"), make("p", "note", "The same action in the same country."), data.similar.length ? make("ul", "rows", ...data.similar.map(r => make("li", "row found", link(r.cases.length ? `Case ${r.cases[0]}` : `Conversation ${r.number}`, address(`/conversations/${r.number}`)), result(make, r), make("span", "note", when(r.at))))) : make("p", "", "There are none."))] : []),
      make("section", "panel", make("h2", "", "Notes"), data.remarks.length ? make("ul", "rows", ...data.remarks.map(r => make("li", "stack tight", make("p", "", r.text), make("p", "note", `${r.finding ? `Finding for ${r.department}, by` : "By"} ${r.by}, ${when(r.at)}`), ...(r.answer ? [make("p", "quote", r.answer), make("p", "note", `Answered by ${r.answered_by}`)] : r.finding ? [make("p", "note", "Not answered yet")] : [])))) : make("p", "note", "Nobody has written one.")),
      make("section", "panel", make("h2", "", "How long it is kept"), make("p", "note", data.forgotten ? "Only what was said without figures, and what was decided, is left." : `The values and the figures of the messages are deleted ${data.days} days after the last message: on ${day(data.deleted_on)}. The result stays.`), ...(data.can.export ? [exporter(desk, said, () => ({ what: "conversation", number }), "Export the conversation"), said] : [])));
    if (open.length) {      // when its time ends, the page asks again, and the server does not send it
      const wait = Math.min(...open.map(h => new Date(h.until))) - Date.now();
      clock = setTimeout(async () => { if (!alive()) return; try { data = await call("trace_get", { number }); if (alive()) { paint(); say("The datum is hidden again."); } } catch { location.reload(); } }, Math.max(1000, Math.min(wait + 500, 2 ** 31 - 1)));
    }
  }
  paint(); box.append(top, make("div", "columns trace-page", body, beside));
}
