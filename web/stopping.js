// Stopping a piece that is doing harm, and everything until customers get it again. The same parts in the page of the piece, in its versions, in the inbox and in a review.
// One person stops it with two clicks, before anything else has come from the server. Nobody brings it back alone.
import { make } from "./frame.js";
import { and, button, fold, link, many, or, when } from "./parts.js";

const LONGEST = 300;     // letters of a temporary text
const path = s => `/content/${s.kind}/${encodeURIComponent(s.card)}`;
const hour = iso => { const d = new Date(iso); return new Date().toDateString() === d.toDateString() ? d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZoneName: "short" }) : when(iso); };
const says = (texts, names, original) => make("dl", "facts", ...Object.entries(texts).filter(([k]) => k !== original).flatMap(([k, t]) => [make("dt", "", names[k] ?? k), make("dd", "", t)]));

/** What everybody has to know of a stop. `far`: from another page, so it has the name of the piece and a way to it */
export function stopped(desk, s, far = false) {
  if (s.expired) {     // nobody has stopped it: its review date has passed. "Still correct" or another version end it
    const band = make("div", "notice bad stop-band", make("div", "stack tight", make("div", "row", make("span", "tag bad", s.kind === "policy" ? "Overdue" : "Not used now"), make("p", "", ...(far ? [make("b", "", s.name), ". "] : []), `${s.reason} ${s.kind === "policy" ? "Its condition is still checked, but the chat no longer gives its message" : "The chat does not use it"}${s.where ? ` ${s.where}` : ""}. Customers hear “${s.says}”, and are passed to ${s.department}.`)), make("p", "note", "It is used again when somebody says that it is still correct, or when another version is signed.")));
    if (far) band.append(link("Open it", desk.address(path(s)), "button"));
    return band;
  }
  const what = far ? [make("b", "", s.name), ". "] : s.of ? [make("b", "", `Its topic, “${s.name}”. `)] : [];
  const line = make("p", "", ...what, `Stopped by ${s.by}, ${hour(s.at)}${s.where ? `, ${s.where}` : ""}. Customers are passed to ${s.department}.`);
  const notes = [s.over && "The time that was set has come. It does not come back by itself.", s.taken && `${s.taken.by} is looking at it.`, ...s.requests.map(r => `${r.by} has asked ${r.says}.`)].filter(Boolean);
  const band = make("div", "notice bad stop-band", make("div", "stack tight", make("div", "row", make("span", "tag bad", "Stopped"), line), ...notes.map(n => make("p", "note", n))));
  if (far) band.append(link("Open it", desk.address(path(s)), "button"));
  return band;
}

/** The button "Stop now" of a piece, if this person may, and the node with its panel or with what is stopped. The page does not fail if this does.
 *  `markets`: the countries that are already chosen in the panel. `then`: what to do once it is stopped */
