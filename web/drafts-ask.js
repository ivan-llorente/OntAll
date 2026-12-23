// "Ask for a signature", in a draft: how risky the change is and why, who can sign it, what is left, and what became of the request.
import { button, fold, link, or, reasons, risk, when } from "./parts.js";
import { make } from "./frame.js";

const AS = { owner: "for the department", market: "for the countries", risk: "for Risk and compliance", language_reviewer: "as a reviewer of the language", actions: "as owner of actions" };

const on = d => new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/** Who signs, a line for each one. While somebody can still decide, the server does not say who has */
export function signers(all) {
  return make("ol", "", ...all.map(s => make("li", "", `${s.who.length ? or(s.who) : "Nobody can now"}, ${s.keys.map(k => AS[k]).join(" or ")}`, ...("signed" in s && s.signed ? [" ", make("span", "tag good", `Signed by ${s.signed}`)] : []))));
}

const WAITS = { in_review: "waiting for a signature", scheduled: "signed", published: "published" };
/** The drafts that are published with this one */
export const joined = (t, address) => t ? [make("div", "stack tight", make("p", "", t.others.every(x => x.state === "published") ? "It was published together with:" : "It is published together with:"), make("ul", "", ...t.others.map(x => make("li", "", link(x.title, address(`/reviews/${x.id}`)), `, ${WAITS[x.state] ?? "not sent"}`))))] : [];

/** The same text was rejected before, and nothing new proves it */
export const rejected = r => make("p", "notice", `The same text was rejected by ${r.ended_by}, ${when(r.ended_at)}, and there is no new source: “${r.reason}”`);

/** A form to raise the risk. Nobody can lower it */
export function raise({ call, options, say }, id, levels, done) {
  const level = make("select"), why = make("textarea"), wrong = make("p", "wrong"), go = make("button", "", "Raise the risk");
  options(level, levels.map(x => [x, x[0].toUpperCase() + x.slice(1)]), levels[0]); why.rows = 2; why.maxLength = 2000; why.required = true; wrong.setAttribute("role", "alert");
  const form = make("form", "stack", make("label", "field narrow", "Risk", level), make("label", "field", "Why it is higher", why), wrong, make("div", "row", go));
  form.onsubmit = async e => {
    e.preventDefault(); go.disabled = true; wrong.textContent = "";
    try { await call("draft_raise_risk", { id, risk: level.value, reason: why.value }); say("The risk is higher now."); await done(); } catch (x) { wrong.textContent = x.message; } finally { go.disabled = false; }
  };
  return fold("I see more risk", make("p", "note", "A person can raise it. Nobody can lower it."), form);
}

