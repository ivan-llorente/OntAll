// The supervisor's shift: the cases by the time they have left, what waits for a decision and which languages nobody speaks.
// The server works out the order each time. This asks again every few seconds and only touches what has changed, so nobody loses a form.
import { make } from "./frame.js";
import { alarm } from "./cases-reply.js";
import { button, facts, link, many, table } from "./parts.js";

const EVERY = 15000;      // ms between two looks

export async function show(box, desk) {
  const { call, address, alive, say } = desk;
  const h1 = make("h1"), now = make("p", "note"), top = make("div", "stack"), rows = make("div"), decide = make("section", "panel"), gaps = make("div", "stack"), quick = make("div", "stack"), wrong = alarm(), dialog = make("dialog", "giving");
  const was = {}, cards = new Map(); let clock = null, heading = "";
  h1.tabIndex = -1; decide.tabIndex = -1; decide.id = "decisions"; dialog.setAttribute("aria-labelledby", "giving-title");

  /** Paints a part only if what it shows is not the same. The focus goes back to the same place of the new one */
  function part(name, node, what, paint) {
    const text = JSON.stringify(what); if (was[name] === text) return; was[name] = text;
    const at = node.contains(document.activeElement) ? document.activeElement.dataset.at : null;
    node.replaceChildren(...paint()); if (at) (node.querySelector(`[data-at="${CSS.escape(at)}"]`) ?? h1).focus({ preventScroll: true });
  }
  const marked = (node, at) => { node.dataset.at = at; return node; };

  // ---- The cases
  const row = c => [
    [marked(link(c.customer, address(c.complaint ? `/complaints/${encodeURIComponent(c.complaint)}` : `/cases/${encodeURIComponent(c.id)}`)), `open ${c.id}`), make("span", "note", `${c.number}, ${c.team}, ${c.country}`)],
    [make("span", "", c.needs), ...(c.by_model ? [make("span", "note small", "Summed up by the AI")] : []), ...(c.kind === "urgent" || c.kind === "complaint" || c.test ? [make("span", "row", ...(c.kind === "urgent" ? [make("span", "tag bad", "Urgent")] : c.kind === "complaint" ? [make("span", "tag other", "Complaint")] : []), ...(c.test ? [make("span", "tag", "Test")] : []))] : [])],
    c.lacks ? make("span", "strong", c.language) : c.language,
    [c.asked ? marked(button(c.turn, () => { const card = cards.get(c.asked)?.node ?? decide; card.scrollIntoView({ block: "start" }); (card.querySelector("h3") ?? card).focus({ preventScroll: true }); }, "ask"), `turn ${c.id}`) : make("span", c.blocked ? "tag bad" : "", c.turn), marked(button(c.assigned ? "Reassign" : "Assign", () => give(c)), `give ${c.id}`)],
    c.due ? make("span", c.due.late ? "tag bad" : c.hurry ? "tag wait" : "", c.due.says) : make("span", "note", c.no_term)];

  // ---- Giving a case to somebody
  async function give(c) {
    wrong.textContent = ""; let got;
    try { got = await call("shift_people", { case: c.id }); } catch (e) { wrong.textContent = e.message; look(); return; }
    if (!alive()) return;
    const bad = alarm(), title = make("h2", "", `${got.had ? "Reassign" : "Assign"} the case of ${got.customer}`), close = button("Cancel", () => dialog.close(), "plain"); title.id = "giving-title";
    const one = p => {
      const says = [p.has ? "Has it now" : null, p.cases ? many(p.cases, "case") : p.has ? "no cases" : "No cases", p.speaks === null ? "languages not noted" : p.speaks ? `speaks ${got.language}` : `does not speak ${got.language}`].filter(Boolean).join(", ");
      const b = button(p.you ? "Take it myself" : `Give it to ${p.name}`, async () => {
        dialog.querySelectorAll("button").forEach(x => { x.disabled = true; }); bad.textContent = "";
        try { const done = await call("shift_assign", { case: c.id, to: p.id, had: got.had }); dialog.close(); await look(); say(done.says); told.textContent = done.says; } catch (e) { bad.textContent = e.message; dialog.querySelectorAll("button").forEach(x => { x.disabled = false; }); close.focus(); look(); }
      });
      return make("li", "row", make("div", "grow", make("b", "", p.name), make("p", "note", says)), ...(p.has ? [] : [b]));
    };
    dialog.replaceChildren(title, make("p", "note", got.says), ...(got.apart ? [make("p", "note", got.apart)] : []), ...(got.people.some(p => !p.has) ? [] : [make("p", "", "There is nobody else who can have it.")]), make("ul", "rows", ...got.people.map(one)),
      make("p", "note", got.had ? `${got.had_name} is told. What was being written to the customer goes with the case.` : "They are told when they open their cases."), bad, make("div", "row", close));
    dialog.onclose = () => { (rows.querySelector(`[data-at="${CSS.escape(`give ${c.id}`)}"]`) ?? h1).focus({ preventScroll: true }); };
    dialog.showModal();
  }

  // ---- What only a supervisor can decide
  function card(d) {
    const node = make("article", "boxed stack"), bad = alarm(), note = make("input"), other = make("div", "stack"), h3 = make("h3", "", d.says), whom = d.by.split(" ")[0]; h3.tabIndex = -1; note.maxLength = 500;
    const send = (name, given, cls = "") => button(name, async () => {
      node.querySelectorAll("button").forEach(b => { b.disabled = true; }); bad.textContent = "";
      try { const done = await call("exception_decide", { id: d.id, note: note.value, ...given() }); cards.delete(d.id); was.decisions = null; await look(); say(done.says); told.textContent = done.says; h1.focus(); } catch (e) { bad.textContent = e.message; node.querySelectorAll("button").forEach(b => { b.disabled = false; }); if (e.status === 409) { was.decisions = null; look(); } }
    }, cls);
    const change = d.amount && button("Ask for another amount", () => {
      const amount = make("input"); amount.type = "number"; amount.min = 0; amount.step = "any"; amount.name = "amount";
      const go = send("Ask for it", () => ({ how: "another", amount: amount.value === "" ? null : Number(amount.value) }), "main"), back = button("Cancel", () => { other.replaceChildren(); change.hidden = false; change.focus(); }, "plain");
      change.hidden = true; other.replaceChildren(make("label", "field narrow", `Which amount${d.amount.money ? ", in euros" : ""}`, amount), make("p", "note", `${whom} has to ask for it again with that amount.`), make("div", "row", go, back)); amount.focus();
    });
    node.append(h3, make("p", "note", `Asked at ${d.at}, case ${d.number}`), facts([
      ["Reason", d.reason], ...(d.blocked ? [["What says no", d.blocked]] : []), ...(d.values ? [["What it carries", d.values]] : []), ...(d.checked.length ? [["Checked by code", make("ul", "", ...d.checked.map(x => make("li", "", x)))]] : []), ...(d.effect ? [["What changes", d.effect]] : []), ...(d.limit ? [["The most you can authorise", d.limit]] : [])]),
      ...(d.why_not ? [make("p", "notice", d.why_not)] : []),
      ...(d.yours ? [make("p", "note", "You asked for it, so somebody else has to decide.")] : [make("label", "field", `Note for ${whom}, if you want`, note),
        make("div", "row", ...(d.can ? [send(d.button, () => ({ how: "authorise" }), "main")] : []), send("Refuse", () => ({ how: "refuse" })), ...(change ? [change] : [])), other, ...(d.can ? [make("p", "note", "It counts for an hour, once, and only for exactly this.")] : [])]), bad, link("Open the case", address(`/cases/${encodeURIComponent(d.case)}`)));
    return node;
  }
  function decisions(all) {      // a card in which somebody is writing stays as it is: the server looks at everything again when it is decided
    const text = JSON.stringify(all); if (was.decisions === text) return; was.decisions = text;
    const nodes = all.map(d => {
      const had = cards.get(d.id), same = JSON.stringify(d); if (had && (had.same === same || had.node.contains(document.activeElement) || [...had.node.querySelectorAll("input")].some(i => i.value))) return had.node;
      const node = card(d); cards.set(d.id, { node, same }); return node;
    });
    for (const id of [...cards.keys()]) if (!all.some(d => d.id === id)) cards.delete(id);
    const now = [...decide.querySelectorAll("article")]; decide.hidden = !all.length;
    if (nodes.length !== now.length || nodes.some((n, i) => n !== now[i])) decide.replaceChildren(make("h2", "", "It needs your decision"), ...nodes);
  }

  // ---- The page
  const told = make("p", "note told"); told.setAttribute("role", "status");
  const lacks = g => make("li", "", make("b", "", g.language), make("p", "note", `${many(g.cases, "case")}${g.complaints ? `, ${g.complaints === g.cases ? (g.cases === 1 ? "a complaint" : "all complaints") : `${g.complaints} of them ${g.complaints === 1 ? "a complaint" : "complaints"}`}` : ""}. ${g.team}, ${g.country}`));
  const fast = q => make("li", "stack tight", make("b", "", q.yours ? "Yours" : q.who), make("p", "", q.says), ...(q.review.length ? [make("ul", "links", ...q.review.map(r => make("li", "", link(r.number, address(`/conversations/${r.talk}`)))))] : []));
  function paint(got) {
    if (h1.textContent !== got.heading) h1.textContent = got.heading;
    now.textContent = got.now; document.title = `${got.heading}, ${desk.companyName}`;
    if (heading && heading !== got.heading) say(got.heading); heading = got.heading;
    const asked = new Map(got.decisions.map(d => [d.case, d.id]));
    if (got.supervises) part("cases", rows, [got.cases, [...asked]], () => got.cases.length ? [table(["Customer", "What they need", "Language", "Whose turn it is", "Due"], got.cases.map(c => row({ ...c, asked: asked.get(c.id) })), "attended shift")] : [make("div", "empty", make("p", "", "A case appears here when the chat passes a customer to a person of your teams."))]);
    decisions(got.decisions);
    part("gaps", gaps, got.gaps, () => got.supervises ? [make("section", "panel", make("h2", "", "Gaps today"), ...(got.gaps.length ? [make("ul", "rows", ...got.gaps.map(lacks)), make("p", "note", got.gap)] : [make("p", "note", "Somebody speaks the language of every open case.")]))] : []);
    part("quick", quick, got.quick, () => got.quick.length || !got.supervises ? [make("section", "panel", make("h2", "", "Signatures that are too quick"), ...(got.quick.length ? [make("ul", "rows", ...got.quick.map(fast))] : [make("p", "note", "Nobody has authorised almost everything in a few seconds this week.")]))] : []);
  }
  async function look() {
    clearTimeout(clock); if (!alive()) return;
    if (!document.hidden) try { const got = await call("shift_get"); if (alive()) { paint(got); lost.textContent = ""; } } catch (e) { if (alive()) lost.textContent = `This is not up to date. ${e.message}`; }
    clearTimeout(clock); clock = setTimeout(look, EVERY);
  }
  const lost = alarm();
  paint(await call("shift_get")); clock = setTimeout(look, EVERY);
  document.addEventListener("visibilitychange", function back() { if (!alive()) document.removeEventListener("visibilitychange", back); else if (!document.hidden) look(); });
  top.append(make("div", "head", make("div", "", h1, now)), told, lost, wrong);
  box.append(top, rows, decide, make("div", "pair", gaps, quick), dialog);
}
