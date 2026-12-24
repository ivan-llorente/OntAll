// The complaints desk: /complaints is the queue by deadline, and /complaints/<number> what the customer says, what happened, what applied that day, the decision and the answer.
// A complaint is also a case, so the conversation, the reply and what can be done are those of Cases. The server decides everything; this only shows it.
import { make } from "./frame.js";
import { alarm, conversation } from "./cases-reply.js";
import { doing } from "./cases-do.js";
import { reports } from "./cases.js";
import { button, facts, fold, link, many, table, when } from "./parts.js";

const EVERY = 10000;      // ms between two looks at whether something has come
const TAG = { received: "", looking: "wait", waiting_customer: "wait", answered: "good", closed: "good" };
const SHOW = [["", "Open", "all"], ["mine", "Mine", "mine"], ["free", "Without anybody", "free"], ["answered", "Answered", "answered"]];
const due = d => make("span", d.late || d.unknown ? "tag bad" : d.hurry ? "tag wait" : "", d.says);
const inLanguage = (node, lang) => { if (lang) node.lang = lang; return node; };

export async function show(box, desk, number) { return number ? one(box, desk, number) : list(box, desk); }

// ---- The queue
async function list(box, desk) {
  const { call, address, visit, say, alive } = desk, tabs = make("div", "tabs"), rows = make("div", "stack wide"), read = make("div", "stack wide"), wrong = alarm(); let asked = new URLSearchParams(location.search).get("show"), turn = 0;
  if (!SHOW.some(([k]) => k === asked)) asked = "";
  tabs.setAttribute("role", "group"); tabs.setAttribute("aria-label", "Which complaints");
  const path = c => `/complaints/${encodeURIComponent(c.number)}`;
  const take = c => { const b = button("Take it", async () => {
    b.disabled = true; wrong.textContent = "";
    try { await call("complaint_take", { number: c.number }); if (alive()) await visit(path(c)); } catch (e) { wrong.textContent = e.message; await load().catch(() => {}); }
  }); b.setAttribute("aria-label", `Take the complaint ${c.number}`); return b; };
  const who = c => [make("span", "", c.assigned ? (c.mine ? "You" : c.assigned) : "Nobody"), ...(c.can_take ? [take(c)] : []), ...(c.why_not ? [make("span", "note", c.why_not)] : []), ...(c.nobody ? [make("span", "tag bad", "Nobody can review this complaint")] : [])];
  const row = c => [[link(c.number, address(path(c))), ...(c.test ? [make("span", "tag", "Test")] : [])], c.customer, [make("span", "", c.subject), make("span", "note small", c.words.length > 140 ? `“${c.words.slice(0, 140)}…”` : `“${c.words}”`)], c.country,
    c.lacks ? make("span", "strong", c.language) : c.language, make("div", "row", ...who(c)), make("div", "row", due(c.due), make("span", `tag ${TAG[c.state]}`, c.state_says))];

  /** An answer for whoever reviews the language. They read it and say whether it reads well: the text is not theirs to change */
  function reading(r) {
    const bad = alarm(), note = make("textarea"), place = make("div", "stack"); note.rows = 3; note.maxLength = 4000;
    const send = given => async () => { node.querySelectorAll("button").forEach(b => { b.disabled = true; }); bad.textContent = ""; try { await call("complaint_read", { reading: r.id, ...given() }); await load(); say("Noted."); (box.isConnected ? box : document).querySelector("h1")?.focus(); } catch (e) { bad.textContent = e.message; node.querySelectorAll("button").forEach(b => { b.disabled = false; }); } };
    const good = button("It reads well", send(() => ({ good: true })), "main"), change = button("It has to change", () => { change.hidden = true; place.replaceChildren(make("label", "field", "What has to change", note), make("div", "row", button("Send it back", send(() => ({ good: false, note: note.value })), "main"))); note.focus(); });
    const node = make("article", "boxed stack", make("h3", "", `The answer to ${r.number}, in ${r.language_name}`), make("p", "note", `${r.by} asks you to read it. The customer has not received it.`), inLanguage(make("p", "said-text", r.text), r.language),
      ...(r.original ? [make("h4", "", "What it was translated from"), inLanguage(make("p", "said-text", r.original), r.written_in)] : []), make("div", "row", good, change), place, bad);
    return node;
  }
  async function load() {
    const now = ++turn, got = await call("complaint_list", asked ? { show: asked } : {}); if (now !== turn) return;
    tabs.hidden = !got.handles;
    tabs.replaceChildren(...SHOW.map(([k, name, n]) => { const b = button(`${name}, ${got.totals[n]}`, async () => { asked = k; wrong.textContent = ""; try { await load(); if (!alive()) return; desk.move("/complaints", { show: asked }); tabs.querySelector("[aria-pressed=true]").focus(); say(many(got.totals[n], "complaint")); } catch (e) { wrong.textContent = e.message; } }); b.setAttribute("aria-pressed", k === asked); return b; }));
    read.replaceChildren(...(got.to_read.length ? [make("section", "panel", make("h2", "", "Answers for you to read"), ...got.to_read.map(reading))] : got.handles ? [] : [make("div", "empty", make("h2", "", "No answer waits for you"), make("p", "", "One appears here when nobody of the team speaks its language and you review it."))]));
    rows.replaceChildren(...(!got.handles ? [] : [got.complaints.length ? table(["Number", "Customer", "What it is about", "Country", "Language", "Who has it", "By when"], got.complaints.map(row), "attended complaints")
      : make("div", "empty", make("h2", "", { mine: "You have no complaint", free: "Every complaint has somebody", answered: "Nothing has been answered in the last 30 days" }[asked] ?? "There are no open complaints"), make("p", "", "A complaint appears here when a customer sends one from the chat and it is for your team.")),
      ...(got.elsewhere ? [make("p", "note", `There ${got.elsewhere === 1 ? "is" : "are"} ${many(got.elsewhere, "more open complaint")} of other teams or countries. You cannot see what is in ${got.elsewhere === 1 ? "it" : "them"}.`)] : [])]));
  }
  await load();
  const h1 = make("h1", "", "Complaints"); h1.tabIndex = -1;
  box.append(make("div", "head", make("div", "", h1, make("p", "note", "Whoever took part in what a customer complains of cannot review it. The late ones come first, and those whose deadline is not known."))), read, tabs, wrong, rows);
}

