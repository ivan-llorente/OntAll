// What the chat does by itself in each country: /autonomy has every action, and /autonomy/<action>?market= one of them in one country, with its plan, its next phase and the way back.
// Whether it can move on, and everything that is counted, is said by the server. The button only asks.
import { and, button, capital, facts, fold, link, many, or, table, when } from "./parts.js";
import { stopper } from "./stopping.js";

const TAG = { off: "tag bad", person: "tag", shadow: "tag wait", chat: "tag good" }, LIMITS = [["not_applied", "Not applied"], ["complaints", "Complaints"], ["corrected", "Corrected by a person"]];
const short = s => s.state === "chat" ? `${s.share} %` : s.says;
const able = names => names.length ? or(names.map(x => x === "You" ? "you" : x)) : "nobody now";      // to sign
const place = (action, market) => [`/autonomy/${encodeURIComponent(action)}`, { market }];

export async function show(box, desk, action) {
  await (action ? one(box, desk, action) : all(box, desk));
}

/** The panel to stop an action, already open */
async function stopIn(node, desk, action, markets, then) {
  const s = await stopper(desk, "action", action, { markets, then });
  node.replaceChildren(s.node);
  if (s.button && !s.button.hidden) s.button.click(); else if (!s.node.childNodes.length) node.replaceChildren(desk.make("p", "notice", "It is already stopped wherever you can stop it."));
}

// ---- Every action in every country

async function all(box, desk) {
  const { call, make, address, options, say, alive } = desk, notices = make("div", "stack"), grid = make("div"), waits = make("div"), panel = make("div", "stack"), wrong = make("p", "wrong");
  let data = await call("autonomy_list"); wrong.setAttribute("role", "alert");
  const again = async () => { const got = await call("autonomy_list"); if (alive()) { data = got; paint(); } };
  const halt = async (action, markets) => { wrong.textContent = ""; try { await stopIn(panel, desk, action, markets, again); } catch (e) { wrong.textContent = e.message; } };

  const stops = data.actions.filter(a => a.stop), which = make("select"), choose = make("div", "row", make("label", "field", "Which action", which), button("Cancel", () => { choose.hidden = true; panel.replaceChildren(); open.focus(); }, "plain"));
  const open = button("Stop an action", () => { choose.hidden = false; which.value = ""; which.focus(); }, "danger");
  options(which, [["", "Choose one"], ...stops.map(a => [a.id, a.name])], ""); choose.hidden = true;
  which.onchange = () => { panel.replaceChildren(); if (which.value) { choose.hidden = true; halt(which.value); } };

  function cell(a, m) {
    const c = a.cells[m], country = data.markets[m];
    if (!c) return make("span", "note", "Not offered");
    const to = link(c.stopped ? "Stopped" : c.says, address(...place(a.id, m)), c.stopped ? "tag bad" : TAG[c.state]);
    to.setAttribute("aria-label", `${a.name} in ${country}: ${c.stopped ? `stopped, and before it ${c.says}` : c.says}`);
    return make("div", "stack tight", to, ...(c.stopped ? [make("small", "note", `It was in “${c.says}”`)] : []), ...(c.figure ? [make("small", "note", c.figure)] : []), ...(c.reason ? [make("small", "", c.reason)] : []));
  }
  function paint() {
    notices.replaceChildren(...data.notices.map(n => make("div", "notice bad stop-band", make("p", "", n.says), make("div", "row", link("Look at it", address(...place(n.action, n.market)), "button"), ...(n.stop ? [button("Stop now", () => halt(n.action, [n.market]), "danger")] : [])))));
    waits.replaceChildren(...(data.waiting.length ? [make("section", "panel", make("h2", "", "Plans that wait for a signature"), make("ul", "rows", ...data.waiting.map(w => make("li", "stack tight", make("h3", "", link(w.title, address(...place(w.action, w.market)))),
      make("p", "note", `Written by ${w.mine ? "you" : w.by}, ${when(w.at)}. ${w.can ? "You can sign it." : `It is for ${and(w.waits_for.map(able))}.`}`)))))] : []));
    const markets = Object.entries(data.markets);
    grid.replaceChildren(data.actions.length ? table(["Action", ...markets.map(([, name]) => name)], data.actions.map(a => [[make("b", "", a.name), make("small", "note", a.says)], ...markets.map(([m]) => cell(a, m))]), "autonomy")
      : make("div", "empty", make("p", "", "The customers' chat has no actions in what is published now.")));
  }
  paint();
  box.append(make("div", "head", make("div", "", make("h1", "", "What the chat can do by itself"), make("p", "note", "The level of risk is the same in every country. Autonomy is decided country by country.")), ...(stops.length ? [make("div", "row", open)] : [])),
    ...(data.anybody ? [] : [make("p", "notice", "Nobody here is the owner of the actions, so nobody can write a plan. Ask the access administrator for one.")]), choose, wrong, panel, notices, waits, grid,
    fold("What each state means", facts([["Off", "The chat does not do it in that country. It says so, and passes the customer to the team."], ["Person", "The chat collects the data, and a person does it."], ["Shadow", "The same, and what the chat would have done is noted apart, to compare it with what the person did. The customer notices nothing."],
      ["5 %, 25 %", "That part of the customers has it as “Chat”, and always the same ones. The rest, as “Person”."], ["Chat, or App", "The chat does it with its confirmation, or the customer signs it in the app."]])));
}