export async function stopper(desk, kind, card, { markets, then } = {}) {
  const { call, say, alive } = desk, node = make("div", "stack stopping"), piece = { kind, card }, open = button("Stop now", () => panel(), "danger");
  let data;
  try { data = await call("stop_list", piece); } catch (e) { node.append(make("p", "notice", `It could not be read whether this is stopped. ${e.message}`)); return { button: null, node }; }
  const shown = { button: open, node };

  async function again(said, focus = true) {
    data = await call("stop_list", piece); if (!alive()) return;
    paint(); if (said) say(said); if (focus) (node.querySelector("button, summary") ?? open).focus({ preventScroll: true });
  }
  function paint() {
    open.hidden = !data.can.length;
    node.replaceChildren(...data.stops.map(s => one(desk, { ...s, of: s.kind !== kind }, data, again)));
  }

  // ---- The panel: it can be sent as soon as it opens
  function panel() {
    open.hidden = true;
    const names = data.countries, mine = data.can, near = mine.filter(m => markets?.includes(m)), chosen = new Set(near.length ? near : mine), wrong = make("p", "wrong"), hears = make("div", "stack tight", make("p", "note", "Loading what it will say…")), more = make("div", "stack");
    const time = make("input"), until = make("div", "stack tight"), stop = button("", () => go(), "main stop-it"); wrong.setAttribute("role", "alert");
    const label = () => { const n = chosen.size; stop.textContent = Object.keys(names).length === 1 ? "Stop it" : n === mine.length && n > 1 ? `Stop in the ${n} countries` : n > 1 ? `Stop in ${n} countries` : `Stop in ${names[[...chosen][0]] ?? "…"}`; stop.disabled = !n; };
    const where = mine.map(m => { const x = make("input"); x.type = "checkbox"; x.checked = chosen.has(m); x.onchange = () => { x.checked ? chosen.add(m) : chosen.delete(m); label(); figures(); }; return make("label", "check", x, names[m]); });
    const radio = (text, value, checked) => { const x = make("input"); x.type = "radio"; x.name = "stop-until"; x.value = value; x.checked = checked; x.onchange = () => { clock.hidden = value !== "time"; if (!clock.hidden) time.focus(); }; return make("label", "check", x, text); };
    time.type = "datetime-local"; const clock = make("label", "field narrow", `Until, in your time (${Intl.DateTimeFormat().resolvedOptions().timeZone})`, time, make("small", "", "When it comes you are told, and it goes on stopped. It does not come back by itself.")); clock.hidden = true;
    until.append(radio("Another version is published", "version", true), radio("A time", "time", false), clock);
    const close = () => { open.hidden = false; paint(); open.focus(); }, box = make("section", "boxed stack stop-panel", make("h2", "", "Stop now"),
      make("p", "", "Your signature is enough. As soon as you stop it, the chat will say:"), hears, more,
      ...(mine.length > 1 ? [make("fieldset", "", make("legend", "", "Where"), make("div", "row", ...where))] : []), make("fieldset", "", make("legend", "", "Until"), until),
      make("div", "row", stop, button("Cancel", close, "plain"), make("span", "note", "The reason can be added later.")), wrong);
    box.setAttribute("aria-label", "Stop now"); box.onkeydown = e => { if (e.key === "Escape") close(); };
    let got = null;
    function figures() {
      if (!got || kind !== "action") return;
      const sum = by => Object.entries(by).reduce((n, [m, x]) => n + (chosen.has(m) ? x : 0), 0), line = (name, text) => make("li", "", make("b", "", `${name}: `), text);
      const open_ = h => h.always ? "at any time" : h.open === null ? "hours not known" : new Intl.DateTimeFormat("en-GB", { weekday: h.open ? undefined : "short", hour: "2-digit", minute: "2-digit", timeZone: h.zone, timeZoneName: "short" }).format(new Date(h.open ? h.until : h.opens));
      const hours = got.hours.filter(h => chosen.has(h.market)).map(h => make("li", "", `${names[h.market]}: ${h.open && !h.always ? "open until " : h.open === false ? "closed, opens " : ""}${open_(h)}`));
      more.replaceChildren(make("ul", "", got.waiting ? line("Not confirmed yet", `${many(sum(got.waiting), "change")} will not run`) : line("Not confirmed yet", "it could not be counted. None will run"),
        got.sent ? line("Already sent", `${many(sum(got.sent), "change")} will be checked`) : line("Already sent", "it could not be counted. They will be checked"), line("Who gets them", got.department)), fold(`Hours of ${got.department}`, make("ul", "", ...hours)));
    }
    async function go() {
      stop.disabled = true; wrong.textContent = "";
      const end = until.querySelector("input:checked").value === "time" && time.value ? new Date(time.value).toISOString() : null;
      try {
        const made = await call("stop_now", { ...piece, markets: [...chosen], ...(end ? { until: end } : {}) });
        data = made; if (!alive()) return;
        then?.();
        paint(); say(`Stopped.${made.checked ? ` ${many(made.checked, "change")} already sent will be checked now.` : ""}`); node.querySelector("button, summary")?.focus({ preventScroll: true });
        if (made.checked) node.append(make("p", "note", `${many(made.checked, "change")} already sent ${made.checked === 1 ? "is" : "are"} being read again in the system that holds the data.`));
      } catch (e) { if (e.status === 409) { await again(e.message).catch(() => {}); node.append(make("p", "wrong", e.message)); return; } stop.disabled = false; wrong.textContent = e.message; }
    }
    label(); node.replaceChildren(box, ...data.stops.map(s => one(desk, { ...s, of: s.kind !== kind }, data, again))); stop.focus({ preventScroll: true });
    call("stop_preview", piece).then(p => {
      got = p; const o = p.original;
      hears.replaceChildren(...(kind === "action" ? [make("h3", "", "What the customer will hear")] : []), make("p", "quote", p.says[o]), ...(p.prepared ? [make("p", "note", "It is the text prepared for this piece.")] : []), ...(Object.keys(p.says).length > 1 ? [fold("In the other languages", says(p.says, p.languages, o))] : []));
      figures();
    }).catch(() => hears.replaceChildren(make("p", "note", "The text could not be shown. You can stop it all the same: customers are passed to a person.")));
  }
  paint();
  return shown;
}