/** `page`: what the draft does for it. ready() saves what is being typed and says whether it could. `sends`: the text of the button, if it is another one */
export function signature(desk, id, page) {
  const { call, address, visit, say, alive } = desk;
  const box = make("div", "stack"), error = make("p", "wrong"), node = make("section", "panel improve", make("h2", "", "Ask for a signature"), box, error);
  const why = make("textarea"); why.rows = 3; why.maxLength = 2000; why.id = "ask-why";
  let timer = null, turn = 0, seen = "", goes = null;      // goes: the draft of the original with which it is published, 0 if they do not want to wait for it
  node.id = "signature"; node.tabIndex = -1; error.setAttribute("role", "alert");

  async function load() {
    clearTimeout(timer); const now = ++turn;
    try { const got = await call("draft_risk", { id }); if (now === turn && alive()) { error.textContent = ""; paint(got); } } catch (e) { if (now === turn) error.textContent = e.message; }
  }
  function changed() { clearTimeout(timer); timer = setTimeout(load, seen ? 700 : 0); }

  function waiting(d) {
    const back = button(d.state === "scheduled" ? "Withdraw it" : "Withdraw the request", async () => {
      back.disabled = true; error.textContent = "";
      try { await call("draft_withdraw", { id }); say("Withdrawn. You can go on writing."); await left(); } catch (e) { back.disabled = false; error.textContent = e.message; }
    });
    const alone = button("Publish it without them", async () => {
      alone.disabled = true; error.textContent = "";
      try { await call("draft_alone", { id }); say("Published. The countries that were not signed go on by themselves."); await left(); } catch (e) { alone.disabled = false; error.textContent = e.message; }
    });
    return [make("p", "", `Sent by ${d.last.by}, ${when(d.last.at)}: “${d.last.reason}”`), ...(d.last.stuck ? [make("p", "notice bad", d.last.stuck)] : []), make("p", "", d.state === "scheduled" ? d.on ? `It is signed. It will be published on ${on(d.on)}, when the day begins.` : d.together ? "It is signed. It is published when the others are." : "It is signed. It will be published in a few minutes." : "It waits for:"), signers(d.signers), ...joined(d.together, address), ...(d.together?.alone ? [alone] : []),
      make("div", "row", link(d.state === "scheduled" ? "See what was signed" : "See it as whoever signs", address(`/reviews/${id}`), "button"), ...(d.withdraw ? [back] : []))];
  }
  /** The change of the original with which that of a country can be published */
  function original(d) {
    if (!d.originals.length) return [];
    if (goes === null || goes && !d.originals.some(x => x.id === goes)) goes = d.originals[0].id;
    const tick = make("input"), pick = d.originals.map(x => link(x.title, address(`/reviews/${x.id}`))); tick.type = "checkbox"; tick.checked = !!goes; tick.id = "ask-with"; tick.onchange = () => { goes = tick.checked ? d.originals[0].id : 0; };
    return [make("div", "stack tight", make("label", "check", tick, "Publish with the original"), make("p", "note", "The original is going to change too: ", pick[0], ". Each one needs its own signature, and customers get both at once. If the original is not published, this one comes back to you."))];
  }
  const left = async () => page.here ? (seen = "", await page.here(), load()) : visit(`/drafts/${id}`);
  function sending(d) {
    const sure = make("div"), send = async anyway => {
      go.disabled = true; error.textContent = "";
      if (!await page.ready()) { go.disabled = false; error.textContent = "First settle what is above: the last change is not saved."; return; }
      try {
        const got = await call("draft_ask", { id, revision: page.revision(), reason: why.value, ...(goes ? { with: goes } : {}), ...(anyway ? { sure: true } : {}) });
        if (got.unopened) {
          const yes = button("Send them anyway", () => send(true)); say(`You have not opened ${got.unopened} of ${got.of}.`);
          sure.replaceChildren(make("div", "notice", make("div", "stack", make("p", "", `You have not opened ${got.unopened} of ${got.of}. The AI wrote them, and nobody would have read them before they are sent.`), make("div", "row", yes, button("Open them first", () => { sure.replaceChildren(); go.disabled = false; page.first?.(); })))));
          return void yes.focus();
        }
        say("Sent. Customers do not get it until somebody signs."); await left();
      }
      catch (e) { go.disabled = false; sure.replaceChildren(); error.textContent = e.message; if (e.field === "reason") why.focus(); else load(); }
    }, go = button(page.sends ?? "Ask for a signature", () => send(false), "main");
    go.disabled = d.left.length > 0; go.id = "ask-go";
    if (!why.value) why.value = d.reason;
    const n = d.signers.length;
    return [...(d.on ? [make("p", "notice", `It is for ${on(d.on)}. It can be signed now, and it is published when that day begins.`)] : []), ...(n ? [make("p", "", d.on ? `${n === 1 ? "One person has" : `${n} different people have`} to sign it:` : n === 1 ? "One signature publishes it. Any of them can give it:" : `${n} different people have to sign it. It is published with the last signature:`), signers(d.signers)] : []),
      ...(d.covers ? [make("p", "note", "Nobody reviews the countries in this company, so the owner of the department covers them.")] : []),
      ...(d.unreviewed ? [make("p", "notice", "Nobody who reviews this language has written it or can sign it. It will be marked “Not reviewed by a native speaker”.")] : []),
      ...(d.unproved ? [make("p", "notice", `It is high risk and ${d.unproved.where} has no source: “${d.unproved.text}” Whoever signs has to say what proves it, and without a source they cannot approve it. Add one in the piece.`)] : []),
      ...d.again.map(rejected),
      ...(d.left.length ? [make("div", "notice", make("div", "stack", make("p", "", "Before it can be sent:"), make("ul", "", ...d.left.slice(0, 8).map(x => make("li", "", x)), ...(d.left.length > 8 ? [make("li", "", `And ${d.left.length - 8} more`)] : []))))] : []),
      ...(d.check ? [make("div", "row", link("The full check", address(`/drafts/${id}/check`), "button"), make("span", "note", "All the tests, with the draft and with what customers use."))] : []),
      ...(d.ask ? [make("label", "field", "Why you make this change", why, make("small", "", "Whoever signs reads it, and it stays in the history.")), ...original(d), make("div", "row", go), sure, make("p", "note", "Somebody else signs, with the before and after in front of them.")]
        : [make("p", "note", "Only somebody who has written this draft can ask for its signature.")])];
  }
  function paint(d) {
    const next = JSON.stringify(d); if (next === seen) return; seen = next;
    const focus = box.contains(document.activeElement) ? document.activeElement.id : null, open = box.querySelector("details[open] form"), inside = [];
    if (open?.querySelector("textarea").value && open.contains(document.activeElement)) { seen = ""; return; }      // somebody is writing there: it is painted later
    if (d.hint) inside.push(make("div", "notice", make("p", "", `Sent back by ${d.hint.by}, ${when(d.hint.at)}, because a reserved question gets worse: “${d.hint.text}”`), link("See the full check", address(`/drafts/${id}/check`), "button")));
    else if (d.last && ["returned", "rejected"].includes(d.state)) inside.push(make("div", "notice", make("p", "", `${d.state === "returned" ? "Sent back" : "Rejected"} by ${d.last.ended_by}, ${when(d.last.ended_at)}: “${d.last.why}”`)));
    if (!d.pieces) inside.push(make("p", "", "Change something first."));
    else if (d.risk) inside.push(make("div", "row", risk(d.risk)), reasons(d.why, d.pieces > 1), ...(d.raise.length ? [raise(desk, id, d.raise, load)] : []));
    if (["in_review", "scheduled"].includes(d.state)) inside.push(...waiting(d));
    else if (d.state === "published") inside.push(make("div", "row", make("span", "tag good", "Published"), link("See what was signed", address(`/reviews/${id}`), "button")));
    else if (d.pieces && ["open", "returned"].includes(d.state)) inside.push(...sending(d));
    box.replaceChildren(...inside);
    if (focus) document.getElementById(focus)?.focus({ preventScroll: true });
  }
  return { node, changed, jump() { node.focus({ preventScroll: true }); node.scrollIntoView({ block: "start" }); } };
}