// ---- One complaint
async function one(box, desk, number) {
  const { call, address, say, alive, visit } = desk;
  let data = await call("complaint_get", { number }), clock = null, sending = "answer";
  const id = data.case.id, top = make("div", "stack"), left = make("div", "stack wide"), right = make("div", "stack wide"), own = make("div", "stack wide"), rest = make("div", "stack wide"), wrong = alarm(), dialog = make("dialog", "giving"), drafts = new Map();
  dialog.setAttribute("aria-labelledby", "answer-title"); right.append(own, rest);

  const fresh = () => call("complaint_get", { number, before: data.case.read });
  /** What this page asks of the complaint. If somebody has changed it meanwhile, it is shown as it is now */
  async function ask(name, given = {}) {
    try { return await call(name, { number, before: data.case.read, ...given }); } catch (e) { if (e.status === 409 && alive()) { try { update(await fresh()); } catch { /* the first reason is the one that matters */ } } throw e; }
  }
  /** What the pieces of Cases ask, of its case. What comes back is only the case, so the whole complaint is read again */
  async function askCase(name, given = {}) {
    let got; try { got = await call(name, { case: id, before: data.case.read, ...given }); } catch (e) { if (e.status === 409 && !e.now?.may_ask && alive()) { try { update(await fresh()); } catch { /* the same */ } } throw e; }
    return got.checked ? fresh() : got;
  }
  function update(got, words) { if (!alive()) return; data = got; paint(); if (words) say(words); }
  const lit = n => { right.querySelectorAll(".lit").forEach(x => x.classList.remove("lit")); const at = right.querySelector(`[data-n="${n}"]`); if (at) { at.classList.add("lit"); at.open = true; at.scrollIntoView({ block: "nearest" }); at.querySelector("summary").focus({ preventScroll: true }); } };

  // ---- What is written to the customer: the answer, or something that they are asked for
  const kinds = make("fieldset"), end = make("div", "stack tight");
  function paintKinds() {
    kinds.replaceChildren(make("legend", "", "What you send"), ...[["answer", "The answer to the complaint"], ["ask", "Something that you need from the customer"]].map(([k, name]) => { const r = make("input"); r.type = "radio"; r.name = "sending"; r.value = k; r.checked = k === sending; r.onchange = () => { sending = k; paintEnd(); middle.again(); }; return make("label", "check", r, name); }));
    paintEnd();
  }
  function paintEnd() {
    end.replaceChildren(...(sending === "ask" ? [make("p", "note", data.due.unknown ? "They answer in the chat." : "They answer in the chat. The deadline goes on meanwhile, unless the rules of the country say that it stops.")] : data.missing ? [make("div", "notice bad", make("p", "", data.missing))]
      : [make("p", "note", "Code adds this at the end, and it cannot be taken out:"), make("p", "quote small", data.next), ...(data.readers.length ? [make("p", "note", `Nobody of the team speaks the language, so ${new Intl.ListFormat("en-GB", { type: "disjunction" }).format(data.readers)} reads it first.`)] : [])]));
  }
  const send = async given => {
    if (sending === "ask") return askCase("case_send", given);
    return confirming(await ask("complaint_see", given), given);
  };
  /** The whole answer, before it is sent. Returns the complaint once it is, or nothing */
  const confirming = (seen, given) => new Promise(done => {
    const title = make("h2", "", seen.can_send ? "This is what the customer will read" : "Somebody has to read it first"), bad = alarm(); let result = null; title.id = "answer-title";
    const go = button(seen.can_send ? `Send the answer in ${seen.language_name}` : `Ask ${seen.readers.join(" or ")} to read it`, async () => {
      dialog.querySelectorAll("button").forEach(b => { b.disabled = true; }); bad.textContent = "";
      try { const got = await ask(seen.can_send ? "complaint_answer" : "complaint_ask_reading", { ...given, next: seen.next }); if (seen.can_send) result = got; else { update(got); told.textContent = "It is asked for. What you have written stays here."; } dialog.close(); } catch (e) { bad.textContent = e.message; back.disabled = false; back.focus(); }
    }, "main"), back = button("Go back", () => dialog.close(), "plain");
    const waits = seen.read && seen.read.good === null, no = seen.read?.good === false;
    dialog.replaceChildren(title, make("p", "note", `${data.number}. Your decision: ${seen.outcome}. It cannot be changed afterwards.`), inLanguage(make("div", "boxed stack", make("p", "said-text", seen.text), make("p", "said-text", seen.next)), seen.language),
      ...(seen.original ? [fold("What you wrote. The customer can see it too", make("p", "said-text", seen.original))] : []), ...(waits ? [make("p", "", "It is waiting to be read.")] : no ? [make("p", "", `${seen.read.read_by} sent it back: ${seen.read.note}`)] : []), bad, make("div", "row", ...(waits || no ? [] : [go]), back));
    dialog.onclose = () => done(result); dialog.showModal();
  });

  const middle = conversation({ id, call, ask: askCase, update, lit, address, data: data.case, own: { title: "Write to the customer", before: [kinds, end], name: language => sending === "ask" ? `Send in ${language}` : "Send the answer", send } });
  const side = doing({ id, ask: askCase, update, address, reports, visit, say });

  // ---- What is of the complaint alone
  const told = make("p", "note"); told.setAttribute("role", "status");
  const panel = (name, ...inside) => make("section", "panel", Object.assign(make("h2", "", name), { tabIndex: -1 }), ...inside);
  /** A form that keeps what was written while the page is painted again */
  const kept = (name, node, value = "") => { node.value = drafts.get(name) ?? value; node.oninput = () => drafts.set(name, node.value); return node; };
  function sender(name, work, cls = "main") {
    const bad = alarm(), b = button(name, async () => { b.disabled = true; bad.textContent = ""; try { await work(); } catch (e) { b.disabled = false; bad.textContent = e.message; } }, cls); return [b, bad];
  }

  function decision() {
    const d = data.decision, open = data.case.acts && !data.answer;
    if (!open) return panel("Decision", d.outcome ? facts([["Who is right", data.outcomes[d.outcome]], ["Why", d.why], ["What is done", data.ways[d.done]], ["Who decided", d.by]]) : make("p", "note", "Nobody has decided yet."));
    const radios = (name, legend, all, value) => make("fieldset", "", make("legend", "", legend), ...Object.entries(all).map(([k, text]) => { const r = make("input"); r.type = "radio"; r.name = name; r.value = k; r.checked = k === (drafts.get(name) ?? value); r.onchange = () => { drafts.set(name, k); hint(); }; return make("label", "check", r, text); }));
    const why = kept("why", make("textarea"), d.why ?? ""), note = make("p", "note"); why.rows = 4; why.maxLength = 2000;
    const chosen = name => node.querySelector(`[name=${name}]:checked`)?.value;
    const [go, bad] = sender(d.outcome ? "Save the change" : "Save the decision", async () => { const got = await ask("complaint_decide", { outcome: chosen("outcome"), done: chosen("done"), why: why.value }); ["outcome", "done", "why"].forEach(k => drafts.delete(k)); update(got, "The decision is saved."); own.querySelector("h2").focus(); });
    const node = panel("Decision", radios("outcome", "Is the customer right?", data.outcomes, d.outcome), make("label", "field", "Why", why), make("p", "note", "For the staff. The customer reads your answer, not this."), radios("done", "What is done", data.ways, d.done), note, make("div", "row", go), bad);
    function hint() {
      const done = drafts.get("done") ?? d.done;
      note.textContent = done === "correct" ? (data.case.prepared.length ? "What you have prepared is below, in “What you can do”." : "Prepare it below, in “What you can do”. The same rules apply as in any case.") : done === "report" ? (data.case.reports.length ? "You have reported it." : "Report it below, in “Something is wrong here”. Whoever is in charge of the piece looks at it.") : "";
      note.hidden = !note.textContent;
    }
    hint(); return node;
  }
  function notes() {
    const text = kept("note", make("textarea")); text.rows = 3; text.maxLength = 4000;
    const [go, bad] = sender("Add the note", async () => { const got = await ask("complaint_note", { text: text.value }); drafts.delete("note"); update(got, "The note is saved."); }, "");
    return panel("Notes", make("p", "", make("span", "tag secret", "Do not tell the customer")), ...(data.notes.length ? [make("ul", "rows", ...data.notes.map(n => make("li", "stack tight", make("p", "note small", `${n.by}, ${when(n.at)}`), make("p", "said-text", n.text))))] : []), ...(data.case.acts ? [make("label", "field", "A note for whoever looks into it", text), make("div", "row", go), bad] : data.notes.length ? [] : [make("p", "note", "There are none.")]));
  }
  function readings() {
    const says = r => r.good === null ? "Waiting to be read" : r.good ? `${r.read_by}: it reads well` : `${r.read_by} sent it back: ${r.note}`;
    return data.readings.length ? [panel("Who has read the answer", make("ul", "rows", ...data.readings.map(r => make("li", "stack tight", make("p", "", says(r)), fold("The text", inLanguage(make("p", "said-text", r.text), r.language))))))] : [];
  }
  function ending() {
    if (data.state !== "answered" || !data.case.acts) return [];
    const [go, bad] = sender("Close the complaint", async () => { update(await ask("complaint_close"), "The complaint is closed."); });
    return [panel("Is anything left to do?", make("p", "", "Close it when there is nothing else to correct. What the customer has not confirmed yet is withdrawn."), make("div", "row", go), bad)];
  }

  function paint() {
    const c = data.case, h1 = make("h1", "", `${data.title}, ${data.number}`), crumbs = make("nav", "crumbs", link("Complaints", address("/complaints"))); crumbs.setAttribute("aria-label", "Where you are"); h1.tabIndex = -1;
    const take = button("Take it", async () => { take.disabled = true; wrong.textContent = ""; try { update(await ask("complaint_take"), "The complaint is yours."); top.querySelector("h1").focus(); } catch (e) { take.disabled = false; wrong.textContent = e.message; } }, "main");
    top.replaceChildren(crumbs, make("div", "head", make("div", "", h1, make("p", "note", `${data.subject === "Not known yet" ? "It is not known yet what it is about" : data.subject}. ${c.assigned ? (c.mine ? "You have it" : `${c.assigned} has it`) : "Nobody has it"}.`),
      make("div", "row", make("span", "label", data.country), make("span", "label", data.speaks), make("span", `tag ${TAG[data.state]}`, data.state_says), due(data.due))), ...(c.can_take && !data.answer ? [take] : [])), wrong,
      ...(c.secret.length ? [make("div", "notice bad", ...c.secret.map(x => make("p", "", make("b", "", x))))] : []), ...(c.stop && !data.answer ? [make("div", "notice", make("p", "", c.stop))] : []));
    paintLeft(); paintKinds(); middle.paint(data.answer && c.acts ? { ...c, acts: false, stop: "The answer is sent." } : c);
    own.replaceChildren(...ending(), ...(data.apart ? [] : [decision(), notes(), ...readings()])); rest.replaceChildren(...side.paint(c));
  }

  function paintLeft() {
    const c = data.case, none = text => make("p", "note", text), foreign = data.language !== c.language.mine, cost = data.price == null ? "price not known yet" : data.price < 0.01 ? "less than $0.01" : `about $${data.price.toFixed(2)}`;
    const [go, bad] = sender(`Translate it into ${c.language.mine_name} (${cost})`, async () => update(await ask("complaint_translate"), "It is translated."), "");
    const did = o => make("li", "stack tight", make("b", "", `${o.team}, ${o.by || "nobody took it"}`), make("p", "note", `Case ${o.number}, ${when(o.at)}. ${o.state_says}`), make("p", "", o.needs), ...(o.outcome ? [make("p", "", `How it ended: ${o.outcome}`)] : []), ...(o.did.length ? [make("ul", "", ...o.did.map(x => make("li", "", x)))] : []));
    const read = c.checked.map(b => fold(b.name, facts(b.rows.map(r => [r.name, r.value, ...(r.internal ? [make("span", "tag secret", "Do not tell the customer")] : [])]))));
    left.replaceChildren(panel("What the customer says", make("p", "note", `${when(data.at)}. Their words, as they wrote them.`), inLanguage(make("p", "quote said-text", data.text), data.language),
        ...(data.translation ? [make("div", "translated", make("small", "", "Automatic translation"), make("p", "said-text", data.translation.text))] : foreign && c.acts && c.help.engine.ready ? [go, bad] : [])),
      ...(data.answer ? [panel("The answer", make("p", "note", `Sent on ${when(data.answered_at)}. The customer keeps it in the chat.`), inLanguage(make("p", "said-text boxed", data.answer.text), data.answer.language), ...(data.answer.original ? [fold("What was written", inLanguage(make("p", "said-text", data.answer.original), data.answer.written_in))] : []))] : []),
      panel("What happened", link("See what happened inside, step by step", address(`/conversations/${c.talk}`)), make("h3", "", "Who attended them"), data.others.length ? make("ul", "rows", ...data.others.map(did)) : none("Only the chat. No person had a case of this conversation."),
        make("h3", "", "What was tried"), c.tried.length ? make("ul", "rows", ...c.tried.map(x => make("li", "stack tight", make("div", "row", make("span", `tag ${x.bad ? "bad" : ""}`, x.says), x.action), ...(x.rule ? [make("p", "note", x.rule)] : []), ...(x.text ? [make("p", "note", x.text)] : [])))) : none("The chat did not try to do anything."),
        make("h3", "", "What they were told"), ...(c.told.length ? c.told.map(x => make("p", "quote small", x)) : [none("No fixed text was shown to them. The conversation has the rest.")])),
      ...(read.length ? [panel(`Their data now, at ${c.read_at}`, ...read)] : []));
  }

  async function look() {     // whether the customer has answered or somebody has read the answer. Nobody loses what they were writing
    clearTimeout(clock); if (!alive()) return;
    if (!document.hidden && data.case.mine && !dialog.open) try {
      const got = await fresh(); if (!alive()) return;
      const moved = got.state !== data.state || JSON.stringify(got.readings) !== JSON.stringify(data.readings);
      data = { ...data, state: got.state, state_says: got.state_says, due: got.due, readings: got.readings, case: { ...data.case, messages: got.case.messages, prepared: got.case.prepared, exceptions: got.case.exceptions, seconds: got.case.seconds, lacks: got.case.lacks, can: got.case.can } };
      if (moved && !box_busy()) { paint(); say(`${data.state_says}.`); } else { if (side.news(data.case)) say("There is something new about what you asked for."); if (middle.news(data.case)) say("There is something new in the conversation."); }
    } catch { /* the next time */ }
    clock = setTimeout(look, EVERY);
  }
  const box_busy = () => !!rest.querySelector("form,.boxed input,.boxed textarea,.boxed select");     // a form is open beside

  paint(); clock = setTimeout(look, EVERY);
  box.append(top, told, make("div", "attending", left, middle.node, right), dialog);
}