/** What is stopped, with everything that this person can do about it */
function one(desk, s, data, again) {
  const { call, address } = desk, box = make("div", "stack stop-one", stopped(desk, s)), wrong = make("p", "wrong"), form = make("div", "stack"), can = s.of ? {} : s.can;
  wrong.setAttribute("role", "alert");
  async function send(b, name, given, said) {
    b.disabled = true; wrong.textContent = "";
    try { const got = await call(name, given); await again(typeof said === "function" ? said(got) : said); }
    catch (e) { b.disabled = false; wrong.textContent = e.message; if (e.status === 409) wrong.append(" ", button("See how it is now", () => again().catch(x => { wrong.textContent = x.message; }))); }
  }
  let from = null;
  const opens = (text, make_) => { const b = button(text, () => { from = b; form.replaceChildren(make_()); form.querySelector("textarea, input, button")?.focus(); }); return b; };
  const close = () => button("Cancel", () => { form.replaceChildren(); from?.focus(); }, "plain");
  const area = (label, help, longest = 2000) => { const x = make("textarea"); x.rows = 3; x.maxLength = longest; return [make("label", "field", label, x, ...(help ? [make("small", "", help)] : [])), x]; };
  const boxed = (...inside) => make("div", "boxed stack", ...inside);

  function why() {
    const [field, x] = area("Why it was stopped"); x.value = s.reason ?? "";
    const b = button("Save the reason", () => send(b, "stop_reason", { stop: s.id, reason: x.value }, "Saved."), "main");
    return boxed(field, make("div", "row", b, close()));
  }
  function resume() {
    const [field, x] = area("The cause, and what has been corrected", "Whoever signs will read it.");
    const b = button("Ask to resume it", () => send(b, "stop_resume", { stop: s.id, reason: x.value }, "Asked. Another person signs it."), "main");
    return boxed(make("h3", "", "Resume as it was"), make("p", "", "It comes back when another person signs it. Until then it goes on stopped."), field, make("div", "row", b, close()));
  }
  function temporary() {
    const [field, x] = area("What the chat says meanwhile", "In English. It is translated by a program, and customers see that it is an automatic translation.", LONGEST);
    const b = button("Ask for its signature", () => { b.textContent = "Translating…"; send(b, "stop_temporary", { stop: s.id, text: x.value }, got => `Asked. Another person signs it.${got.missing.length ? ` It is not translated to ${and(got.missing.map(k => data.languages[k] ?? k))}.` : ""}`).finally(() => { b.textContent = "Ask for its signature"; }); }, "main");
    return boxed(make("h3", "", "Say another text for 24 hours"), make("p", "", "It goes in the place of the text above, once another person signs it. After 24 hours the general message comes back, and it goes on stopped."), field, make("div", "row", b, close()));
  }
  function restore() {
    const list = make("div", "stack", make("p", "note", "Loading…")), [field, x] = area("Why that version is right", "Whoever signs will read it."), b = button("Restore", () => send(b, "stop_restore", { stop: s.id, version: chosen, reason: x.value }, "Asked. Somebody on call signs it."), "main");
    let chosen = null; b.disabled = true;
    call("stop_versions", { stop: s.id }).then(({ versions }) => {
      if (!versions.length) { field.hidden = b.hidden = true; list.replaceChildren(make("p", "", "There is no version to restore: only those that somebody signed, and that name nothing that is gone.")); return; }
      const pick = v => { chosen = v.version; b.textContent = `Restore version ${v.version}`; b.disabled = false; };
      list.replaceChildren(make("fieldset", "", make("legend", "", "Which version"), ...versions.map((v, n) => {
        const r = make("input"); r.type = "radio"; r.name = `version-${s.id}`; r.checked = !n; r.onchange = () => pick(v); if (!n) pick(v);
        return make("label", "check version", r, make("span", "", make("b", "", `Version ${v.version}`), make("span", "note", ` ${when(v.at)}, signed by ${and(v.signed)}`), make("span", "two", v.text)));
      })), link("Compare them", address(`/versions/${s.kind}/${encodeURIComponent(s.card)}`)));
    }).catch(e => list.replaceChildren(make("p", "wrong", e.message)));
    return boxed(make("h3", "", "Emergency restore"), make("p", "", "It is published at once in every country when somebody who is on call signs it, and it ends the stop. It does not go through the usual review."), list, field, make("div", "row", b, close()));
  }
  if (s.expired) return stopped(desk, s);
  const inside = [];
  inside.push(make("p", "", "The chat says: ", make("q", "", s.says)));
  if (s.temporary) inside.push(make("p", "note", `A text of ${s.temporary.by} for some hours, signed by ${s.temporary.signed_by}. Until ${when(s.temporary.until)}.`));
  inside.push(make("p", s.reason ? "" : "note", s.reason ? `Why: “${s.reason}”` : "Nobody has written the reason yet."));
  if (s.until && !s.over) inside.push(make("p", "note", `You will be told on ${when(s.until)}. It does not come back by itself.`));
  if (s.of) inside.push(link("Open the topic", address(path(s)), "button"));
  const ways = [...(can.take ? [(() => { const b = button("I will look at it", () => send(b, "stop_take", { stop: s.id }, "Noted. The others see that you are looking at it.")); return b; })()] : []),
    ...(can.reason ? [opens(s.reason ? "Change the reason" : "Write the reason", why)] : []), ...(can.resume ? [opens("Resume as it was", resume)] : []),
    ...(can.temporary ? [opens("Say another text for 24 hours", temporary)] : []), ...(can.restore ? [opens("Emergency restore", restore)] : [])];
  if (s.requests.length) inside.push(...s.requests.map(r => asked(desk, r, data, send)));
  if (ways.length) inside.push(make("div", "row", ...ways));
  box.append(make("div", "stack inside-stop", ...inside, form, wrong));
  return box;
}

