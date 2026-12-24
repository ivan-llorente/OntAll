// What to fix today: /quality has what is seen in the conversations of the last days, and /quality/<id> one of those things, with its conversations and what can be decided.
// The server has already hidden the customers' data. No row says why something happens: it says what is seen.
import { button, fold, link, many, table, when } from "./parts.js";

const WAIT = 1500;
const VERDICTS = { solved: [["yes", "Yes"], ["no", "No"], ["unknown", "I do not know"]], said: [["well", "Well said"], ["understood", "It is understood, but nobody would say it"], ["wrong", "Wrong"]], signature: [["well", "Well decided"], ["should_not", "It should not have been signed"], ["unknown", "I do not know"]] };
const NONE = { open: "Nothing to fix has been seen in the last 7 days.", fixing: "Nothing is being fixed now.", not_problem: "Nobody has set anything aside." };
const day = at => new Date(at).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
const alarm = make => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };
const quote = (make, text) => make("p", "quote small", text ? `“${text}”` : "What the customer wrote is not kept any more.");
const took = s => s < 90 ? many(s, "second") : s < 5400 ? many(Math.round(s / 60), "minute") : s < 172800 ? many(Math.round(s / 3600), "hour") : many(Math.round(s / 86400), "day");

export async function show(box, desk, id) {
  return id ? one(box, desk, id) : list(box, desk);
}

/** A verdict for something of a sample, with a note if they want */
function verdict({ call, make, say }, what, of, done) {
  const wrong = alarm(make), note = make("input"), all = VERDICTS[what].map(([v, name]) => button(name, async () => {
    for (const b of all) b.disabled = true; wrong.textContent = "";
    try { await call("quality_read", { what, of, verdict: v, note: note.value }); say(`Noted: ${name}.`); done(name); } catch (e) { for (const b of all) b.disabled = false; wrong.textContent = e.message; }
  }));
  note.maxLength = 500;
  return make("div", "stack tight", make("div", "row", ...all), make("label", "field note-of", "Note, if you want", note), wrong);
}
/** One of the sample, that says what was answered once it is read */
function sampled(desk, what, of, ...inside) {
  const { make } = desk, li = make("li", "stack tight", ...inside);
  li.append(verdict(desk, what, of, name => { li.replaceChildren(...inside, make("p", "note", `Read: ${name}.`)); li.tabIndex = -1; li.focus(); }));
  return li;
}

