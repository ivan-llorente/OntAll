// What the chat passed to a person: /cases is whose each one is, and /cases/<case> what is known, what was said and what can be done.
// What code has checked, what the customer has said and what the AI writes are never together. The server decides everything; this only shows it.
import { make } from "./frame.js";
import { alarm, conversation } from "./cases-reply.js";
import { doing } from "./cases-do.js";
import { button, fold, link, many, table, when } from "./parts.js";

const EVERY = 10000;      // ms between two looks at whether the customer has answered
const TAG = { open: "", for_customer: "wait", passed: "", solved: "good" };
const ASKED = { "Waiting for a decision": "wait", Authorised: "good", "Another amount": "wait" };
const SHOW = [["", "My team's", "all"], ["mine", "Mine", "mine"], ["free", "Without anybody", "free"]];

export async function show(box, desk, id) { return id ? one(box, desk, id) : list(box, desk); }

// ---- The list
async function list(box, desk) {
  const { call, address, visit, say, alive } = desk, tabs = make("div", "tabs"), moved = make("div", "stack told"), rows = make("div", "stack wide"), wrong = alarm(); let asked = new URLSearchParams(location.search).get("show"), turn = 0;
  if (!SHOW.some(([k]) => k === asked)) asked = "";
  tabs.setAttribute("role", "group"); tabs.setAttribute("aria-label", "Which cases");

  const take = c => button("Take it", async e => {
    e.currentTarget.disabled = true; wrong.textContent = "";
    try { await call("case_take", { case: c.id }); if (alive()) await visit(`/cases/${encodeURIComponent(c.id)}`); } catch (error) { wrong.textContent = error.message; await load().catch(() => {}); }
  });
  const row = c => [
    [link(c.customer, address(c.complaint ? `/complaints/${encodeURIComponent(c.complaint)}` : `/cases/${encodeURIComponent(c.id)}`)), make("span", "note", `${c.number}, ${c.team}, ${c.country}`)],
    [make("span", "", c.words && !c.by_model ? `“${c.words}”` : c.needs), make("span", "note small", c.words && !c.by_model ? "Their words" : c.by_model ? "Summed up by the AI" : "Written by code")],
    c.language,
    [make("span", "row", ...(c.kind === "urgent" ? [make("span", "tag bad", "Urgent")] : c.kind === "complaint" ? [make("span", "tag other", "Complaint")] : []), make("span", `tag ${TAG[c.state]}`, c.state_says), ...(c.exception ? [make("span", `tag ${ASKED[c.exception] ?? "bad"}`, `Exception: ${c.exception[0].toLowerCase()}${c.exception.slice(1)}`)] : []), ...(c.test ? [make("span", "tag", "Test")] : []))],
    c.due ? make("span", c.overdue ? "tag bad" : "", c.due) : make("span", "note", c.state === "for_customer" ? "When they answer" : "No term set"),
    c.assigned ? (c.mine ? "You" : c.assigned) : c.complaint ? "Nobody" : take(c)];

  /** What a supervisor has given or taken away, until this person says that they have seen it */
  const told = m => {
    const node = make("div", "notice", make("p", "", m.says), ...(m.case ? [link("Open the case", address(`/cases/${encodeURIComponent(m.case)}`))] : []), button("Got it", async e => {
      e.currentTarget.disabled = true; try { await call("case_moved_seen", { id: m.id }); node.remove(); say("Noted."); (tabs.querySelector("[aria-pressed=true]") ?? box).focus(); } catch (error) { wrong.textContent = error.message; node.querySelector("button").disabled = false; }
    })); return node;
  };
  async function load() {
    const now = ++turn, got = await call("case_list", asked ? { show: asked } : {}); if (now !== turn) return null;
    tabs.replaceChildren(...SHOW.map(([k, name, n]) => { const b = button(`${name}, ${got.totals[n]}`, async () => { asked = k; wrong.textContent = ""; try { await load(); if (!alive()) return; desk.move("/cases", { show: asked }); tabs.querySelector("[aria-pressed=true]").focus(); say(many(got.totals[n], "case")); } catch (e) { wrong.textContent = e.message; } }); b.setAttribute("aria-pressed", k === asked); return b; }));
    moved.replaceChildren(...got.moved.map(told));
    rows.replaceChildren(got.cases.length ? table(["Customer", "What they need", "Language", "State", "Answer before", "Who has it"], got.cases.map(row), "attended")
      : make("div", "empty", make("h2", "", asked === "mine" ? "You have no case" : asked === "free" ? "Every case has somebody" : "There are no open cases"), make("p", "", asked === "mine" ? "Take one from “Without anybody”." : "A case appears here when the chat passes a customer to a person of your team."), ...(asked ? [] : [link("Open the test bench", address("/bench"), "button")])),
      ...(got.elsewhere ? [make("p", "note", `There ${got.elsewhere === 1 ? "is" : "are"} ${many(got.elsewhere, "more open case")} of other teams or countries. You cannot see what is in ${got.elsewhere === 1 ? "it" : "them"}.`)] : []),
      ...(got.reports.length ? [make("section", "panel", make("h2", "", "What you have reported"), reports(got.reports))] : []));
    return got;
  }
  await load();
  box.append(make("div", "head", make("div", "", make("h1", "", "Cases"), make("p", "note", "What the chat could not solve and has passed to a person. The urgent ones come first."))), moved, tabs, wrong, rows);
}