/** What somebody has asked for, with the buttons of whoever can sign it */
function asked(desk, r, data, send) {
  const box = make("div", "boxed stack", make("h3", "", `${r.by} asks ${r.says}`), make("p", "note", when(r.at)), ...(r.reason ? [make("p", "quote", r.reason)] : []));
  if (r.texts) box.append(make("p", "quote", r.texts[data.original]), ...(Object.keys(r.texts).length > 1 ? [fold("Translated by a program", says(r.texts, data.languages, data.original))] : []),
    ...(r.missing.length ? [make("p", "note", `Without a translation, these hear the general message: ${and(r.missing.map(k => data.languages[k] ?? k))}.`)] : []));
  if (r.can) {
    const [why, no] = [make("textarea"), make("div", "stack")]; why.rows = 2; why.maxLength = 2000; no.hidden = true;
    const yes = button({ resume: "Sign: resume it", temporary: "Sign the text", restore: "Sign: publish it now" }[r.what], () => send(yes, "stop_sign", { request: r.id, decision: "approve" }, { resume: "Resumed. Customers get it again.", temporary: "Signed. It lasts 24 hours.", restore: "Published. Its owners have been told." }[r.what]), "main");
    const reject = button("Reject it", () => send(reject, "stop_sign", { request: r.id, decision: "reject", reason: why.value }, "Rejected."));
    no.append(make("label", "field", "Why it is rejected", why), make("div", "row", reject));
    box.append(make("div", "row", yes, button("Reject", () => { no.hidden = false; why.focus(); })), no);
  } else box.append(make("p", "note", r.signers.length ? `${or(r.signers)} can sign it.` : "Nobody can sign it now. Ask the access administrator."));
  if (r.mine) { const b = button("Withdraw it", () => send(b, "stop_withdraw", { request: r.id }, "Withdrawn.")); box.append(make("div", "row", b)); }
  return box;
}

/** In a review: whether this version solves what it was stopped for. `answers` keeps what is chosen, {stop: true or false} */
export function solves(desk, stops, answers, changed) {
  return stops.filter(s => s.asks).map(s => {
    const choice = (value, text) => { const x = make("input"); x.type = "radio"; x.name = `solves-${s.id}`; x.checked = answers[s.id] === value; x.onchange = () => { answers[s.id] = value; changed(); }; return make("label", "check", x, text); };
    return make("fieldset", "boxed", make("legend", "", "This piece is stopped. Does this version solve it?"), make("p", "", make("b", "", s.name), `, stopped by ${s.by}, ${hour(s.at)}${s.where ? `, ${s.where}` : ""}.${s.reason ? ` “${s.reason}”` : ""}`),
      ...(s.same.length ? [make("p", "note", `In ${and(s.same)} it says the same as before, and it comes back there too.`)] : []), choice(true, "Yes. The stop ends when it is published"), choice(false, "No. It goes on stopped"));
  });
}