// ---- The page
async function list(box, desk) {
  const { call, make, address, move, visit, say, alive } = desk, asked = new URLSearchParams(location.search);
  let state = ["open", "fixing", "not_problem"].includes(asked.get("state")) ? asked.get("state") : "open", invented = asked.get("invented") === "1", page = 0, data, turn = 0;
  const wrong = alarm(make), top = make("div", "row"), tabs = make("div", "tabs"), rows = make("div", "stack"), warn = make("div"), rest = make("div", "stack wide");

  function next(r) {
    const go = (text, path, more) => link(text, address(path, more), "button"), here = text => go(text, `/quality/${r.id}`);
    if (r.draft) return [link("See the draft", address(`/drafts/${r.draft}`), "button")];
    const draft = r.piece ? [drafting(desk, r, wrong)] : [];
    return { unused: () => [go("See the topic", `/content/topic/${encodeURIComponent(r.about.id)}`), ...draft], no_answer: () => [r.proposes ? go("Propose an article", `/quality/${r.id}`, { do: "propose" }) : here("See examples")], unfair: () => [here(r.conversations === 1 ? "Read the case" : `Read the ${r.conversations} cases`)],
      promise: () => [here("See the trace")], again: () => [here("See examples")], fault: () => draft.length ? draft : [here("See examples")], confused: () => [go("See how it is found", `/finding/${encodeURIComponent(r.about.id)}`)] }[r.kind]();
  }
  const row = r => [
    [link(name(r), address(`/quality/${r.id}`), "open"), make("span", "note", r.kind === "no_answer" ? r.says : `${r.says}${r.phrase ? `. A customer: “${r.phrase}”` : ""}`), ...marks(make, { ...r, invented: false })],
    [make("span", "", r.country), make("span", "note", r.languages.join(", "))],
    [make("span", "", r.known), ...(r.assigned ? [make("span", "note", `${r.mine ? "You have" : `${r.assigned} has`} it`)] : []), ...(r.reason ? [make("span", "note", `${r.by}: “${r.reason}”`)] : [])],
    make("div", "row", ...next(r))];

  async function load(first) {
    const now = ++turn, got = await call("quality_list", { state, invented, page }); if (now !== turn || !first && !alive()) return;
    data = got; if (!first) move("/quality", { state: state === "open" ? "" : state, invented: invented ? "1" : "" });
    paint();
    if (data.working === "working") setTimeout(() => now === turn && alive() && load().then(() => data.working !== "working" && below()).catch(e => { wrong.textContent = e.message; }), WAIT);
  }
  const again = async work => { wrong.textContent = ""; try { await work?.(); await load(); say(many(data.total, "row")); } catch (e) { wrong.textContent = e.message; } };
  function paint() {
    const pages = Math.ceil(data.total / data.size), turnTo = (text, n) => button(text, () => { page = n; again().then(() => rows.querySelector("a")?.focus()); });
    const count = button("Look again now", () => again(() => call("quality_again", { invented }))); count.disabled = data.working === "working";
    const check = make("input"); check.type = "checkbox"; check.checked = invented; check.onchange = () => { invented = check.checked; page = 0; again().then(below); };
    const held = top.contains(document.activeElement) && document.activeElement.type;
    top.replaceChildren(make("span", "note", data.working === "working" ? "Being counted…" : data.working === "failed" ? "It could not be counted. The details are in the window where the server runs." : data.at ? `Counted ${when(data.at)}. Every hour, if something has happened.` : ""),
      ...(data.owner || data.quality ? [count] : []), ...(data.invented || invented ? [make("label", "check", check, "Show the invented ones")] : []));
    if (held) top.querySelector(`[type=${held}]`)?.focus();
    warn.replaceChildren(...(invented ? [make("p", "notice", "These conversations are invented, by measure.py. None of these figures has a real customer in it.")] : []));
    const focused = tabs.contains(document.activeElement) && document.activeElement.dataset.tab;
    tabs.replaceChildren(...Object.entries(data.states).map(([k, text]) => { const b = button(`${text} (${data.totals[k]})`, () => { state = k; page = 0; again(); }); b.dataset.tab = k; b.setAttribute("aria-pressed", k === state); return b; }));
    if (focused) tabs.querySelector(`[data-tab=${focused}]`).focus();
    rows.replaceChildren(...(data.groups.length ? [table(["What happens", "Where", "What is known", "Next step"], data.groups.map(row), "signals"), make("div", "row", ...(page ? [turnTo("The ones before", page - 1)] : []), ...(pages > 1 ? [make("span", "note", `Page ${page + 1} of ${pages}`)] : []), ...(page + 1 < pages ? [turnTo("The next ones", page + 1)] : []))]
      : [make("div", "empty", make("p", "", !data.at ? "The conversations are being counted for the first time." : NONE[state]))]));
  }
  async function below() {
    const parts = [];
    try {
      if (data.quality) { const got = await call("quality_solved", { invented }); parts.push(solved(desk, got), ...(got.signatures ? [signatures(desk, got.signatures)] : [])); }
      if (data.quality || data.language) parts.splice(1, 0, languages(desk, await call("quality_said", { invented })));
    } catch (e) { parts.push(make("p", "notice bad", e.message)); }
    rest.replaceChildren(...parts);
  }

  await load(true); await below();
  const groups = data.quality || data.owner;
  box.append(make("div", "head", make("div", "", make("h1", "", "What to fix today"), make("p", "note", groups ? "Last 7 days, ordered by customers affected. Customers are counted, not messages, and tests do not count." : "Replies of the chat, to say whether they are well said in your language.")), top), warn, wrong,
    ...(groups ? [make("section", "stack", tabs, rows)] : []), rest);
}

const name = r => r.kind === "no_answer" ? (r.phrase ? `“${r.phrase}”` : r.says) : r.about ? r.about.name : r.says;
const marks = (make, r) => { const all = [...(r.back ? [make("span", "tag wait", "It is back: it has grown by half")] : []), ...(r.fixed && r.state === "open" ? [make("span", "tag wait", `After the change of ${day(r.fixed)}`)] : []), ...(r.divided ? [make("span", "tag", "Split by hand")] : []), ...(r.invented ? [make("span", "tag other", "Invented")] : [])]; return all.length ? [make("div", "row", ...all)] : []; };