/** The faults that this person has reported, with what was decided */
export const reports = all => make("ul", "rows", ...all.map(r => make("li", "stack tight", make("div", "row", make("b", "", `«${r.name}»${r.country ? `, ${r.country}` : ""}`), make("span", "tag", r.says), ...(r.harm ? [make("span", "tag bad", "It can do harm now")] : [])), ...(r.note ? [make("p", "", r.note)] : []), make("p", "note", r.decided || `Nobody has decided yet. Reported on ${when(r.at)}.`))));

// ---- One case
async function one(box, desk, id) {
  const { call, address, say, alive } = desk;
  let data = await call("case_get", { case: id }), clock = null;
  if (data.complaint) { desk.move(`/complaints/${encodeURIComponent(data.complaint.number)}`); return (await import("./complaints.js")).show(box, desk, data.complaint.number); }     // it has a page of its own
  const top = make("div", "stack"), left = make("div", "stack wide"), right = make("div", "stack wide"), wrong = alarm(), changed = make("div");
  changed.setAttribute("role", "status");

  /** What the page asks for goes with what it had read, so the server says what has changed since then */
  async function ask(name, given = {}) {
    try { return await call(name, { case: id, before: data.read, ...given }); } catch (e) {
      if (e.status === 409 && !e.now?.may_ask && alive()) { try { update(await call("case_get", { case: id, before: data.read })); } catch { /* the first reason is the one that matters */ } }
      throw e;
    }
  }
  function update(got, words) { if (!alive()) return; data = got; paint(); if (words) say(words); }
  const lit = n => { right.querySelectorAll(".lit").forEach(x => x.classList.remove("lit")); const at = right.querySelector(`[data-n="${n}"]`); if (at) { at.classList.add("lit"); at.open = true; at.scrollIntoView({ block: "nearest" }); at.querySelector("summary").focus({ preventScroll: true }); } };
  const middle = conversation({ id, call, ask, update, lit, address, data }), side = doing({ id, ask, update, address, reports, visit: desk.visit, say });

  function paint() {
    const h1 = make("h1", "", data.title), crumbs = make("nav", "crumbs", link("Cases", address("/cases"))); crumbs.setAttribute("aria-label", "Where you are"); h1.tabIndex = -1;
    const take = button("Take it", async () => { take.disabled = true; wrong.textContent = ""; try { update(await ask("case_take"), "The case is yours."); top.querySelector("h1").focus(); } catch (e) { take.disabled = false; wrong.textContent = e.message; } }, "main");
    const facts = [`Case ${data.number}`, data.team, data.assigned ? (data.mine ? "You have it" : `${data.assigned} has it`) : "Nobody has it"];
    top.replaceChildren(crumbs, make("div", "head", make("div", "", h1, make("p", "note", facts.join(". ")),
      make("div", "row", ...data.labels.map(x => make("span", "label", x)), ...(data.kind === "urgent" ? [make("span", "tag bad", "Urgent")] : []), ...(data.due ? [make("span", `tag ${data.overdue ? "bad" : "wait"}`, data.overdue ? data.due : `Answer before ${data.due}`)] : []), ...(data.state === "open" ? [] : [make("span", `tag ${TAG[data.state]}`, data.state_says)]))), ...(data.can_take ? [take] : [])), wrong,
      ...(data.secret.length ? [make("div", "notice bad", ...data.secret.map(x => make("p", "", make("b", "", x))))] : []),
      ...(data.stop ? [make("div", "notice", make("p", "", data.stop), ...(data.outcome ? [make("p", "", `What was agreed: ${data.outcome}`)] : []))] : []));
    paintLeft(); middle.paint(data); right.replaceChildren(...side.paint(data));
  }

  function paintLeft() {
    const block = (name, ...inside) => make("section", "panel", make("h3", "", name), ...inside), none = text => make("p", "note", text);
    const again = button("Read again", async () => { again.disabled = true; wrong.textContent = ""; try { const got = await ask("case_get"); update(got, got.changed.length ? `${many(got.changed.length, "thing")} changed.` : "Nothing has changed."); left.querySelector(".again")?.focus(); } catch (e) { again.disabled = false; wrong.textContent = e.message; } }, "again");
    const moved = (thing, field) => data.changed.some(x => x.thing === thing && x.field === field);
    const thing = b => { const dl = make("dl", "facts"); for (const r of b.rows) { const now = moved(`${b.kind}/${b.id}`, r.field); dl.append(make("dt", "", r.name), make("dd", now ? "changed" : "", r.value, ...(now ? [make("span", "tag wait", "Changed")] : []), ...(r.internal ? [make("span", "tag secret", "Do not tell the customer")] : []))); } return dl; };
    const named = b => make("div", "stack tight", make("h4", "", b.name), thing(b));
    const first = data.checked.filter(b => b.target || b.kind === "customer"), rest = data.checked.filter(b => !first.includes(b));
    changed.replaceChildren(...(data.changed.length ? [make("div", "notice", make("div", "", make("b", "", "It has changed since you read it"), make("ul", "", ...data.changed.map(x => make("li", "", `${x.name}: ${x.before}, and now ${x.now}`)))))] : []));
    left.replaceChildren(make("h2", "", "What happened in the chat"),
      block("Asks for", make("p", "", data.asks.text), make("p", "note small", data.asks.by_model ? "Summed up by the AI. It may be wrong." : "Written by code.")),
      make("section", "panel read", make("header", "", make("h3", "", `Checked at ${data.read_at}`), again), changed, ...(data.checked.length ? [...first.map(named), ...(rest.length ? [fold(`${many(rest.length, "more thing")} of theirs`, ...rest.map(named))] : [])] : [none(data.known ? "There is no data." : "It is not known who writes, so there is no data of any customer.")])),
      block("Said by the customer, not checked", ...(data.said.length ? data.said.map(x => make("div", "", ...(x.what ? [make("p", "note small", x.what)] : []), make("p", "quote small", x.text))) : [none("Nothing apart from the conversation.")]), ...(data.contact ? [make("p", "", `How to reach them: ${Object.values(data.contact).filter(Boolean).join(", ")}`)] : [])),
      block("What was tried", ...(data.tried.length ? [make("ul", "rows", ...data.tried.map(x => make("li", "stack tight", make("div", "row", make("span", `tag ${x.bad ? "bad" : ""}`, x.says), x.action), ...(x.rule ? [make("p", "note", x.rule)] : []), ...(x.text ? [make("p", "note", x.text)] : []))))] : [none("The chat did not try to do anything.")])),
      block("Already told", ...(data.told.length ? data.told.map(x => make("p", "quote small", x)) : [none("No fixed text has been shown to them.")])),
      ...(data.earlier ? [block(`Before, in ${data.earlier.team}`, make("p", "", `${data.earlier.by || "Nobody"} passed it, from the case ${data.earlier.number}: ${data.earlier.outcome}`), ...(data.earlier.did.length ? [make("ul", "", ...data.earlier.did.map(x => make("li", "", x)))] : []))] : []));
  }

  async function look() {     // whether the customer has answered. It only touches the conversation, so nobody loses what they were doing
    clearTimeout(clock); if (!alive()) return;
    if (!document.hidden && data.mine && data.acts) try { const got = await call("case_get", { case: id, before: data.read }); if (alive()) { data = { ...data, messages: got.messages, prepared: got.prepared, state: got.state, exceptions: got.exceptions, seconds: got.seconds, lacks: got.lacks, can: got.can }; if (side.news(data)) say("There is something new about what you asked for."); if (middle.news(data)) say("There is something new in the conversation."); } } catch { /* the next time */ }
    clock = setTimeout(look, EVERY);
  }
  paint(); clock = setTimeout(look, EVERY);
  box.append(top, make("div", "attending", left, middle.node, right));
}