// ---- One action in one country

async function one(box, desk, action) {
  const { call, make, address, options, visit, say, alive } = desk;
  let market = new URLSearchParams(location.search).get("market");
  if (!market) {      // an address without a country: the first one that has it
    const a = (await call("autonomy_list")).actions.find(x => x.id === action);
    if (!a) throw Object.assign(new Error("There is no such action for the customers' chat in what is published now."), { status: 400 });
    market = Object.keys(a.cells)[0]; if (!alive()) return;
  }
  const at = { action, market }, body = make("div", "stack wide"), stop = make("div"), alarm = () => { const p = make("p", "wrong"); p.setAttribute("role", "alert"); return p; };
  let d = await call("autonomy_get", at); if (!alive()) return;
  const again = async said => { const got = await call("autonomy_get", at); if (alive()) { d = got; paint(); if (said) say(said); } };

  /** Sends something and shows what there is after it. What failed is said beside its button */
  function act(wrong, all, name, given, done) {
    return async () => {
      for (const b of all) b.disabled = true; wrong.textContent = "";
      try { const got = await call(name, { ...at, ...given() }); if (!alive()) return; d = got; paint(); say(done); body.querySelector("h2").focus({ preventScroll: true }); }
      catch (e) { for (const b of all) b.disabled = false; wrong.textContent = e.message; if (e.status === 409) wrong.append(" ", button("See how it is now", () => again("This is how it is now.").catch(x => { wrong.textContent = x.message; }))); }
    };
  }
  const heading = text => { const h = make("h2", "", text); h.tabIndex = -1; return h; };
  const area = (label, needed) => { const x = make("textarea"); x.rows = 2; x.maxLength = 2000; x.required = needed; return [x, make("label", "field", label, x)]; };

  function now() {
    const rows = [["What the customers get", make("span", d.stopped ? "tag bad" : TAG[d.state], d.stopped ? `Stopped. It was in “${d.says}”` : d.says)], ...(d.figure ? [["Since then", d.figure]] : []), ["Since", `${d.since ? when(d.since) : "The beginning"}${d.by ? `, by ${d.by}` : ""}`], ...(d.reason ? [["Why", d.reason]] : [])];
    const panel = make("section", "panel boxed stack", heading("Now"), facts(rows));
    if (d.can.back && d.by && !d.reason && d.history[0]?.what.startsWith("took")) {      // it was urgent, and the reason can be written now
      const [why, field] = area("Why it went back", true), wrong = alarm(), send = button("Save the reason", () => go()), go = act(wrong, [send], "autonomy_reason", () => ({ reason: why.value }), "Saved.");
      panel.append(field, make("div", "row", send), wrong);
    }
    return panel;
  }

  function next() {
    const n = d.next;
    if (!n) return d.state === "chat" && d.share === 100 ? null : make("section", "panel boxed stack", heading("Next phase"), make("p", "", d.pending ? "There is no approved plan yet: one waits for a signature." : "There is no approved plan that goes further. It needs one, signed by another person."));
    const wrong = alarm(), go = button(`Move to ${short(n)}`, () => work(), "main"), work = act(wrong, [go], "autonomy_move", () => ({ plan: n.plan, phase: n.phase }), `Moved to ${n.says}.`);
    go.disabled = !n.ok || !d.can.move;
    const missing = make("p", "note", n.ok ? "" : `It cannot move on yet. Missing: ${and(n.missing)}.`); missing.id = "missing"; if (!n.ok) go.setAttribute("aria-describedby", "missing");
    return make("section", "panel boxed stack", heading(`Move ${d.country} from ${short(d)} to ${short(n)}`), make("ul", "conditions", ...n.conditions.map(c => make("li", "", make("span", c.ok === null ? "tag" : c.ok ? "tag good" : "tag bad", c.ok === null ? "To know" : c.ok ? "Met" : "Missing"), make("span", "", make("b", "", `${c.name}: `), c.says)))),
      ...(d.can.move ? [make("div", "row", go, link("Wait", address("/autonomy"), "button"))] : [make("p", "note", "The owner of the action moves it.")]), missing, wrong);
  }

  function back() {
    if (!d.can.back || !d.back.length) return null;
    const wrong = alarm(), all_ = [], first = d.back.find(s => s.state === "person"), others = d.back.filter(s => s !== first), done = s => `It is in “${s.says}” from now on.`;
    const send = (s, why) => act(wrong, all_, "autonomy_back", () => ({ state: s.state, share: s.share, reason: why?.value }), done(s));
    const panel = make("section", "panel boxed stack", heading("Go back"), make("p", "note", "It is immediate, and nobody has to sign it. It counts for the next message, also in the conversations that are open."));
    if (first) { const b = button("Back to Person", send(first), "danger"); all_.push(b); panel.append(make("div", "row", b)); }
    if (others.length) {
      const which = make("select"), [why, field] = area("Why. To turn it off it is needed: everybody who looks at the page reads it", false), b = button("Go back", () => send(others[+which.value], why)()); options(which, others.map((s, n) => [String(n), s.says]), "0"); all_.push(b);
      const more = make("div", "stack", make("label", "field", "To", which), field, make("div", "row", b)); panel.append(first ? fold("To another phase, or off", more) : more);
    }
    panel.append(wrong); return panel;
  }

  const phase = (x, last) => `${x.says}${last || x.state === "off" ? "" : `: ${many(x.cases, "case")} and ${many(x.days, "day")} to leave it`}`;
  function steps(plan, here) {
    const list = make("ol", "phases", ...plan.phases.map((x, n) => { const li = make("li", "", phase(x, n === plan.phases.length - 1)); if (n === here) { li.setAttribute("aria-current", "step"); li.append(" ", make("span", "tag", "Now")); } return li; }));
    return [list, facts(plan.stop_when.map(x => [`${x.name}, at most`, String(x.most)])), make("p", "quote", plan.reason)];
  }
  function plans() {
    const out = [];
    if (d.pending) {
      const p = d.pending, wrong = alarm(), all_ = [], [why, field] = area("Why you reject it", true), more = make("div", "stack boxed"), said = decision => act(wrong, all_, p.mine ? "autonomy_withdraw" : "autonomy_sign", () => ({ plan: p.id, ...(decision ? { decision, reason: decision === "reject" ? why.value : undefined } : {}) }), { approve: "Signed. Customers get the same until somebody moves it.", reject: "Rejected. Nothing has changed." }[decision] ?? "Withdrawn. Nothing has changed.");
      const approve = button("Approve", said("approve")), reject = button("Reject", () => { more.hidden = false; why.focus(); }), no = button("Reject it", said("reject")), take = button("Withdraw it", said());
      all_.push(approve, reject, no, take); more.hidden = true; more.append(field, make("div", "row", no, button("Cancel", () => { more.hidden = true; reject.focus(); }, "plain")));
      out.push(make("section", "panel boxed stack", heading("A plan waits for a signature"), make("p", "note", `Written by ${p.mine ? "you" : p.by}, ${when(p.at)}. ${p.signed.length ? `Signed by ${and(p.signed)}. ` : ""}It is for ${and(p.waits_for.map(able))}. Approving it does not change what customers get.`), ...steps(p),
        ...(p.can ? [make("div", "row ways", approve, reject), more] : p.mine ? [make("div", "row", take)] : []), wrong));
    }
    if (d.rejected && !d.pending) out.push(make("div", "notice", make("p", "", `${d.rejected.by} rejected your last plan, ${when(d.rejected.at)}: “${d.rejected.why}”`)));
    if (d.plan) out.push(make("section", "panel boxed stack", heading("The plan in force"), make("p", "note", `Written by ${d.plan.by} and approved by ${and(d.plan.signed)}.`), ...steps(d.plan, d.phase)));
    if (d.can.move && !d.pending && d.steps.length > 1) out.push(d.plan ? fold("Write another plan", form()) : make("section", "panel boxed stack", heading("Write a plan"), form()));
    else if (!d.plan && !d.pending) out.push(make("section", "panel boxed stack", heading("The plan"), make("p", "", d.steps.length > 1 ? "Nobody has written one." : d.state === "person" ? "Its level does not let the chat go further than this." : "It has already gone as far as it can.")));
    return out;
  }

  function form() {
    const wrong = alarm(), number = (value, min = 0) => { const x = make("input"); x.type = "number"; x.min = min; x.step = 1; x.inputMode = "numeric"; x.value = value; return x; };
    const rows = d.steps.map((s, n) => {
      const on = make("input"), cases = number(s.state === "shadow" ? d.compared : ""), days = number(""); on.type = "checkbox"; on.checked = true; on.disabled = !n; on.onchange = () => last();
      if (s.state === "shadow") cases.min = d.compared;
      const asks = make("div", "row", make("label", "field number", "Cases", cases), make("label", "field number", "Days", days)); asks.setAttribute("role", "group"); asks.setAttribute("aria-label", `What “${s.says}” needs before the next phase`);
      return { s, on, cases, days, asks, node: make("li", "", make("label", "check", on, `${s.says}${n ? "" : " (now)"}`), asks) };
    });
    const last = () => { const chosen = rows.filter(r => r.on.checked); for (const r of rows) r.asks.hidden = !r.on.checked || r === chosen.at(-1) || r.s.state === "off"; };
    const limits = LIMITS.map(([id, name]) => [id, name, number("")]), [why, field] = area("Reason", true);
    const send = button(d.signers.length === 1 ? `Ask for the signature of ${or(d.signers[0])}` : "Ask for the signatures", () => go(), "main"), value = x => x.value.trim() === "" ? null : Number(x.value);
    const go = act(wrong, [send], "autonomy_propose", () => {
      const chosen = rows.filter(r => r.on.checked);
      return { phases: chosen.map(r => ({ state: r.s.state, share: r.s.share, ...(r.asks.hidden ? {} : { cases: value(r.cases), days: value(r.days) }) })), stop_when: Object.fromEntries(limits.map(([id, , x]) => [id, value(x)])), reason: why.value };
    }, "Asked for. It waits for a signature.");
    last(); send.disabled = !d.signers.length;
    return make("div", "stack", make("p", "note", "Choose the phases, and what each one needs before the next. To skip one later, or to change a criterion, another plan is needed."), make("ol", "phases form", ...rows.map(r => r.node)),
      make("fieldset", "", make("legend", "", "It cannot move on, and a notice says so, with more than"), make("div", "row", ...limits.map(([, name, x]) => make("label", "field number", name, x)))), field, ...(d.signers.length ? [] : [make("p", "notice", "There is nobody else who can sign it. Ask the access administrator for another person.")]), make("div", "row", send), wrong);
  }

  function past() {
    const row = h => make("li", "stack tight", make("p", "", make("b", "", h.by), ` ${h.what}${h.from ? `, from “${h.from}” to “${h.to}”` : h.to ? `, up to “${h.to}”` : ""}.`), ...(h.why ? [make("p", "quote", h.why)] : []), make("p", "note", when(h.at)));
    return make("section", "panel", heading("History"), d.history.length ? make("ul", "rows", ...d.history.slice(0, 5).map(row)) : make("p", "note", "Nobody has changed anything here yet."), ...(d.history.length > 5 ? [fold(`${d.history.length - 5} earlier`, make("ul", "rows", ...d.history.slice(5).map(row)))] : []));
  }

  function paint() {
    const mine = d.pending?.can, all_ = plans();      // whoever comes to sign finds it first
    body.replaceChildren(...(d.notice ? [make("div", "notice bad", make("p", "", d.notice))] : []),
      make("div", "columns autonomy-one", make("div", "stack wide", ...(mine ? [all_.shift()] : []), now(), ...[next(), back()].filter(Boolean)), make("aside", "stack wide", ...all_, past())));
  }

  const country = make("select"); options(country, Object.entries(d.markets), market); country.onchange = () => visit(...place(action, country.value));
  const halt = await stopper(desk, "action", action, { markets: [market], then: () => again() }); if (!alive()) return;
  paint(); stop.append(halt.node);
  const up = link("What the chat can do by itself", address("/autonomy"));
  box.append(make("div", "head", make("div", "", make("p", "small", up), make("h1", "", `${d.name} in ${d.country}`), make("p", "note", `${capital(d.level)} ${d.department}.`)), make("div", "row", ...(Object.keys(d.markets).length > 1 ? [make("label", "field", "Country", country)] : []), ...(halt.button ? [halt.button] : []))), stop, body);
}