function drafting({ call, visit }, r, wrong) {
  const b = button("Create a draft", async () => { b.disabled = true; wrong.textContent = ""; try { const d = await call("quality_draft", { id: r.id, revision: r.revision }); await visit(`/drafts/${d.id}`, { kind: d.kind, card: d.card }); } catch (e) { b.disabled = false; wrong.textContent = e.message; wrong.scrollIntoView({ block: "center" }); } });
  return b;
}

// ---- What went well, by country and language
function solved(desk, data) {
  const { make, address } = desk;
  const last = r => r.last ? new Date(r.last).toDateString() === new Date().toDateString() ? new Date(r.last).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }) : day(r.last) : null;
  const figure = r => r.state === "none" ? [make("b", "", last(r) ? `No data since ${last(r)}.` : "No data yet."), make("span", "note", "It is not a zero.")]
    : [make("b", "", `${r.text}.`), ...(r.read ? [make("span", "note", `Of ${r.read} read, ${r.yes} ${r.yes === 1 ? "was" : "were"}${r.unknown ? `, and ${r.unknown} ${r.unknown === 1 ? "is" : "are"} not known` : ""}.`)] : r.state === "known" ? [make("span", "note", "Nobody has read any of them yet.")] : [])];
  const several = data.rows.map(r => {
    const read = r.sample.length ? fold(`Read ${r.sample.length}`, make("p", "", make("b", "", "Was it solved for the customer?")), make("ul", "rows", ...r.sample.map(x => sampled(desk, "solved", x.number, quote(make, x.phrase), link(`Read conversation ${x.number}`, address(`/conversations/${x.number}`), "go"))))) : make("span", "note", r.state === "known" ? "Nothing left to read this week" : "");
    return [r.country, make("span", "", r.language), figure(r), r.soon ? `${r.soon.toLocaleString("en-GB")} of the last 7 days` : "", read];
  });
  return make("section", "panel", make("h2", "", "Conversations solved without a person"), make("p", "note", "Solving without a person does not mean solving well: that is why a sample of each row is also reviewed."),
    data.rows.length ? table(["Country", "Language", "Solved", "Too soon to know", "Sample of the week"], several, "solved") : make("div", "empty", make("p", "", "Nothing has been counted yet.")),
    fold("What counts as solved", make("p", "", "It ended without passing to a person, nobody marked a reply as not right, and the customer did not come back about the same thing in 7 days. So it is only known when those 7 days have passed: the figures are of the conversations that ended between 7 and 14 days ago."),
      make("p", "", `With fewer than 30 conversations it says how many, and not a percentage.${data.visitors ? ` ${many(data.visitors, "conversation")} of visitors ${data.visitors === 1 ? "is" : "are"} left out: nobody knows whether they came back.` : " Visitors are left out: nobody knows whether they came back."}`)));
}

// ---- Whether it is well said
function languages(desk, data) {
  const { make } = desk, own = data.languages.filter(x => x.reads), total = x => x.well + x.understood + x.wrong;
  return make("section", "panel", make("h2", "", "Is it well said in this language?"), make("p", "note", `Somebody who reviews each language reads 5 conversations a week. What they said in the last ${data.days} days.`),
    make("ul", "rows", ...data.languages.map(x => make("li", "", make("b", "", `${x.language}: `), total(x) ? `of ${total(x)} read, ${x.well} well said, ${x.understood} understood but not how people say it, and ${x.wrong} wrong.` : `Nobody has read the replies in ${x.language}.`))),
    ...own.map(x => make("div", "stack", make("h3", "", `Replies in ${x.language}, to read this week`), x.replies.length ? make("ul", "rows", ...x.replies.map(r => sampled(desk, "said", r.number, ...r.texts.map(t => { const p = make("p", "quote", t); p.lang = x.id; return p; })))) : make("p", "note", "There is nothing to read now."))));
}

// ---- How long signing takes
function signatures(desk, data) {
  const { make, address } = desk, n = Object.values(data.read).reduce((a, b) => a + b, 0);
  return make("section", "panel", make("h2", "", "Signatures that are too quick"), make("p", "note", `How long passes from opening a change to deciding on it, of whoever has signed more than ${data.least} in ${data.days} days. A short time does not say that it was wrong: that is why some are read.`),
    data.people.length ? table(["Who", "Signatures", "Median time", "Approved"], data.people.map(p => [p.name, String(p.n), took(p.seconds), `${p.approved} %`])) : make("p", "", `Nobody has signed more than ${data.least} yet.`),
    ...(n ? [make("p", "", `Of ${n} read, ${data.read.well} well decided, ${data.read.should_not} should not have been signed, and ${data.read.unknown} not known.`)] : []),
    ...(data.sample.length ? [make("h3", "", `${many(data.sample.length, "signature")} by chance, to read this week`), make("ul", "rows", ...data.sample.map(s => sampled(desk, "signature", s.id, make("div", "", link(s.title, address(`/reviews/${s.draft}`), "go")), make("p", "note", `${s.by} ${s.approved ? "approved it" : "did not approve it"}${s.seconds === null ? "" : `, ${took(s.seconds)} after opening it`}. ${when(s.at)}.`))))] : []));
}

// ---- One group
async function one(box, desk, id) {
  const { call, make, address, visit, options, say, alive } = desk, number = Number(id), chosen = new Set();
  let data = await call("quality_get", { id: Number.isInteger(number) && number > 0 ? number : 0 }), page = 0;
  const top = make("div", "stack"), wrong = alarm(make), examples = make("section", "panel"), decide = make("section", "panel"), proposing = make("div");
  const step = async (work, text) => { wrong.textContent = ""; try { const got = await work(); if (got) { data = got; page = 0; chosen.clear(); paint(); say(text); top.querySelector("h1").focus(); } } catch (e) { wrong.textContent = e.message; if (e.status === 409) wrong.append(" ", button("See it as it is now", () => step(() => call("quality_get", { id: data.id }), "This is how it is now."))); wrong.scrollIntoView({ block: "center" }); } };
  const about = { topic: x => `/content/topic/${encodeURIComponent(x.id)}`, article: x => `/content/article/${encodeURIComponent(x.id)}`, policy: x => `/policies/${encodeURIComponent(x.id)}`, action: x => `/content/action/${encodeURIComponent(x.id)}` };

  function paint() {
    const r = data, h1 = make("h1", "", name(r)); h1.tabIndex = -1;
    const trail = make("nav", "crumbs", link("What to fix today", address("/quality", { invented: r.invented ? "1" : "" }))); trail.setAttribute("aria-label", "Where you are");
    top.replaceChildren(trail, make("div", "head", make("div", "stack tight", h1, make("p", "", r.kind === "no_answer" || !r.about ? r.says : `${r.says}.`), make("p", "note", [r.country, r.languages.join(", "), r.department].filter(Boolean).join(". ")), ...marks(make, r)), ...(r.about && about[r.about.kind] ? [link("See the piece", address(about[r.about.kind](r.about)), "button")] : [])),
      make("p", "", r.affected ? r.known : "Nobody has come across it since."), ...(r.state === "open" ? [] : [make("p", "notice", `${r.states[r.state]}, says ${r.by}, ${when(r.at)}.${r.reason ? ` “${r.reason}”` : ""}`, ...(r.draft ? [link("See the draft", address(`/drafts/${r.draft}`), "button")] : []))]));
    paintExamples(); paintDecide(); paintProposal();
  }
  function paintExamples() {
    const several = data.conversations > 1, out = button("Take the chosen ones to a group of their own", () => step(async () => { const made = await call("quality_split", { id: data.id, revision: data.revision, conversations: [...chosen] }); await visit(`/quality/${made.id}`); }, "")), pages = Math.ceil(data.conversations / data.size);
    const count = () => { out.disabled = !chosen.size; }; count();
    const turn = (text, n) => button(text, async () => { try { const got = await call("quality_get", { id: data.id, page: n }); if (!alive()) return; data = got; page = n; paintExamples(); examples.querySelector("h2").focus(); } catch (e) { wrong.textContent = e.message; } });
    const h2 = make("h2", "", many(data.conversations, "conversation")); h2.tabIndex = -1;
    examples.replaceChildren(h2, ...(data.examples.length ? [make("ul", "rows", ...data.examples.map(x => {
      const check = make("input"); check.type = "checkbox"; check.checked = chosen.has(x.number); check.setAttribute("aria-label", `Choose conversation ${x.number}`); check.onchange = () => { check.checked ? chosen.add(x.number) : chosen.delete(x.number); count(); };
      return make("li", "example-of", ...(several ? [make("label", "check", check)] : []), make("div", "stack tight", quote(make, x.phrase), make("div", "row found", ...(x.reads ? [link(`Conversation ${x.number}`, address(`/conversations/${x.number}`), "go")] : [make("span", "", `Conversation ${x.number}`)]), make("span", "note", `${x.country}. ${x.language}. ${when(x.at)}`))));
    })), make("div", "row", ...(page ? [turn("The ones before", page - 1)] : []), ...(pages > 1 ? [make("span", "note", `Page ${page + 1} of ${pages}`)] : []), ...(page + 1 < pages ? [turn("The next ones", page + 1)] : [])),
      ...(several ? [fold("Are they about different things?", make("p", "", "Choose the ones that are about something else. They stay apart from then on."), out)] : [])] : [make("p", "", "There are none in the last 7 days.")]),
      ...(data.examples.some(x => !x.reads) ? [make("p", "note", "Only whoever may read conversations opens the whole of one.")] : []));
  }
  function paintDecide() {
    const who = make("select"), why = make("textarea"), draft = make("select"), r = data, set = (state, more) => () => step(() => call("quality_set", { id: r.id, revision: r.revision, state, ...more?.() }), "Noted.");
    options(who, [["", "Nobody"], ...r.people.map(p => [p.id, p.name])], r.people.some(p => p.id === r.assigned_id) ? r.assigned_id : "");
    options(draft, [["", "Choose one"], ...r.drafts.map(d => [d.id, d.title])], ""); why.rows = 2; why.maxLength = 500;
    const give = button("Assign", () => step(() => call("quality_assign", { id: r.id, revision: r.revision, person: who.value || null }), who.value ? "Assigned. They find it in their inbox." : "Nobody has it now."));
    decide.replaceChildren(make("h2", "", "What to do"), ...(r.piece && !r.draft ? [make("div", "row", drafting(desk, r, wrong))] : []),
      make("div", "row filters", make("label", "field", "Who looks at it", who), give), ...(r.assigned && !r.people.some(p => p.id === r.assigned_id) ? [make("p", "note", `${r.assigned} has it, and does not see it any more.`)] : []),
      ...(r.state === "open" ? [fold("It is not a problem", make("label", "field", "Why", why), button("It is not a problem", set("not_problem", () => ({ reason: why.value }))), make("p", "note", "It comes back only if it grows by half or more.")),
        ...(r.drafts.length ? [fold("It is already being fixed", make("label", "field", "In which draft", draft), button("It is being fixed there", set("fixing", () => ({ draft: Number(draft.value) || 0 }))), make("p", "note", "When that draft is published, only what comes later is counted."))] : [])]
        : [button("Look at it again", set("open"))]));
  }
  function paintProposal() {
    proposing.replaceChildren(); if (!data.proposes || data.state !== "open") return;
    if (!data.topics.length) return void proposing.append(make("section", "panel", make("h2", "", "Propose an article"), make("p", "", "There is no topic in which you may write.")));
    const topic = make("select"), question = make("input"), said = alarm(make), go = make("button", "main", "Propose an article"), form = make("form", "panel boxed", make("h2", "", "Propose an article"),
      make("p", "", "It opens a draft with what customers asked, and with a gap where the answer goes. Nobody invents the answer: whoever is responsible for the topic is asked for the source."),
      make("label", "field", "The question that it answers, in English", question), make("label", "field", "Topic", topic), make("div", "row", go), said);
    options(topic, [["", "Choose one"], ...data.topics.map(t => [t.id, t.name])], ""); question.maxLength = 300; form.id = "propose";
    form.onsubmit = async e => { e.preventDefault(); said.textContent = ""; if (!topic.value) { said.textContent = "Choose the topic where it goes."; return topic.focus(); } go.disabled = true;
      try { const d = await call("quality_propose", { id: data.id, revision: data.revision, topic: topic.value, question: question.value }); await visit(`/drafts/${d.id}`, { kind: d.kind, card: d.card }); } catch (x) { go.disabled = false; said.textContent = x.message; if (x.field === "question") question.focus(); } };
    proposing.append(form);
  }

  paint();
  box.append(top, wrong, make("div", "columns signal", make("div", "stack wide", examples), make("div", "stack wide", proposing, decide)));
  if (new URLSearchParams(location.search).get("do") === "propose") opening = () => document.querySelector("#propose input")?.focus();
}

let opening = null;
export function shown() { opening?.(); opening = null; }
